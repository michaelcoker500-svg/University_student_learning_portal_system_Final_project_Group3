import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from frontend.academic_progress import AcademicProgressWindow
from frontend.preview import PreviewPortal
from frontend.reports_analytics import ReportsAnalyticsWindow
from frontend.portal import DashboardPage


class AcademicProgressAndReportsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def preview_portal(self):
        portal = PreviewPortal()
        portal.login("preview", "preview")
        return portal

    def test_academic_progress_preview_is_explicit_and_contains_example_rows(self):
        window = AcademicProgressWindow(None, self.preview_portal())
        self.assertIn("PREVIEW MODE", window.mode.text())
        self.assertIn("unofficial", window.mode.text())
        self.assertEqual(window.table.rowCount(), 6)
        self.assertEqual(window.metric_labels["students"].text(), "3")
        self.assertEqual(window.metric_labels["registered"].text(), "20")
        self.assertEqual(window.metric_labels["earned"].text(), "10")
        self.assertEqual(window.alerts.count(), 3)
        self.assertIn("preview only", window.updates.item(0).text())
        labels = [label.text() for label in window.findChildren(type(window.mode))]
        self.assertTrue(any("Performance by semester" in text for text in labels))
        self.assertTrue(any("Performance by programme" in text for text in labels))
        self.assertTrue(any("Performance by course" in text for text in labels))
        self.assertTrue(any("grade distribution: unavailable" in text for text in labels))
        self.assertTrue(any("GPA/CGPA" in label.text() for label in window.findChildren(type(window.mode))))
        window.close()

    def test_student_progress_view_only_contains_its_linked_preview_student(self):
        portal = self.preview_portal()
        portal.user = {"name": "Sample Student", "roles": ["Student"], "staff": False}
        window = AcademicProgressWindow(None, portal)
        self.assertEqual(window.table.rowCount(), 2)
        self.assertEqual(window.table.item(0, 0).text(), "PREVIEW-001")
        self.assertEqual(window.student_filter.count(), 2)
        window.close()

    def test_student_without_unique_identifier_cannot_see_duplicate_name_records(self):
        portal = self.preview_portal()
        portal.preview = False
        portal.user = {"name": "Shared Student", "roles": ["Student"], "staff": False}
        portal.students = {
            1: SimpleNamespace(number="STU-001", name="Shared Student", programme="Practice",
                               department="Faculty", admitted_on=None),
            2: SimpleNamespace(number="STU-002", name="Shared Student", programme="Practice",
                               department="Faculty", admitted_on=None),
        }
        portal.courses = {1: SimpleNamespace(code="DEMO101", title="Computing", credits=3)}
        portal.enrollments = {
            1: SimpleNamespace(student_number="STU-001", course_code="DEMO101", course="Computing",
                               term="Semester 1 / Preview Year", status="enrolled"),
            2: SimpleNamespace(student_number="STU-002", course_code="DEMO101", course="Computing",
                               term="Semester 1 / Preview Year", status="enrolled"),
        }
        window = AcademicProgressWindow(None, portal)
        self.assertEqual(window.table.rowCount(), 0)
        window.close()

    def test_live_rows_show_registered_credits_without_inventing_earned_credits(self):
        portal = self.preview_portal()
        portal.preview = False
        portal.user = {"name": "Sample Student", "student_number": "PREVIEW-001",
                       "roles": ["Student"], "staff": False}
        window = AcademicProgressWindow(None, portal)
        self.assertEqual(window.table.rowCount(), 1)
        self.assertEqual(window.table.item(0, 5).text(), "DEMO101")
        self.assertEqual(window.table.item(0, 7).text(), "3")
        self.assertEqual(window.table.item(0, 8).text(), "Not supplied by current API")
        self.assertEqual(window.metric_labels["registered"].text(), "3")
        self.assertEqual(window.metric_labels["earned"].text(), "Not supplied")
        window.close()

    def test_academic_progress_filters_by_student_year_semester_and_course(self):
        window = AcademicProgressWindow(None, self.preview_portal())
        window.programme.setCurrentText("Business Studies")
        self.assertEqual(window.table.rowCount(), 2)
        window.year.setCurrentText("Preview Year 2025/26")
        self.assertEqual(window.table.rowCount(), 2)
        window.semester.setCurrentText("Semester 2")
        self.assertEqual(window.table.rowCount(), 1)
        self.assertEqual(window.table.item(0, 5).text(), "BUS120")
        window.close()

    def test_selected_profile_summarizes_only_that_students_available_records(self):
        window = AcademicProgressWindow(None, self.preview_portal())
        window.table.selectRow(0)
        self.assertIn("Registered credits: 7", window.profile.text())
        self.assertIn("Earned credits: 3", window.profile.text())
        self.assertIn("Outstanding credits: 4", window.profile.text())
        self.assertIn("GPA/CGPA", window.profile.text())
        window.close()

    def test_academic_progress_does_not_append_another_students_gradebook_marks(self):
        portal = self.preview_portal()
        portal.preview = False
        portal.user = {"name": "Sample Student", "student_number": "PREVIEW-001",
                       "roles": ["Student"], "staff": False}
        portal.actions.add("gradebook")
        window = AcademicProgressWindow(None, portal)
        initial = window.table.rowCount()
        window._gradebook_loaded({"results": [
            {"student_number": "PREVIEW-002", "course_code": "BUS110", "mark_percent": 99},
            {"course_code": "DEMO101", "mark_percent": 76},
        ]})
        self.assertEqual(window.table.rowCount(), initial + 1)
        self.assertTrue(all(window.table.item(row, 0).text() == "PREVIEW-001"
                            for row in range(window.table.rowCount())))
        chart_labels = [label.text() for label in window.findChildren(type(window.mode))]
        self.assertFalse(any("illustrative preview averages" in text for text in chart_labels))
        self.assertTrue(any("Published assessment marks only" in text for text in chart_labels))
        window.close()

    def test_live_progress_does_not_invent_gpa_or_credit_calculations(self):
        portal = self.preview_portal()
        portal.preview = False
        portal.students = {}
        portal.enrollments = {}
        portal.actions = set()
        window = AcademicProgressWindow(None, portal)
        self.assertEqual(window.table.rowCount(), 0)
        self.assertTrue(any("GPA/CGPA" in label.text() for label in window.findChildren(type(window.mode))))
        self.assertEqual(window.metric_labels["results"].text(), "0")
        window.close()

    def test_reports_filter_visible_snapshot_and_keep_preview_explicit(self):
        window = ReportsAnalyticsWindow(None, self.preview_portal())
        self.assertIn("PREVIEW MODE", window.mode.text())
        self.assertEqual(window.table.rowCount(), 1)
        window.report.setCurrentText("Students")
        self.assertEqual(window.table.rowCount(), 1)
        window.search.setText("no matching student")
        self.assertEqual(window.table.rowCount(), 0)
        self.assertFalse(window.empty.isHidden())
        window.close()

    def test_reports_do_not_mix_fictional_attendance_with_preview_snapshot(self):
        portal = self.preview_portal()
        portal.actions.update({"attendance_snapshot", "attendance_reports"})
        window = ReportsAnalyticsWindow(None, portal)
        window.report.setCurrentText("Attendance")
        self.assertEqual(window.table.rowCount(), 0)
        self.assertIn("not available", window.filter_note.text().casefold())
        window.close()

    def test_preview_reports_reuse_existing_assignment_submission_and_timetable_stores(self):
        portal = self.preview_portal()
        window = ReportsAnalyticsWindow(None, portal)
        window.report.setCurrentText("Assignments")
        self.assertGreater(window.table.rowCount(), 0)
        self.assertIn("fictional", window.filter_note.text().casefold())
        window.report.setCurrentText("Submissions")
        self.assertGreater(window.table.rowCount(), 0)
        window.report.setCurrentText("Timetable")
        self.assertGreater(window.table.rowCount(), 0)
        window.close()

    def test_finance_report_is_not_listed_to_lecturers(self):
        portal = self.preview_portal()
        portal.user = {"name": "Sample Lecturer", "roles": ["Lecturer"], "staff": False}
        window = ReportsAnalyticsWindow(None, portal)
        available = [window.report.itemText(i) for i in range(window.report.count())]
        self.assertNotIn("Finance", available)
        self.assertIn("Assignments", available)
        window.close()

    def test_csv_export_writes_filtered_report_rows(self):
        window = ReportsAnalyticsWindow(None, self.preview_portal())
        window.report.setCurrentText("Courses")
        with tempfile.TemporaryDirectory() as tmp:
            target = str(Path(tmp) / "courses.csv")
            with patch("frontend.reports_analytics.QFileDialog.getSaveFileName", return_value=(target, "CSV")), \
                 patch("frontend.reports_analytics.QMessageBox.information"):
                window.export_csv()
            content = Path(target).read_text(encoding="utf-8-sig")
            self.assertIn("Course code", content)
            self.assertIn("DEMO101", content)
        window.close()

    def test_dashboard_integration_keeps_admin_and_student_routes_available(self):
        admin = DashboardPage(self.preview_portal())
        self.assertTrue(callable(admin.open_academic_progress))
        self.assertTrue(callable(admin.open_reports_analytics))
        admin.close()
        portal = self.preview_portal()
        portal.user = {"name": "Sample Student", "roles": ["Student"], "staff": False}
        student = DashboardPage(portal)
        self.assertTrue(student.lecturer is False)
        self.assertIn("My profile", student.names)
        student.close()

    def test_lecturer_landing_is_role_specific_and_has_existing_tool_shortcuts(self):
        portal = self.preview_portal()
        portal.user = {"name": "Sample Lecturer", "roles": ["Lecturer"], "staff": False}
        dashboard = DashboardPage(portal)
        self.assertEqual(dashboard.names[0], "Lecturer Dashboard")
        teaching = [label for label in dashboard.findChildren(__import__("PyQt6.QtWidgets", fromlist=["QLabel"]).QLabel)
                    if label.text() == "Teaching overview"]
        self.assertTrue(teaching)
        dashboard.close()


if __name__ == "__main__":
    unittest.main()
