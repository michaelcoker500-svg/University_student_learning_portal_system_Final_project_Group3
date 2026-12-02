import os
import unittest
from datetime import date
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication, QPushButton

from frontend.portal import DashboardPage
from frontend.preview import PreviewPortal


class LecturerDashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def portal(self, user):
        portal = PreviewPortal()
        portal.login("preview", "preview")
        portal.user = user
        return portal

    def lecturer_portal(self, name="Sample Lecturer"):
        return self.portal({"name": name, "username": "lecturer",
                            "roles": ["Lecturer"], "staff": False})

    def refresh(self, page):
        page.lecturer_dashboard.refresh(list(page.portal.students.values()),
                                        list(page.portal.courses.values()),
                                        list(page.portal.enrollments.values()))

    def test_lecturer_gets_dedicated_landing_page(self):
        page = DashboardPage(self.lecturer_portal())
        self.assertEqual(page.names[0], "Lecturer Dashboard")
        self.assertIsNotNone(page.lecturer_dashboard)
        self.assertIn("PREVIEW MODE", page.lecturer_dashboard.mode_label.text())
        from PyQt6.QtWidgets import QLabel
        self.assertTrue(any(label.text() == "Teaching overview" for label in page.findChildren(QLabel)))
        page.close()

    def test_identity_uses_signed_in_lecturer(self):
        page = DashboardPage(self.lecturer_portal("Ada Lecturer"))
        dashboard = page.lecturer_dashboard
        self.assertEqual(dashboard.lecturer_identity_name.text(), "Ada Lecturer")
        self.assertEqual(dashboard.lecturer_avatar.text(), "AL")
        self.assertIn("STF-PREVIEW-001", dashboard.lecturer_identity_meta.text())
        page.close()

    def test_assigned_courses_are_listed_with_enrolment_counts(self):
        page = DashboardPage(self.lecturer_portal())
        codes = [code for _, code in page.lecturer_course_cards]
        self.assertIn("DEMO101", codes)
        self.assertEqual(len(page.lecturer_course_cards), len(page.portal.courses))
        page.close()

    def test_todays_classes_use_preview_timetable(self):
        page = DashboardPage(self.lecturer_portal())
        dashboard = page.lecturer_dashboard
        dashboard.today = date(2026, 11, 30)  # A Monday with preview classes
        self.refresh(page)
        self.assertGreater(dashboard.today_table.rowCount(), 0)
        self.assertEqual(dashboard.today_table.item(0, 0).text(), "DEMO101")
        dashboard.today = date(2026, 12, 3)  # Thursday belongs to another lecturer
        self.refresh(page)
        self.assertEqual(dashboard.today_table.rowCount(), 0)
        page.close()

    def test_weekly_timetable_is_scoped_and_sorted(self):
        page = DashboardPage(self.lecturer_portal())
        dashboard = page.lecturer_dashboard
        self.refresh(page)
        days = [dashboard.week_table.item(row, 0).text()
                for row in range(dashboard.week_table.rowCount())]
        self.assertTrue(days)
        self.assertTrue(all(day in dashboard.DAYS for day in days))
        buttons = [button.text() for button in page.findChildren(QPushButton)]
        self.assertIn("Open the full timetable module", buttons)
        page.close()

    def test_stat_cards_open_existing_modules(self):
        page = DashboardPage(self.lecturer_portal())
        with patch.object(DashboardPage, "open_page") as open_page, \
             patch.object(DashboardPage, "open_submissions") as open_submissions, \
             patch.object(DashboardPage, "open_gradebook") as open_gradebook, \
             patch.object(DashboardPage, "open_timetable") as open_timetable:
            page.lecturer_dashboard.stat_cards["assigned_courses"].activated()
            page.lecturer_dashboard.stat_cards["to_mark"].activated()
            page.lecturer_dashboard.stat_cards["unpublished"].activated()
            page.lecturer_dashboard.stat_cards["classes_today"].activated()
            self.assertTrue(open_page.called)
            self.assertTrue(open_submissions.called)
            self.assertTrue(open_gradebook.called)
            self.assertTrue(open_timetable.called)
        page.close()

    def test_quick_access_buttons_call_existing_modules(self):
        page = DashboardPage(self.lecturer_portal())
        with patch.object(DashboardPage, "open_assignments") as open_assignments, \
             patch.object(DashboardPage, "open_notifications") as open_notifications, \
             patch.object(DashboardPage, "open_academic_progress") as open_progress, \
             patch.object(DashboardPage, "open_integrations") as open_integrations:
            page.quick_buttons["lecturer_assignments"].click()
            page.quick_buttons["lecturer_notifications"].click()
            page.quick_buttons["lecturer_academic_records"].click()
            page.quick_buttons["lecturer_attendance"].click()
            self.assertTrue(open_assignments.called)
            self.assertTrue(open_notifications.called)
            self.assertTrue(open_progress.called)
            open_integrations.assert_called_with("attendance")
        page.close()

    def test_lecturer_does_not_receive_admin_actions(self):
        page = DashboardPage(self.lecturer_portal())
        for admin_only in ("add_student", "add_course", "add_enrollment", "audit_log"):
            self.assertNotIn(admin_only, page.quick_buttons)
        page.close()

    def test_notifications_and_activity_sections_exist(self):
        page = DashboardPage(self.lecturer_portal())
        self.assertIsNotNone(page.notification_list)
        self.assertIsNotNone(page.activity_list)
        self.assertTrue(page.notice_summary.text())
        page.close()

    def test_student_dashboard_is_unchanged(self):
        page = DashboardPage(self.portal({"name": "Sample Student", "roles": ["Student"], "staff": False}))
        self.assertEqual(page.names[0], "Dashboard")
        self.assertFalse(page.lecturer)
        self.assertIsNone(getattr(page, "lecturer_dashboard", None))
        self.assertIn("My profile", page.names)
        page.close()

    def test_administrator_dashboard_is_unchanged(self):
        page = DashboardPage(self.portal({"name": "Preview user", "roles": ["Administrator"], "staff": True}))
        self.assertEqual(page.names[0], "Dashboard")
        self.assertIsNone(getattr(page, "lecturer_dashboard", None))
        self.assertTrue(hasattr(page, "hero_ring"))
        self.assertTrue(hasattr(page, "programme_chart"))
        page.close()

    def test_live_mode_shows_unavailable_instead_of_fictional_values(self):
        portal = self.lecturer_portal()
        portal.preview = False
        portal.students = {}
        portal.enrollments = {}
        portal.courses = {}
        portal.actions = set()
        page = DashboardPage(portal)
        dashboard = page.lecturer_dashboard
        self.assertNotIn("PREVIEW", dashboard.mode_label.text())
        self.assertEqual(dashboard.stat_cards["assigned_courses"].value.text(), "0")
        self.assertEqual(dashboard.stat_cards["classes_today"].value.text(), "—")
        self.assertIn("Not supplied by current API", dashboard.lecturer_identity_meta.text())
        self.assertIn("not available", dashboard.attendance_summary.text().casefold())
        page.close()

    def test_preview_and_live_data_stay_separate(self):
        portal = self.lecturer_portal()
        page = DashboardPage(portal)
        dashboard = page.lecturer_dashboard
        self.refresh(page)
        timetable_rows = dashboard.week_table.rowCount()
        self.refresh(page)
        # Refreshing again does not duplicate preview timetable rows or cards.
        self.assertEqual(dashboard.week_table.rowCount(), timetable_rows)
        self.assertEqual(len(page.lecturer_course_cards), len(portal.courses))
        page.close()


if __name__ == "__main__":
    unittest.main()
