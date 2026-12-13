import os, unittest, tempfile, json

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from PyQt6.QtWidgets import QApplication, QWidget, QMenu
from PyQt6.QtTest import QTest
from frontend import academic_services as ui
from frontend.portal_client import Portal, PortalError
from frontend.live_modules import Form


class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.parent = QWidget()
        self.p = self.parent.portal = SimpleNamespace(
            preview=False, actions=set(), lookups={}, enrollments={}, request=Mock()
        )

    def tearDown(self):
        self.parent.close()

    def test_roles(self):
        for role, op in [
            ("Student", "my_registrations"),
            ("Lecturer", "teaching_history"),
            ("Administrator", "admin_summary"),
            ("Registrar", "registration_queue"),
            ("Super Administrator", "admin_health"),
        ]:
            self.p.user = {"roles": [role]}
            self.p.actions = {op}
            m = QMenu()
            ui.menu(self.parent, m)
            self.assertEqual(len(m.actions()), 1)
            self.assertEqual(len(m.actions()[0].menu().actions()), 1)
        self.p.preview = True
        m = QMenu()
        ui.menu(self.parent, m)
        self.assertFalse(m.actions())

    def wait(self, w):
        for _ in range(100):
            QTest.qWait(5)
            if w.task is None:
                return
        self.fail("Worker did not return")

    def test_paged_search(self):
        self.p.actions = {"search_portal"}
        self.p.request.side_effect = [
            dict(
                items=[
                    {"title": "Notes", "kind": "material", "id": i} for i in range(50)
                ]
            ),
            PortalError("Denied", 403),
            dict(items=[]),
        ]
        w = ui.ServiceWindow(self.parent, "search_portal", {}, "Notes")
        w.start()
        w.safe(w.start)
        self.wait(w)
        self.p.request.assert_called_once_with(
            "search_portal", query="Notes", limit=50, offset=0
        )
        self.assertTrue(w.next.isEnabled())
        w.next.click()
        self.wait(w)
        self.assertIn("Denied", w.status.text())
        self.assertEqual(w.table.rowCount(), 50)
        w.next.click()
        self.wait(w)
        self.assertEqual(w.table.rowCount(), 0)

    def test_contract(self):
        self.assertEqual(
            ui.prepare(self.parent, "request_registration", {"offering_id": 42}),
            dict(offering_id=42),
        )
        self.assertEqual(
            ui.prepare(self.parent, "cancel_calendar_event", {"id": 5, "version": 3}),
            dict(id=5, version=3),
        )
        with self.assertRaises(ValueError):
            ui.prepare(
                self.parent, "cancel_registration", {"id": 5, "state": "approved"}
            )

    def test_confirmation(self):
        self.p.actions = {"my_registrations", "cancel_registration"}
        self.p.request.side_effect = [
            dict(items=[dict(id=5, state="pending")]),
            dict(id=5, state="cancelled"),
            dict(items=[]),
        ]
        w = ui.ServiceWindow(self.parent, "my_registrations", {}, None)
        w.start()
        self.wait(w)
        w.table.selectRow(0)
        with patch.object(
            ui.QMessageBox, "question", return_value=ui.QMessageBox.StandardButton.Yes
        ):
            w.selected("cancel_registration")
            self.wait(w)
        self.assertTrue(w.changed)
        self.assertEqual(w.records, [])
        self.p.request.assert_any_call("cancel_registration", id=5)

    def test_file(self):
        with tempfile.TemporaryDirectory() as folder:
            f = Form(None, "Test")
            f.file_path = Path(folder) / "bad.exe"
            ui.save_bytes(str(f.file_path), b"bad")
            self.assertEqual(f.file_path.read_bytes(), b"bad")
            with patch.object(f, "exec", return_value=1), self.assertRaises(ValueError):
                f.values()

    def test_transport(self):
        p = Portal()
        p.endpoint = SimpleNamespace(host="local", port=8765, context=None)
        p.token = "mock"
        with patch("frontend.portal_client.HTTPSConnection") as factory:
            c = factory.return_value
            r = c.getresponse.return_value
            r.status = 200
            r.read.return_value = b'{"items":[]}'
            self.assertEqual(p.request("search_portal", query="math"), {"items": []})
            self.assertEqual(c.request.call_args.args, ("POST", "/search_portal"))
            self.assertEqual(
                json.loads(c.request.call_args.kwargs["body"]), {"query": "math"}
            )
            self.assertEqual(
                c.request.call_args.kwargs["headers"]["Authorization"], "Bearer mock"
            )
            for status, state in [
                (401, "Authentication expired"),
                (403, "Access denied"),
                (503, "Server error"),
            ]:
                r.status = status
                with self.assertRaises(PortalError):
                    p.request("snapshot")
                self.assertEqual(p.connection_state, state)
            r.status = 200
            r.read.return_value = b"broken"
            with self.assertRaises(PortalError):
                p.request("snapshot")
            c.request.side_effect = TimeoutError
            with self.assertRaises(PortalError):
                p.request("health")
            self.assertEqual(p.connection_state, "Request timeout")

    def test_bad_snapshot(self):
        p = Portal()
        p.courses = {1: "existing"}
        with self.assertRaises(PortalError):
            p.apply_snapshot({})
        self.assertTrue(p.courses)
