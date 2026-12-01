import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QDate
from PyQt6.QtWidgets import QApplication

from frontend.portal_client import Portal
from frontend.preview import PreviewPortal
from frontend.portal import DashboardPage
from frontend.timetable import PreviewTimetableStore, TimetableEntryDialog, TimetableWindow, validate_entry


class TimetableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def preview_portal(self):
        portal = PreviewPortal()
        portal.login("preview", "preview")
        return portal

    def test_preview_records_are_labelled_and_stats_match_store(self):
        portal = self.preview_portal()
        window = TimetableWindow(None, portal)
        self.assertIn("PREVIEW MODE", window.mode.text())
        self.assertTrue(window.add_button.isEnabled())
        self.assertEqual(int(window.stat_labels["classes"].text()), len(window.store.rows))
        self.assertEqual(window.register.rowCount(), len(window.store.rows))
        self.assertTrue(all(row["notes"].startswith("Fictional") for row in window.store.rows))
        window.close()

    def test_week_and_day_views_and_date_navigation(self):
        portal = self.preview_portal()
        window = TimetableWindow(None, portal)
        start = window.date_picker.date()
        window.next.click()
        self.assertEqual(window.date_picker.date(), start.addDays(7))
        window.current.click()
        self.assertEqual(window.date_picker.date(), QDate.currentDate())
        monday = QDate.currentDate().addDays((7 - QDate.currentDate().dayOfWeek() + 1) % 7)
        window.date_picker.setDate(monday)
        window.tabs.setCurrentIndex(1)
        self.assertGreater(window.daily.rowCount(), 0)
        window.tabs.setCurrentIndex(0)
        monday_column = 1
        self.assertTrue(any(window.weekly.item(row, monday_column).text() for row in range(window.weekly.rowCount())))
        window.close()

    def test_search_and_filters_reduce_schedule(self):
        portal = self.preview_portal()
        window = TimetableWindow(None, portal)
        window.search.setText("DEMO103")
        self.assertEqual(window.register.rowCount(), 1)
        window.search.clear()
        window.day_filter.setCurrentText("Wednesday")
        self.assertTrue(all(window.register.item(row, 0).text() == "Wednesday" for row in range(window.register.rowCount())))
        window.day_filter.setCurrentText("All days")
        window.course_filter.setCurrentIndex(window.course_filter.findData("DEMO101"))
        self.assertEqual(window.register.rowCount(), 1)
        window.close()

    def test_store_add_edit_and_validation(self):
        portal = self.preview_portal(); store = PreviewTimetableStore(portal)
        entry = dict(store.rows[0], id=None, day="Saturday", start="11:00", end="12:00", room="Room Z")
        added = store.add(entry)
        self.assertEqual(added["day"], "Saturday")
        changed = dict(added, notes="Updated preview note")
        store.update(added["id"], changed)
        self.assertEqual(store.rows[-1]["notes"], "Updated preview note")
        invalid = dict(changed, start="13:00", end="12:00")
        self.assertIn("later than", validate_entry(invalid, store.rows, added["id"]))
        missing = dict(changed, lecturer="")
        self.assertIn("required", validate_entry(missing, store.rows, added["id"]))

    def test_lecturer_room_and_course_overlaps_are_reported(self):
        portal = self.preview_portal(); store = PreviewTimetableStore(portal)
        base = dict(store.rows[0], day="Monday", start="09:00", end="10:00")
        lecturer_conflict = dict(base, day="Tuesday", lecturer="Sample Lecturer", room="A different room")
        other_day = dict(store.rows[1], day="Tuesday", start="09:30", end="10:30")
        self.assertIn("Lecturer conflict", validate_entry(lecturer_conflict, [other_day]))
        room_conflict = dict(base, day="Tuesday", lecturer="Someone else", room="Shared")
        other_room = dict(other_day, lecturer="Another Lecturer", room="Shared")
        self.assertIn("Room conflict", validate_entry(room_conflict, [other_room]))
        course_conflict = dict(base, day="Tuesday", lecturer="Someone else", room="Other", course_code="DEMO102")
        other_course = dict(other_day, course_code="DEMO102", lecturer="Different", room="Different room")
        self.assertIn("Course conflict", validate_entry(course_conflict, [other_course]))

    def test_student_and_lecturer_views_are_scoped(self):
        portal = self.preview_portal()
        portal.user = {"name": "Sample Student", "roles": ["Student"], "staff": False, "student_number": "PREVIEW-001"}
        student = TimetableWindow(None, portal)
        self.assertFalse(student.add_button.isEnabled())
        self.assertEqual({student.register.item(row, 2).text().split(" · ")[0] for row in range(student.register.rowCount())}, {"DEMO101"})
        student.close()
        portal.user = {"name": "Sample Lecturer", "roles": ["Lecturer"], "staff": False}
        lecturer = TimetableWindow(None, portal)
        self.assertFalse(lecturer.add_button.isEnabled())
        self.assertTrue(all(lecturer.register.item(row, 3).text() == "Sample Lecturer" for row in range(lecturer.register.rowCount())))
        lecturer.close()

    def test_live_mode_has_no_preview_rows_or_management(self):
        portal = Portal(); portal.user = {"name": "Student", "roles": ["Student"], "staff": False}
        window = TimetableWindow(None, portal)
        self.assertIsNone(window.store)
        self.assertEqual(window.register.rowCount(), 0)
        self.assertIn("backend integration pending", window.mode.text())
        self.assertFalse(window.add_button.isEnabled())
        self.assertEqual(window.stat_labels["classes"].text(), "Unavailable")
        window.close()

    def test_academic_tools_menu_opens_timetable_module(self):
        portal = self.preview_portal()
        with patch.object(DashboardPage, "open_timetable") as open_timetable:
            page = DashboardPage(portal)
            action = next(action for action in page.services_button.menu().actions() if action.text() == "Timetable")
            action.trigger()
            open_timetable.assert_called_once_with()
            page.close()

    def test_entry_form_initializes_and_keeps_preview_only_values(self):
        portal = self.preview_portal(); row = PreviewTimetableStore(portal).rows[0]
        dialog = TimetableEntryDialog(None, list(portal.courses.values()), [row["semester"]], [row["programme"]], row)
        self.assertEqual(dialog.values()["start"], row["start"])
        self.assertEqual(dialog.values()["course_code"], row["course_code"])
        dialog.close()

    def test_pdf_export_generates_unofficial_preview_document(self):
        portal = self.preview_portal(); window = TimetableWindow(None, portal)
        with tempfile.TemporaryDirectory() as temp:
            destination = str(Path(temp) / "schedule.pdf")
            with patch("PyQt6.QtWidgets.QFileDialog.getSaveFileName", return_value=(destination, "PDF files (*.pdf)")), \
                 patch("frontend.timetable.QMessageBox.information"):
                window.export_pdf()
            self.assertTrue(Path(destination).is_file())
            self.assertTrue(Path(destination).read_bytes().startswith(b"%PDF"))
        window.close()


if __name__ == "__main__":
    unittest.main()
