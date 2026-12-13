import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from frontend.finance import FinanceWindow, FeeStructureDialog, PaymentDialog, PreviewFinanceStore, PAID, PARTIAL, UNPAID
from frontend.portal import DashboardPage
from frontend.portal_client import Portal
from frontend.preview import PreviewPortal


class FinanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def preview_portal(self):
        portal = PreviewPortal(); portal.login("preview", "preview")
        return portal

    def test_preview_dashboard_counts_are_calculated_from_session_data(self):
        portal = self.preview_portal(); window = FinanceWindow(None, portal)
        self.assertIn("PREVIEW MODE", window.mode.text())
        self.assertEqual(window.account_table.rowCount(), 4)
        statuses = {window.account_table.item(row, 8).text() for row in range(window.account_table.rowCount())}
        self.assertEqual(statuses, {PAID, PARTIAL, UNPAID})
        self.assertEqual(window.metrics["fully"].text(), "1")
        self.assertEqual(window.metrics["partial"].text(), "2")
        self.assertEqual(window.metrics["unpaid"].text(), "1")
        self.assertTrue(window.chart_labels["trend"].values)
        self.assertTrue(window.chart_labels["paid_due"].values)
        self.assertIn("Tuition", window.account_table.item(0, 4).text())
        window.close()

    def test_structure_create_edit_and_fee_calculation(self):
        portal = self.preview_portal(); store = PreviewFinanceStore(portal)
        values = {"programme": "New Preview Programme", "academic_year": "Preview 2027", "semester": "Semester 2",
                  "categories": {"Tuition": 800, "Library": 25}}
        created = store.add_structure(values)
        self.assertEqual(sum(created["categories"].values()), 825)
        self.assertEqual(store.expected({"programme": "New Preview Programme"}, "Preview 2027", "Semester 2"), 825)
        edited = dict(values, categories={"Tuition": 900, "Other approved fee": 35})
        store.add_structure(edited, created["id"])
        self.assertEqual(store.expected({"programme": "New Preview Programme"}, "Preview 2027", "Semester 2"), 935)
        with self.assertRaisesRegex(ValueError, "already exists"):
            store.add_structure(values)

    def test_payment_validation_duplicate_reference_and_status_calculation(self):
        portal = self.preview_portal(); store = PreviewFinanceStore(portal)
        student = store.students[1]
        values = {"student_id": student["id"], "student_name": "spoofed", "programme": "spoofed",
                  "payment_date": "2026-01-20", "amount": 10, "method": "Cash", "reference": "Unique-Ref",
                  "academic_year": "Preview Academic Year 2026", "semester": "Semester 1", "category": "Tuition",
                  "notes": "", "recorded_by": "Finance"}
        payment = store.record_payment(values)
        self.assertEqual(payment["student_name"], student["name"])
        with self.assertRaisesRegex(ValueError, "already been used"):
            store.record_payment(dict(values, reference="unique-ref"))
        with self.assertRaisesRegex(ValueError, "greater than zero"):
            store.record_payment(dict(values, reference="another-ref", amount=0))
        self.assertEqual(store.account(store.students[0])["status"], PAID)
        self.assertEqual(store.account(store.students[1])["status"], PARTIAL)
        self.assertEqual(store.account(store.students[3])["status"], UNPAID)

    def test_history_filters_and_payment_correction_keep_original_record(self):
        portal = self.preview_portal(); window = FinanceWindow(None, portal)
        self.assertEqual(window.history_table.rowCount(), 4)
        window.payment_method.setCurrentText("Cash")
        self.assertEqual(window.history_table.rowCount(), 1)
        payment = window._selected_record(window.history_table)
        if payment is None:
            window.history_table.selectRow(0); payment = window._selected_record(window.history_table)
        store_row = window.store.payments[payment["id"]]
        window.store.reverse_payment(payment["id"], "Preview correction reason")
        self.assertEqual(store_row["status"], "Reversed")
        self.assertEqual(store_row["correction_reason"], "Preview correction reason")
        self.assertIn(store_row, window.store.payments.values())
        window.close()

    def test_student_sees_only_own_finance_and_no_staff_controls(self):
        portal = self.preview_portal()
        portal.user = {"name": "Preview Student", "roles": ["Student"], "staff": False, "student_number": "PREVIEW-001"}
        window = FinanceWindow(None, portal)
        self.assertEqual(window.account_table.rowCount(), 1)
        self.assertEqual(window.account_table.item(0, 0).text(), "PREVIEW-001")
        self.assertTrue(all(window.history_table.item(row, 3).text() == "PREVIEW-001" for row in range(window.history_table.rowCount())))
        self.assertFalse(window.record_button.isEnabled())
        self.assertFalse(window.structure_add.isEnabled())
        self.assertFalse(window.tabs.isTabVisible(1))
        self.assertFalse(window.tabs.isTabVisible(4))
        window.close()

    def test_student_without_matching_id_sees_no_finance_rows_or_totals(self):
        portal = self.preview_portal()
        portal.user = {"name": "Unknown Student", "roles": ["Student"], "staff": False}
        window = FinanceWindow(None, portal)
        self.assertEqual(window.account_table.rowCount(), 0)
        self.assertEqual(window.history_table.rowCount(), 0)
        self.assertIn("No matching", window.metrics["expected"].text())
        window.close()

    def test_lecturer_is_denied_and_finance_staff_can_manage_preview(self):
        portal = self.preview_portal(); portal.user = {"name": "Lecturer", "roles": ["Lecturer"], "staff": True}
        lecturer = FinanceWindow(None, portal)
        self.assertFalse(lecturer.record_button.isEnabled())
        self.assertFalse(any(lecturer.tabs.isTabVisible(i) for i in range(lecturer.tabs.count())))
        lecturer.close()
        portal.user = {"name": "Finance Staff", "roles": ["Finance"], "staff": True}
        staff = FinanceWindow(None, portal)
        self.assertTrue(staff.record_button.isEnabled())
        self.assertTrue(staff.structure_add.isEnabled())
        staff.close()

    def test_academic_tools_menu_opens_finance_module(self):
        portal = self.preview_portal()
        with patch.object(DashboardPage, "open_finance") as open_finance:
            page = DashboardPage(portal)
            action = next(action for action in page.services_button.menu().actions() if action.text() == "School fees and finance")
            action.trigger()
            open_finance.assert_called_once_with()
            page.close()

    def test_payment_dialog_and_fee_structure_dialog_collect_values(self):
        portal = self.preview_portal(); store = PreviewFinanceStore(portal)
        payment = PaymentDialog(None, store)
        self.assertTrue(payment.category.count() > 0)
        payment.reference.setText("Dialog-Preview-Ref"); payment.amount.setValue(20)
        values = payment.values()
        self.assertEqual(values["student_id"], store.students[0]["id"])
        self.assertEqual(values["reference"], "Dialog-Preview-Ref")
        payment.close()
        structure = FeeStructureDialog(None, [s["programme"] for s in store.students])
        values = structure.values()
        self.assertTrue(values["categories"])
        structure.close()

    def test_receipt_statement_and_report_export_pdf(self):
        portal = self.preview_portal(); window = FinanceWindow(None, portal)
        with tempfile.TemporaryDirectory() as temp:
            receipt_path = str(Path(temp) / "receipt.pdf")
            window.history_table.selectRow(0)
            with patch("PyQt6.QtWidgets.QFileDialog.getSaveFileName", return_value=(receipt_path, "PDF files (*.pdf)")), \
                 patch("frontend.finance.QMessageBox.information"):
                window.export_receipt()
            self.assertTrue(Path(receipt_path).read_bytes().startswith(b"%PDF"))
            statement_path = str(Path(temp) / "statement.pdf")
            window.account_table.selectRow(0)
            with patch("PyQt6.QtWidgets.QFileDialog.getSaveFileName", return_value=(statement_path, "PDF files (*.pdf)")), \
                 patch("frontend.finance.QMessageBox.information"):
                window.export_statement()
            self.assertTrue(Path(statement_path).read_bytes().startswith(b"%PDF"))
            report_path = str(Path(temp) / "report.pdf")
            with patch("PyQt6.QtWidgets.QFileDialog.getSaveFileName", return_value=(report_path, "PDF files (*.pdf)")), \
                 patch("frontend.finance.QMessageBox.information"):
                window.export_report()
            self.assertTrue(Path(report_path).read_bytes().startswith(b"%PDF"))
        window.close()

    def test_reports_calculate_fictional_totals(self):
        portal = self.preview_portal(); window = FinanceWindow(None, portal)
        window.report_type.setCurrentText("Fee collection summary")
        self.assertGreater(window.report_table.rowCount(), 0)
        self.assertIn("SLE", window.report_table.item(0, 1).text())
        window.report_type.setCurrentText("Outstanding balances")
        self.assertEqual(window.report_table.rowCount(), 3)
        window.close()

    def test_live_mode_has_no_fake_records_or_payment_controls(self):
        portal = Portal(); portal.user = {"name": "Administrator", "roles": ["Administrator"], "staff": True}
        window = FinanceWindow(None, portal)
        self.assertIsNone(window.store)
        self.assertIn("API UNAVAILABLE", window.mode.text())
        self.assertFalse(window.record_button.isEnabled())
        self.assertEqual(window.account_table.rowCount(), 0)
        self.assertTrue(window.tabs.isTabVisible(0))
        self.assertTrue(window.tabs.isTabVisible(1))
        self.assertTrue(window.tabs.isTabVisible(4))
        window.close()


if __name__ == "__main__":
    unittest.main()
