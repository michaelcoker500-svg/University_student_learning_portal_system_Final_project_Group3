import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from frontend.preview import PreviewPortal
from frontend.portal_client import Portal
from frontend.submissions import SubmissionForm, SubmissionsWindow


class SubmissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def make_preview(self):
        portal = PreviewPortal(); portal.login("preview", "preview")
        return portal

    def test_preview_student_and_lecturer_views_use_assignment_scope(self):
        portal = self.make_preview()
        window = SubmissionsWindow(None, portal)
        self.assertIn("PREVIEW MODE", window.mode.text())
        self.assertTrue(window.student_assignments())
        self.assertTrue(window.eligible_students(next(iter(window.assignment_store.rows.values()))))
        self.assertEqual(window.store.latest(1, "PREVIEW-001")["status"], "Submitted")
        self.assertEqual(window.store.latest(1, "PREVIEW-002")["status"], "Returned")
        window.role_picker.setCurrentIndex(window.role_picker.findData("lecturer"))
        self.assertTrue(window.lecturer_table.rowCount() > 0)
        self.assertEqual(window.lecturer_stats["eligible"].text(), str(len(window.store.roster)))
        window.close()

    def test_submission_files_validate_types_size_multiplicity_and_removal(self):
        portal = self.make_preview()
        window = SubmissionsWindow(None, portal)
        assignment = next(a for a in window.assignment_store.rows.values() if a["status"] == "Published")
        form = SubmissionForm(window, assignment, 1)
        with tempfile.TemporaryDirectory() as temp:
            good = Path(temp) / "answer.pdf"; good.write_bytes(b"pdf-content")
            wrong = Path(temp) / "answer.exe"; wrong.write_bytes(b"invalid")
            with patch("frontend.submissions.QFileDialog.getOpenFileNames", return_value=([str(good), str(wrong)], "")), \
                 patch("frontend.submissions.QMessageBox.warning") as warning:
                form.choose_files()
            self.assertEqual(form.paths, [str(good)])
            warning.assert_called_once()
            form.files.setCurrentRow(0); form.remove_file()
            self.assertEqual(form.paths, [])
        form.close(); window.close()

    def test_attempts_are_versioned_and_late_status_uses_deadline(self):
        portal = self.make_preview(); window = SubmissionsWindow(None, portal)
        assignment = next(a for a in window.assignment_store.rows.values() if a["status"] == "Published")
        student = next(r for r in window.store.roster if r["number"] == "PREVIEW-003")
        with tempfile.TemporaryDirectory() as temp:
            file1 = Path(temp) / "first.pdf"; file1.write_bytes(b"one")
            first = window.store.add_attempt(assignment, student, [str(file1)], "first")
            file2 = Path(temp) / "second.pdf"; file2.write_bytes(b"two")
            second = window.store.add_attempt(assignment, student, [str(file2)], "second")
        self.assertEqual((first["attempt"], second["attempt"]), (1, 2))
        self.assertNotEqual(first["files"][0], second["files"][0])
        self.assertEqual(len(window.store.attempts(assignment["id"], student["number"])), 2)
        past = dict(assignment, id=987, deadline="2000-01-01", status="Published")
        past["allow_resubmissions"] = True
        with tempfile.TemporaryDirectory() as temp:
            file3 = Path(temp) / "late.pdf"; file3.write_bytes(b"late")
            late = window.store.add_attempt(past, student, [str(file3)])
        self.assertEqual(late["status"], "Submitted Late")
        window.close()

    def test_student_submit_flow_confirms_and_creates_local_receipt(self):
        portal = self.make_preview(); window = SubmissionsWindow(None, portal)
        window.student_picker.setCurrentIndex(window.student_picker.findData("PREVIEW-003"))
        assignment = next(a for a in window.student_assignments() if a["status"] == "Published")
        row = next(i for i in range(window.student_table.rowCount())
                   if window.student_table.item(i, 0).data(256) == assignment["id"])
        window.student_table.selectRow(row)
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "work.pdf"; source.write_bytes(b"local work")

            class FormStub:
                paths = [str(source)]
                comment = type("Comment", (), {"toPlainText": lambda self: "Preview comment"})()
                def __init__(self, *_args): pass
                def exec(self): return 1

            with patch("frontend.submissions.SubmissionForm", FormStub), \
                 patch("frontend.submissions.QMessageBox.question", return_value=__import__("PyQt6.QtWidgets", fromlist=["QMessageBox"]).QMessageBox.StandardButton.Yes), \
                 patch("frontend.submissions.QMessageBox.information") as receipt:
                window.submit_selected()
            attempt = window.store.latest(assignment["id"], "PREVIEW-003")
            self.assertEqual(attempt["status"], "Submitted")
            self.assertTrue(Path(attempt["files"][0]).is_file())
            receipt.assert_called_once()
        window.close()

    def test_live_mode_contains_no_fake_submissions(self):
        portal = Portal(); portal.user = {"roles": ["Student"], "staff": False}
        window = SubmissionsWindow(None, portal)
        self.assertFalse(window.preview)
        self.assertIsNone(window.store)
        self.assertEqual(window.student_table.rowCount(), 0)
        self.assertIn("unavailable", window.mode.text())
        self.assertEqual(window.student_stats["available"].text(), "Unavailable")
        window.close()


if __name__ == "__main__":
    unittest.main()
