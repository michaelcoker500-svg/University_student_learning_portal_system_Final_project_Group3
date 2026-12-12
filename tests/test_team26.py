import unittest
from backend import portal_service  # Register the same lecturer actions used by the host.
from backend.portal_data import Access, PortalError
from backend import academic_ops, team26


def allowed(role, *permissions):
    return academic_ops.capabilities(
        Access(1, "local", "Test", {role}, set(permissions))
    )


class Team26(unittest.TestCase):
    def test_registration(self):
        for f in team26.READS + team26.WRITES:
            self.assertIs(academic_ops.OPERATIONS[f.__name__], f)
            self.assertEqual(f.__name__ in academic_ops.WRITES, f in team26.WRITES)

    def test_students(self):
        a = allowed("Student", "courses.view_own", "attendance.view_own")
        self.assertIn("my_classes", a)
        self.assertNotIn("class_students", a)
        self.assertNotIn("qr_checkin_report", a)

    def test_lecturer(self):
        a = allowed("Lecturer", "grades.assigned", "attendance.view")
        self.assertIn("qr_session_history", a)
        self.assertIn("document_history", a)
        self.assertNotIn("transfer_class_student", a)

    def test_registrar(self):
        a = allowed(
            "Registrar", "students.view", "enrollments.view", "enrollments.update"
        )
        self.assertIn("remove_class_student", a)
        self.assertNotIn("transfer_class_student", a)

    def test_access(self):
        self.assertNotIn("assign_user_role", allowed("Administrator", "roles.manage"))
        self.assertIn("assign_user_role", allowed("Super Administrator", "roles.manage"))

    def test_no_empty_or_duplicate_batches(self):
        for b in ([], [1, 1], [True], list(range(1, 102))):
            with self.assertRaises(PortalError):
                team26.bulk_allocate_students(None, None, 1, b)

    def test_correction_reason(self):
        with self.assertRaises(PortalError):
            team26.remove_class_member(None, Access(1, "", "", set(), set()), 1, " ")

    def test_typed_permission(self):
        with self.assertRaises(PortalError):
            team26.change_access(None, None, "Registrar", "false", "reason", user_id=2)
