import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication, QPushButton

from frontend.integrations import AcademicSearchDialog, AttendanceDialog, LecturerManagerDialog, NotificationsDialog
from frontend.portal_client import Portal, PortalError
from frontend.qr_dialog import QRDialog


class FakePortal:
    preview = False
    user = {"staff": True}
    actions = {"list_lecturers", "add_lecturer", "edit_lecturer"}
    lookups = {"departments": [{"id": 2, "name": "Science"}]}

    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def request(self, action, **fields):
        self.calls.append((action, fields))
        response = self.responses[action]
        if isinstance(response, Exception):
            raise response
        return response


class FrontendIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_qr_actions_follow_snapshot_for_partial_permissions(self):
        portal = FakePortal({"attendance_sessions": {"items": [], "next_offset": None}})
        portal.user = {"roles": ["Student"]}
        portal.actions = {"attendance_sessions", "close_qr_session"}
        dialog = QRDialog(None, portal)
        labels = {b.text() for b in dialog.findChildren(QPushButton)}
        self.assertIn("Close attendance…", labels)
        self.assertNotIn("Open new QR window", labels)
        self.assertNotIn("Check in", labels)
        dialog.close()

    def test_submit_only_qr_account_does_not_load_staff_records(self):
        portal = FakePortal({})
        portal.actions = {"submit_qr_attendance"}
        dialog = QRDialog(None, portal)
        self.assertTrue(hasattr(dialog, "token"))
        self.assertFalse(hasattr(dialog, "sessions"))
        self.assertEqual(portal.calls, [])
        dialog.close()

    def test_invalid_capabilities_preserve_previous_snapshot(self):
        portal = Portal()
        portal.actions = {"gradebook"}
        data = dict(user={}, actions="gradebook", lookups={}, students=[], courses=[], enrollments=[])
        with self.assertRaises(PortalError):
            portal.apply_snapshot(data)
        self.assertEqual(portal.actions, {"gradebook"})

    def test_valid_empty_directory_replaces_previous_records(self):
        portal = Portal()
        portal.students = {42: object()}
        data = dict(user={}, actions=[], lookups={}, students=[], courses=[], enrollments=[])
        self.assertTrue(portal.apply_snapshot(data))
        self.assertEqual(portal.students, {})

    def test_academic_search_uses_documented_pagination_fields(self):
        portal = FakePortal({"academic_records": {
            "records": [{"id": 3, "number": "BSEM-001", "name": "Preview Student"}], "total": 1
        }})
        dialog = AcademicSearchDialog(None, portal)
        dialog.query.setText("BSEM")
        dialog.load()
        self.assertEqual(portal.calls[0], ("academic_records", {
            "resource": "students", "query": "BSEM", "limit": 50, "offset": 0
        }))
        self.assertEqual(dialog.table.item(0, 1).text(), "BSEM-001")
        dialog.close()

    def test_notifications_are_recipient_scoped_and_read_count_is_server_value(self):
        portal = FakePortal({"notifications": {"items": [
            {"id": 9, "title": "Newest", "message": "One", "created_at": "2026-12-01T12:00:00Z", "read_at": None},
            {"id": 8, "title": "Older", "message": "Two", "created_at": "2026-11-30T12:00:00Z", "read_at": "2026-11-30T12:01:00Z"},
        ], "unread": 1}})
        dialog = NotificationsDialog(None, portal)
        self.assertEqual(dialog.unread_count, 1)
        self.assertEqual(dialog.table.item(0, 1).text(), "Newest")
        self.assertEqual(portal.calls[0], ("notifications", {"limit": 100, "offset": 0}))
        dialog.table.selectRow(0)
        portal.responses["mark_notifications_read"] = {"marked": 1}
        portal.responses["notifications"] = {"items": [], "unread": 0}
        dialog.mark_one()
        self.assertEqual(portal.calls[1], ("mark_notifications_read", {"id": 9}))
        self.assertEqual(dialog.unread_count, 0)
        dialog.close()

    def test_inbox_paging_keeps_position_on_failure(self):
        portal = FakePortal({"notifications": {"items": [{"id": i} for i in range(100)], "unread": 7}})
        dialog = NotificationsDialog(None, portal)
        portal.responses["notifications"] = PortalError("offline", 503)
        dialog.older.click()
        self.assertEqual(dialog.offset, 0)
        self.assertEqual(dialog.table.rowCount(), 100)
        portal.responses["notifications"] = {"items": [{"id": 101}], "unread": 7}
        dialog.older.click()
        self.assertEqual(portal.calls[-1], ("notifications", {"limit": 100, "offset": 100}))
        self.assertEqual(dialog.offset, 100)
        self.assertTrue(dialog.newer.isEnabled())
        self.assertFalse(dialog.older.isEnabled())
        dialog.close()

    def test_network_failure_does_not_clear_current_notification_view(self):
        portal = FakePortal({"notifications": PortalError("offline", 503)})
        dialog = NotificationsDialog(None, portal)
        self.assertIn("offline", dialog.status.text())
        self.assertEqual(dialog.table.rowCount(), 0)
        dialog.close()

    def test_attendance_load_uses_confirmed_offer_session_and_eligible_contracts_once(self):
        portal = FakePortal({
            "attendance_snapshot": {
                "offerings": {"items": [{"offering_id": 4, "course_code": "BSEM1101", "course_title": "Foundations", "semester_name": "Semester 3"}]},
                "sessions": {"items": []}, "records": {"items": []}, "eligible": None,
                "summary": {"total_sessions": 0}, "statuses": ["present", "absent", "late", "excused"],
            },
            "attendance_sessions": {"items": [{"class_session_id": 7, "starts_at": "2026-12-01T10:00:00+00:00", "topic": "Lecture"}], "next_offset": None},
            "attendance_eligible": {"items": [{"enrollment_id": 12, "student_id": 21,
                "student_number": "BSEM-001", "student_name": "Sample Student", "attendance_id": None}], "next_offset": None},
        })
        dialog = AttendanceDialog(None, portal)
        self.assertEqual([entry[0] for entry in portal.calls], [
            "attendance_snapshot", "attendance_sessions", "attendance_eligible"
        ])
        self.assertEqual(portal.calls[1][1], {"filters": {"offering_id": 4}, "limit": 100, "offset": 0})
        self.assertEqual(dialog.roster.rowCount(), 1)
        dialog.close()

    def test_lecturer_directory_reads_documented_list_operation(self):
        portal = FakePortal({"list_lecturers": {
            "lecturers": [{"id": 1, "staff_number": "ST-1", "full_name": "Sample Lecturer",
                "department": None, "email": None, "phone_number": None, "gender": None,
                "is_active": True, "assigned_courses": 0, "assigned_offerings": 0, "version": "v1"}],
            "totals": {"active": 1, "inactive": 0, "assigned_courses": 0},
        }})
        dialog = LecturerManagerDialog(None, portal)
        self.assertEqual(portal.calls, [("list_lecturers", {})])
        self.assertEqual(dialog.table.item(0, 4).text(), "Not recorded")
        dialog.close()


if __name__ == "__main__":
    unittest.main()
