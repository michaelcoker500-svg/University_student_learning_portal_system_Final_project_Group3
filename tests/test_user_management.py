import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication, QMessageBox

from frontend.portal import DashboardPage
from frontend.portal_client import Portal
from frontend.preview import PreviewPortal
from frontend.user_management import (
    ROLE_NAMES, ROLE_PERMISSION_REFERENCE, SEEDED_PERMISSION_CODES, PreviewUserStore, UserAccountForm,
    UserManagementWindow,
)


class UserManagementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def preview_portal(self):
        portal = PreviewPortal(); portal.login("preview", "preview")
        return portal

    def test_preview_directory_stats_and_records(self):
        portal = self.preview_portal(); window = UserManagementWindow(None, portal)
        self.assertIn("PREVIEW MODE", window.mode.text())
        self.assertEqual(window.metrics["total"].text(), "6")
        self.assertEqual(window.metrics["students"].text(), "2")
        self.assertEqual(window.metrics["lecturers"].text(), "1")
        self.assertEqual(window.metrics["inactive"].text(), "1")
        self.assertEqual(window.directory.rowCount(), 6)
        self.assertEqual(window.store.activities, [])
        window.close()

    def test_search_role_status_affiliation_filters_and_reset(self):
        portal = self.preview_portal(); window = UserManagementWindow(None, portal)
        window.search.setText("student.inactive")
        self.assertEqual(window.directory.rowCount(), 1)
        window.search.clear(); window.role_filter.setCurrentText("Lecturer")
        self.assertEqual(window.directory.rowCount(), 1)
        window.role_filter.setCurrentIndex(0); window.status_filter.setCurrentText("Inactive")
        self.assertEqual(window.directory.rowCount(), 1)
        window.status_filter.setCurrentIndex(0)
        programme = window.affiliation_filter.findData("Practice Programme")
        window.affiliation_filter.setCurrentIndex(programme)
        self.assertTrue(all(window.directory.item(row, 6).text() == "Practice Programme" for row in range(window.directory.rowCount())))
        window.reset_filters()
        self.assertEqual(window.directory.rowCount(), 6)
        window.close()

    def test_account_profile_displays_placeholders_without_secrets(self):
        portal = self.preview_portal(); window = UserManagementWindow(None, portal)
        row = next(i for i in range(window.directory.rowCount()) if window.directory.item(i, 2).text() == "student.preview")
        window.directory.selectRow(row)
        with patch("frontend.user_management.QMessageBox.information") as info:
            window.show_profile()
        body = info.call_args.args[2]
        self.assertIn("Email: Not provided", body)
        self.assertIn("Phone: Not provided", body)
        self.assertNotIn("password", body.casefold())
        self.assertNotIn("hash", body.casefold())
        window.close()

    def test_create_and_edit_account_validates_fields_and_duplicate_usernames(self):
        portal = self.preview_portal(); store = PreviewUserStore(portal)
        blank = {"full_name": "", "username": "", "role": "Student", "status": "Active"}
        with self.assertRaisesRegex(ValueError, "required"):
            store.add(blank)
        with self.assertRaisesRegex(ValueError, "already in use"):
            store.add({"full_name": "Duplicate", "username": "STUDENT.PREVIEW", "email": None, "phone": None,
                       "role": "Student", "department": "Practice Programme", "linked_type": "Student",
                       "linked_id": "PREVIEW-STUDENT-003", "status": "Active"})
        user = store.add({"full_name": "Created Preview Student", "username": "new.student", "email": None,
                          "phone": None, "role": "Student", "department": "Information Technology",
                          "linked_type": "Student", "linked_id": "PREVIEW-STUDENT-003", "status": "Inactive"})
        changed = dict(user, full_name="Edited Preview Student", status="Active")
        store.update(user["id"], changed)
        self.assertEqual(store.accounts[user["id"]]["full_name"], "Edited Preview Student")
        self.assertEqual(store.accounts[user["id"]]["status"], "Active")
        self.assertNotIn("password", store.accounts[user["id"]])

    def test_account_form_obeys_role_assignment_permission(self):
        portal = self.preview_portal(); store = PreviewUserStore(portal)
        registrar = UserAccountForm(None, store, can_manage_roles=False)
        self.assertFalse(registrar.role.isEnabled())
        self.assertEqual(registrar.values()["role"], "Student")
        self.assertTrue(registrar.values()["email"] is None)
        registrar.close()
        super_admin = UserAccountForm(None, store, can_manage_roles=True)
        self.assertTrue(super_admin.role.isEnabled())
        self.assertEqual(set(super_admin.role.itemText(i) for i in range(super_admin.role.count())), set(ROLE_NAMES))
        super_admin.role.setCurrentText("Lecturer")
        self.assertGreater(super_admin.linked.count(), 1)
        super_admin.linked.setCurrentIndex(2)
        super_admin.full_name.setText("Assigned Preview Lecturer")
        super_admin.username.setText("assigned.lecturer")
        self.assertEqual(super_admin.values()["role"], "Lecturer")
        self.assertEqual(super_admin.values()["linked_type"], "Lecturer")
        created = store.add(super_admin.values())
        self.assertEqual(created["role"], "Lecturer")
        self.assertEqual(created["linked_type"], "Lecturer")
        super_admin.close()

    def test_role_and_permission_reference_shows_only_project_roles(self):
        portal = self.preview_portal(); window = UserManagementWindow(None, portal)
        self.assertEqual([window.roles_table.item(row, 0).text() for row in range(window.roles_table.rowCount())], list(ROLE_NAMES))
        window.permission_role.setCurrentText("Administrator")
        codes = {window.permissions_table.item(row, 0).text(): window.permissions_table.item(row, 2).text()
                 for row in range(window.permissions_table.rowCount())}
        user_manage = next(value for key, value in codes.items() if key.endswith("users.manage"))
        role_manage = next(value for key, value in codes.items() if key.endswith("roles.manage"))
        self.assertEqual(user_manage, "Granted")
        self.assertEqual(role_manage, "Not granted")
        finance_catalogue = next(value for key, value in codes.items() if key.startswith("Finance") and "catalogue" in key)
        self.assertEqual(finance_catalogue, "Not defined")
        self.assertIn("reference", window.permission_note.text().casefold())
        self.assertEqual(ROLE_PERMISSION_REFERENCE["Super Administrator"], SEEDED_PERMISSION_CODES)
        window.close()

    def test_preview_role_simulation_changes_only_local_interface_access(self):
        portal = self.preview_portal(); window = UserManagementWindow(None, portal)
        original_user = dict(portal.user)
        window.preview_context.setCurrentText("Student")
        self.assertFalse(window.create_button.isEnabled())
        self.assertEqual(window.directory.rowCount(), 0)
        self.assertFalse(any(window.tabs.isTabVisible(i) for i in range(window.tabs.count())))
        window.preview_context.setCurrentText("Super Administrator")
        self.assertTrue(window.create_button.isEnabled())
        self.assertTrue(window.can_manage_roles)
        self.assertEqual(portal.user, original_user)
        self.assertIn("preview only", window.preview_context.toolTip().casefold())
        window.close()

    def test_account_status_requires_confirmation_and_logs_only_completed_preview_change(self):
        portal = self.preview_portal(); window = UserManagementWindow(None, portal)
        row = next(i for i in range(window.directory.rowCount()) if window.directory.item(i, 2).text() == "student.preview")
        window.directory.selectRow(row); account = window._selected_account()
        with patch("frontend.user_management.QMessageBox.question", return_value=QMessageBox.StandardButton.No), \
             patch("frontend.user_management.QMessageBox.information"):
            window.change_status()
        self.assertEqual(account["status"], "Active")
        self.assertEqual(window.store.activities, [])
        with patch("frontend.user_management.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes), \
             patch("frontend.user_management.QMessageBox.information"):
            window.change_status()
        self.assertEqual(window.store.accounts[account["id"]]["status"], "Inactive")
        self.assertEqual(window.store.activities[0]["action"], "Account inactive")
        self.assertNotIn("password", str(window.store.activities))
        window.tabs.setCurrentIndex(3); window.refresh_activity()
        self.assertEqual(window.activity_table.rowCount(), 1)
        window.close()

    def test_live_mode_has_no_fake_directory_or_enabled_writes(self):
        portal = Portal(); portal.user = {"name": "Administrator", "username": "admin", "roles": ["Administrator"], "staff": True}
        window = UserManagementWindow(None, portal)
        self.assertIsNone(window.store)
        self.assertIn("API UNAVAILABLE", window.mode.text())
        self.assertEqual(window.directory.rowCount(), 0)
        self.assertEqual(window.metrics["total"].text(), "Unavailable")
        self.assertFalse(window.create_button.isEnabled())
        self.assertFalse(window.edit_button.isEnabled())
        self.assertIn("Unavailable", window.permissions_table.item(0, 2).text())
        self.assertIn("not exposed", window.permission_note.text())
        window.close()

    def test_user_management_navigation_is_admin_only(self):
        portal = self.preview_portal(); portal.user = {"name": "Student", "roles": ["Student"], "staff": False}
        student_page = DashboardPage(portal)
        student_action = next(a for a in student_page.services_button.menu().actions() if a.text() == "User management")
        self.assertFalse(student_action.isVisible())
        student_page.close()
        portal.user = {"name": "Admin", "roles": ["Administrator"], "staff": True}
        with patch.object(DashboardPage, "open_user_management") as open_users:
            admin_page = DashboardPage(portal)
            action = next(a for a in admin_page.services_button.menu().actions() if a.text() == "User management")
            self.assertTrue(action.isVisible())
            action.trigger(); open_users.assert_called_once_with()
            admin_page.close()


if __name__ == "__main__":
    unittest.main()
