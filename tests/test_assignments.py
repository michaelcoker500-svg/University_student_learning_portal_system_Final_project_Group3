import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from frontend.assignments import AssignmentForm, AssignmentWindow
from frontend.portal_client import Portal
from frontend.preview import PreviewPortal


class AssignmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def make_preview(self):
        portal = PreviewPortal()
        portal.login("preview", "preview")
        return portal

    def test_preview_dashboard_and_lecturer_student_visibility(self):
        portal = self.make_preview()
        window = AssignmentWindow(None, portal)
        self.assertIn("PREVIEW MODE", window.mode.text())
        self.assertEqual(window.stats["total"].text(), "2")
        self.assertEqual(window.stats["draft"].text(), "1")
        self.assertEqual(len(window.visible_rows()), 2)
        self.assertEqual(window.course_filter.count(), 2)
        window.role_picker.setCurrentIndex(window.role_picker.findData("student"))
        self.assertEqual(len(window.visible_rows()), 1)
        self.assertEqual({row["status"] for row in window.visible_rows()}, {"Published"})
        self.assertEqual(window.course_filter.count(), 2)
        window.close()

    def test_preview_status_changes_and_student_does_not_see_drafts(self):
        portal = self.make_preview()
        window = AssignmentWindow(None, portal)
        draft = next(row for row in window.store.rows.values() if row["status"] == "Draft")
        window.table.selectRow(next(i for i in range(window.table.rowCount())
                                    if window.table.item(i, 0).data(256) == draft["id"]))
        window.publish()
        self.assertEqual(draft["status"], "Published")
        window.change_status("Closed")
        self.assertEqual(draft["status"], "Closed")
        window.change_status("Archived")
        self.assertEqual(draft["status"], "Archived")
        window.role_picker.setCurrentIndex(window.role_picker.findData("student"))
        self.assertNotIn(draft, window.visible_rows())
        window.close()

    def test_create_saves_draft_and_publish_separately_in_preview(self):
        portal = self.make_preview()
        window = AssignmentWindow(None, portal)
        values = {
            "title": "Created Preview Work", "description": "Fictional description",
            "instructions": "Fictional instructions", "course_id": 1,
            "course_code": "DEMO101", "course_title": "Introduction to Computing",
            "academic_year": "Practice year", "semester": "Practice term",
            "category": "Coursework", "issue_date": "2026-12-01", "deadline": "2026-12-12",
            "max_marks": 25, "submission_format": "PDF", "allowed_types": ".pdf",
            "max_size_mb": 5, "attachments": [],
        }

        class FormStub:
            def __init__(self, result): self._values = result; self.paths = []
            def exec(self): return 1
            def values(self): return dict(self._values), None

        with patch("frontend.assignments.AssignmentForm", return_value=FormStub(values)):
            window.create()
        created = next(row for row in window.store.rows.values() if row["title"] == "Created Preview Work")
        self.assertEqual(created["status"], "Draft")
        window.role_picker.setCurrentIndex(window.role_picker.findData("student"))
        self.assertNotIn(created, window.visible_rows())
        window.role_picker.setCurrentIndex(window.role_picker.findData("lecturer"))
        row_index = next(i for i in range(window.table.rowCount())
                         if window.table.item(i, 0).data(256) == created["id"])
        window.table.selectRow(row_index)
        window.publish()
        self.assertEqual(created["status"], "Published")
        window.role_picker.setCurrentIndex(window.role_picker.findData("student"))
        self.assertIn(created, window.visible_rows())
        window.close()

    def test_edit_assignment_details_and_open_preview_attachment(self):
        portal = self.make_preview()
        window = AssignmentWindow(None, portal)
        record = next(row for row in window.store.rows.values() if row["status"] == "Published")
        row_index = next(i for i in range(window.table.rowCount())
                         if window.table.item(i, 0).data(256) == record["id"])
        window.table.selectRow(row_index)
        edited = dict(record); edited["title"] = "Edited Preview Assignment"

        class FormStub:
            def __init__(self, values, paths): self._values = values; self.paths = paths
            def exec(self): return 1
            def values(self): return dict(self._values), None

        with patch("frontend.assignments.AssignmentForm", return_value=FormStub(edited, record["attachments"])):
            window.edit()
        self.assertEqual(record["title"], "Edited Preview Assignment")
        with patch("frontend.assignments.QMessageBox.information"), \
             patch("frontend.assignments.QInputDialog.getItem", return_value=(Path(record["attachments"][0]).name, True)), \
             patch("frontend.assignments.QDesktopServices.openUrl", return_value=True) as open_url:
            window.details()
            window.open_attachment()
        open_url.assert_called_once()
        window.close()

    def test_search_and_deadline_sections_filter_preview_records(self):
        portal = self.make_preview()
        window = AssignmentWindow(None, portal)
        window.search.setText("quiz")
        self.assertEqual([r["title"] for r in window.filtered_rows()], ["Practice Quiz"])
        window.search.clear()
        window.section.setCurrentIndex(window.section.findData("upcoming"))
        self.assertTrue(all(r["status"] == "Published" for r in window.filtered_rows()))
        window.close()

    def test_form_validates_required_fields_and_deadline_order(self):
        portal = self.make_preview()
        window = AssignmentWindow(None, portal)
        form = AssignmentForm(window, window.available_courses(), portal.lookups["semesters"])
        _, error = form.values()
        self.assertEqual(error, "Enter an assignment title.")
        form.title.setText("A sample task")
        form.description.setPlainText("Description")
        form.instructions.setPlainText("Instructions")
        form.issue.setDate(form.issue.date().addDays(3))
        form.deadline.setDate(form.issue.date().addDays(-1))
        _, error = form.values()
        self.assertEqual(error, "The deadline cannot be earlier than the issue date.")
        form.close(); window.close()

    def test_attachment_selection_removal_and_allowed_types(self):
        portal = self.make_preview()
        window = AssignmentWindow(None, portal)
        form = AssignmentForm(window, window.available_courses(), portal.lookups["semesters"])
        with tempfile.TemporaryDirectory() as temp:
            good = Path(temp) / "brief.pdf"; good.write_bytes(b"pdf-data")
            wrong = Path(temp) / "brief.exe"; wrong.write_bytes(b"bad")
            with patch("frontend.assignments.QFileDialog.getOpenFileNames", return_value=([str(good), str(wrong)], "")), \
                 patch("frontend.assignments.QMessageBox.warning") as warning:
                form.choose_files()
            self.assertEqual(form.paths, [str(good)])
            warning.assert_called_once()
            form.files.setCurrentRow(0); form.remove_file()
            self.assertEqual(form.paths, [])
        form.close(); window.close()

    def test_live_mode_shows_pending_integration_without_preview_records(self):
        portal = Portal(); portal.user = {"roles": ["Student"], "staff": False}
        window = AssignmentWindow(None, portal)
        self.assertIsNone(window.store)
        self.assertEqual(window.stats["total"].text(), "Unavailable")
        self.assertIn("unavailable", window.mode.text())
        self.assertEqual(window.table.rowCount(), 0)
        window.close()


if __name__ == "__main__":
    unittest.main()
