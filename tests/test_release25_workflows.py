import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import QApplication, QDialog
from frontend.portal import StudentPortalApp, application_stylesheet
from frontend.preview import PreviewPortal


class DesktopAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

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
