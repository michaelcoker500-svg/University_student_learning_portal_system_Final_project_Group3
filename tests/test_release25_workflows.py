import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QSettings, QTimer
from PyQt6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QListWidget
from frontend.portal import DashboardPage, RecordForm, StudentPortalApp, application_stylesheet
from frontend.academic_services import ServiceWindow
from frontend.preview import PreviewPortal


class DesktopAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def dashboard(self, role="Administrator"):
        portal = PreviewPortal()
        portal.login("", "")
        portal.user.update(roles=[role], staff=role in {"Super Administrator", "Administrator", "Registrar"})
        page = DashboardPage(portal)
        self.addCleanup(page.close)
        return page

    def test_role_navigation_and_supported_window_sizes(self):
        for role, directory in (("Super Administrator", "Students"), ("Administrator", "Students"),
                                ("Registrar", "Students"), ("Lecturer", "My students"), ("Student", "My profile")):
            with self.subTest(role=role):
                page = self.dashboard(role)
                self.assertEqual(page.names[1], directory)
                page.show()
                for width, height in ((1366, 768), (1600, 900), (1920, 1080)):
                    page.resize(width, height)
                    page.show_page(1)
                    self.app.processEvents()
                    self.assertEqual(page.heading.text(), directory)
                    self.assertLess(page.sidebar.geometry().right(), page.pages.mapTo(page, page.pages.rect().topLeft()).x())
                page.close()

    def test_directory_search_opens_matching_course(self):
        page = self.dashboard()
        page.global_search.setText("demo101")
        def open_result():
            dialog = self.app.activeModalWidget()
            items = dialog.findChild(QListWidget)
            items.setCurrentRow(0)
            dialog.accept()
        QTimer.singleShot(0, open_result)
        page.search_records()
        self.assertEqual(page.pages.currentIndex(), 2)
        self.assertEqual(page.selected("courses").code, "DEMO101")

    def test_validation_preserves_typed_fields_and_normalises_only_on_save(self):
        form = RecordForm(None, "Course details")
        form.line("code", "Code", "math101")
        form.line("title", "Course name")
        def correct():
            button = form.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Save)
            button.click()
            form.inputs["title"].setText("Algebra")
            button.click()
        QTimer.singleShot(0, correct)
        with patch("frontend.portal.QMessageBox.warning") as warning:
            result = form.values(lambda fields: DashboardPage.validate_fields("add_course", fields))
        warning.assert_called_once()
        self.assertEqual(result, {"code": "MATH101", "title": "Algebra"})

    def test_search_module_checks_current_capability(self):
        page = self.dashboard()
        dialog = ServiceWindow(page, "search_portal", {}, "lecture")
        dialog.render([{"kind": "assignment", "id": 1, "title": "Lecture"}])
        dialog.table.selectRow(0)
        with patch.object(page, "open_assignments") as open_module:
            with self.assertRaises(ValueError):
                dialog.open_search_module()
            page.portal.actions.add("list_resources")
            dialog.open_search_module()
            open_module.assert_called_once()

    def test_retired_dashboard_discards_late_results(self):
        page = self.dashboard()
        page.stop_sync()
        page.portal.logout()
        page.portal.login("", "")
        page.inbox_count_loaded({"unread": 5, "items": []})
        page.recent_activity_loaded({"entries": [{"actor_name": "old account"}]})
        self.assertFalse(hasattr(page, "live_inbox"))
        self.assertEqual(page.recent_audit_entries, [])

    def test_theme_preserves_selection_session_and_preferences(self):
        old_style = self.app.styleSheet()
        old_theme = self.app.property("uslpTheme")
        self.addCleanup(self.app.setStyleSheet, old_style)
        self.addCleanup(self.app.setProperty, "uslpTheme", old_theme)
        self.app.setProperty("uslpTheme", "light")
        window = StudentPortalApp(PreviewPortal())
        self.addCleanup(window.close)
        page = window.dashboard_page
        page.show_page(1)
        table = page.tables["students"]
        table.selectRow(0)
        selected = table.currentRow()
        students = page.portal.students
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "appearance.ini")
            settings = QSettings(path, QSettings.Format.IniFormat)
            with patch("frontend.portal.QSettings", return_value=settings), patch.object(
                page.portal, "request", side_effect=AssertionError("theme triggered a request")
            ):
                page.toggle_theme()
                settings.sync()
                self.assertEqual(QSettings(path, QSettings.Format.IniFormat).value("appearance"), "dark")
                dialog = QDialog(page)
                dialog.ensurePolished()
                self.assertEqual(dialog.palette().window().color().name(), "#1d1f23")
                self.assertTrue(page.enrollment_chart.dark)
                page.toggle_theme()
                self.assertEqual(self.app.styleSheet(), application_stylesheet("light"))
        self.assertIs(window.dashboard_page, page)
        self.assertIs(page.portal.students, students)
        self.assertEqual(page.pages.currentIndex(), 1)
        self.assertEqual(table.currentRow(), selected)
