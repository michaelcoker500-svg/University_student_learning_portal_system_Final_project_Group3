import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from frontend.learning_materials import LearningMaterialsWindow, MaterialFormDialog
from frontend.portal_client import Portal
from frontend.preview import PreviewPortal


class LearningMaterialsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def preview_portal(self):
        portal = PreviewPortal()
        portal.login("preview", "preview")
        return portal

    def test_preview_resources_and_dashboard_counts_are_local(self):
        portal = self.preview_portal()
        window = LearningMaterialsWindow(None, portal)
        self.assertIn("PREVIEW MODE", window.mode.text())
        self.assertEqual(window.total_label.text(), "2")
        self.assertEqual(window.course_total_label.text(), "1")
        self.assertEqual(window.store.rows[1]["attachment"].endswith(".pdf"), True)
        self.assertTrue(Path(window.store.rows[1]["attachment"]).is_file())
        window.close()

    def test_student_view_only_includes_enrolled_course_materials(self):
        portal = self.preview_portal()
        window = LearningMaterialsWindow(None, portal)
        window.role_picker.setCurrentIndex(window.role_picker.findData("student"))
        self.assertEqual(len(window.visible_materials()), 2)
        window.course_filter.setCurrentIndex(0)
        window.search.setText("reading")
        self.assertEqual(len(window._filtered(None)), 1)
        self.assertEqual(window._filtered(None)[0]["category"], "Reading Materials")
        window.close()

    def test_live_mode_has_no_fictional_records_or_zero_claims(self):
        portal = Portal()
        portal.user = {"roles": ["Student"], "staff": False}
        window = LearningMaterialsWindow(None, portal)
        self.assertFalse(window.preview)
        self.assertEqual(window.total_label.text(), "Unavailable")
        self.assertIn("unavailable", window.mode.text())
        self.assertIsNone(window.store)
        window.close()

    def test_file_picker_shows_type_and_size_and_rejects_unknown_file_types(self):
        portal = self.preview_portal()
        window = LearningMaterialsWindow(None, portal)
        form = MaterialFormDialog(window, list(portal.courses.values()), portal.lookups["semesters"])
        with tempfile.TemporaryDirectory() as temp:
            valid = Path(temp) / "handout.txt"
            valid.write_text("preview", encoding="utf-8")
            with patch("frontend.learning_materials.QFileDialog.getOpenFileName", return_value=(str(valid), "")):
                form.choose_file()
            self.assertIn("TXT", form.attachment.text())
            self.assertIn("7 bytes", form.attachment.text())
            invalid = Path(temp) / "program.exe"
            invalid.write_bytes(b"binary")
            with patch("frontend.learning_materials.QFileDialog.getOpenFileName", return_value=(str(invalid), "")), \
                 patch("frontend.learning_materials.QMessageBox.warning") as warning:
                form.choose_file()
            warning.assert_called_once()
            self.assertTrue(form.file_path.endswith("handout.txt"))
        form.close(); window.close()

    def test_pdf_preview_and_download_use_only_local_preview_file(self):
        portal = self.preview_portal()
        window = LearningMaterialsWindow(None, portal)
        table = window.tables[None][0]
        pdf_row = next(row for row in range(table.rowCount()) if table.item(row, 6).text().endswith("PDF"))
        table.selectRow(pdf_row)
        with patch("frontend.learning_materials.QMessageBox.information"), \
             patch("frontend.learning_materials.QDesktopServices.openUrl", return_value=True) as open_url:
            window.preview_pdf()
        open_url.assert_called_once()
        with tempfile.TemporaryDirectory() as temp:
            destination = str(Path(temp) / "saved-preview.pdf")
            with patch("frontend.learning_materials.QFileDialog.getSaveFileName", return_value=(destination, "")), \
                 patch("frontend.learning_materials.QMessageBox.information"):
                window.download()
            self.assertTrue(Path(destination).is_file())
            self.assertEqual(Path(destination).read_bytes()[:8], b"%PDF-1.4")
        window.close()


if __name__ == "__main__":
    unittest.main()
