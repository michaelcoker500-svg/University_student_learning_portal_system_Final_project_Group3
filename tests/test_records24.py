"""Regression checks for the combined desktop and host installation."""

import os
import unittest
from unittest.mock import patch
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtWidgets import QApplication
from frontend import academic_services as ui

try:
    from backend import records24 as r, academic_ops
    from backend.portal_data import Access, PortalError
except ModuleNotFoundError as exc:
    if exc.name not in {"sqlalchemy", "psycopg", "argon2", "backend", "cryptography"}:
        raise
    r = None


@unittest.skipIf(r is None, "Host dependency set required")
class Policy(unittest.TestCase):
    def test_grade_scale(self):
        for mark, grade in zip(
            [0, 39.99, 40, 44.99, 45, 50, 55, 60, 65, 70, 74.99, 75, 79.99, 80, 100],
            "F F D D C- C C+ B- B B+ B+ A- A- A A".split(),
        ):
            self.assertEqual(r.classify(mark)[0], grade)
        self.assertEqual(r.classify(75)[1], "Distinction")

    def test_invalid_marks(self):
        for n in ["NaN", None, False, 40.001, 101, -1, "Infinity"]:
            with self.assertRaises(PortalError):
                r.classify(n)

    def test_student_scope(self):
        s = Access(1, "test", "test", {"Student"}, {"grades.own", "courses.view_own"})
        self.assertIn("transcript", r.actions(s))
        self.assertFalse(
            r.actions(s)
            & {
                "propose_pass",
                "decide_result",
                "performance_report",
                "set_weight",
                "review_teaching",
                "allocate_payment",
            }
        )

    def test_teacher_scope(self):
        t = Access(1, "test", "test", {"Lecturer"}, {"grades.assigned"})
        self.assertIn("propose_result", r.actions(t))
        self.assertNotIn("decide_result", r.actions(t))

    def test_route_mapping(self):
        routed = {key for group in (ui.GROUPS, ui.CONTEXT, ui.CHILD) for d in group.values() for key in d}
        for action in r.READS + r.WRITES:
            self.assertIn(action.__name__, routed)
            self.assertIs(academic_ops.OPERATIONS[action.__name__], action)
            self.assertEqual(action in r.WRITES, action.__name__ in academic_ops.WRITES)


class Desktop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_pdf(self):
        doc = ui.report_pdf("Test", [{"grade": "A-", "note": "<test>"}], 0)
        self.assertTrue(doc.startswith(b"%PDF-"))

    def test_selected_receipt(self):
        p = SimpleNamespace(portal=SimpleNamespace())
        self.assertEqual(
            ui.prepare(p, "payment_receipt", {"id": 5, "kind": "payment"}), {"payment_id": 5}
        )
        with self.assertRaises(ValueError):
            ui.prepare(p, "payment_receipt", {"id": 5, "kind": "charge"})

    def test_form(self):
        from PyQt6.QtWidgets import QWidget

        p = QWidget()
        p.portal = SimpleNamespace()
        with patch.object(
            ui.Form,
            "values",
            return_value={"rule_reference": "pending", "grade_points": "", "include_in_gpa": False},
        ):
            row = ui.prepare(p, "propose_result", {"enrollment_id": 11, "weighted_percent": "70"})
            self.assertEqual(
                row,
                dict(enrollment_id=11, percentage="70", rule_reference="pending", include_in_gpa=False),
            )
            with self.assertRaises(ValueError):
                ui.prepare(p, "propose_result", {"weighted_percent": None})
