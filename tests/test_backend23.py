"""Offline contract and file safety tests for the academic operations release."""

import io
import unittest
import zipfile
from backend.portal_data import Access, PortalError
from backend import academic_ops, documents, secure_backup
from cryptography.exceptions import InvalidTag


class ReleaseTests(unittest.TestCase):
    def test_student_scope(self):
        w = Access(1, "test", "Test", {"Student"}, {"grades.own", "courses.view_own"})
        actions = academic_ops.capabilities(w)
        self.assertIn("request_registration", actions)
        self.assertIn("academic_progress", actions)
        self.assertFalse(
            actions
            & {
                "registration_queue",
                "export_csv",
                "admin_health",
                "submission_report",
                "save_submission_grade",
                "finance_report",
            }
        )
        self.assertTrue(actions <= academic_ops.OPERATIONS.keys())

    def test_teacher_scope(self):
        w = Access(
            1, "test", "Test", {"Lecturer"}, {"grades.assigned", "attendance.record"}
        )
        actions = academic_ops.capabilities(w)
        self.assertTrue({"lecturer_check_in", "link_assignment"} <= actions)
        self.assertFalse(
            actions & {"decide_registration", "create_survey", "admin_summary"}
        )
        self.assertTrue(actions <= academic_ops.OPERATIONS.keys())

    def test_pdf(self):
        from pypdf import PdfWriter

        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        b = io.BytesIO()
        writer.write(b)
        documents.validate("notes.pdf", b.getvalue(), False)
        with self.assertRaises(PortalError):
            documents.validate("renamed.pdf", b"abc", True)
        with self.assertRaises(PortalError):
            documents.validate("notes.exe", b.getvalue(), True)

    def test_docx(self):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr(
                "[Content_Types].xml",
                '<Types><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
            )
            z.writestr(
                "word/document.xml",
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"/>',
            )
        documents.validate("submission.docx", b.getvalue(), True)
        with self.assertRaises(PortalError):
            documents.validate("notes.docx", b.getvalue(), False)
        with zipfile.ZipFile(b, "a") as z:
            z.writestr("word/vbaProject.bin", b"")
        with self.assertRaises(PortalError):
            documents.validate("submission.docx", b.getvalue(), True)

    def test_backup(self):
        import secrets

        p = secrets.token_hex(16)
        encrypted = io.BytesIO()
        original = b"Sample" * 200000
        secure_backup.encrypt(io.BytesIO(original), encrypted, p)
        encrypted.seek(0)
        recovered = io.BytesIO()
        secure_backup.decrypt(encrypted, recovered, p)
        self.assertEqual(original, recovered.getvalue())
        with self.assertRaises(InvalidTag):
            secure_backup.decrypt(
                io.BytesIO(encrypted.getvalue()), io.BytesIO(), p + "wrong"
            )
        with self.assertRaises(ValueError):
            secure_backup.decrypt(
                io.BytesIO(encrypted.getvalue()[:-20]), io.BytesIO(), p
            )

    def test_interval(self):
        with self.assertRaises(PortalError):
            academic_ops.interval("2026-12-01T09:00:00Z", "2026-12-01T09:00:00Z")
        with self.assertRaises(PortalError):
            academic_ops.interval("2026-12-01T09:00", "2026-12-01T12:00")
