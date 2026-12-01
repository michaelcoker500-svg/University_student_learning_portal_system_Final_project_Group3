"""User directory and role reference UI; writable data exists only in preview mode."""
from datetime import date, datetime, timedelta
import re

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPushButton, QTabWidget, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)


ROLE_DESCRIPTIONS = {
    "Super Administrator": "Manage accounts, roles and academic records",
    "Administrator": "Manage operational academic records",
    "Registrar": "Manage students, academic structure and enrollment",
    "Lecturer": "Work with assigned course offerings",
    "Student": "View the linked student profile and enrolled courses",
}
ROLE_NAMES = tuple(ROLE_DESCRIPTIONS)
ACCOUNT_STATUSES = ("Active", "Inactive")

# These are the permission codes present in the project's SQL setup files.
# They are a reference catalogue, not a claim about a connected database's grants.
PERMISSIONS = {
    "students.view": "View student records",
    "students.create": "Register students",
    "students.update": "Update student details",
    "students.deactivate": "Deactivate students",
    "students.delete": "Delete an unreferenced student",
    "lecturers.manage": "Manage lecturer profiles",
    "academics.manage": "Manage departments, programmes and academic periods",
    "courses.view": "View courses and offerings",
    "courses.view_own": "View courses in the linked student's enrolments",
    "courses.manage": "Manage courses and teaching assignments",
    "enrollments.view": "View enrollment records",
    "enrollments.view_own": "View only the linked student's enrolments",
    "enrollments.create": "Create enrollments",
    "enrollments.update": "Withdraw or complete enrollments",
    "enrollments.delete": "Delete an enrollment with no attendance history",
    "attendance.view": "View attendance",
    "attendance.view_own": "View personal attendance history",
    "attendance.record": "Record attendance",
    "attendance.correct": "Correct attendance with a reason",
    "lessons.record": "Record completed lessons in an authorised offering",
    "grades.institution": "Access institution gradebook records where granted",
    "grades.assigned": "Access gradebook records for assigned lecturer offerings",
    "grades.own": "View published grades for the linked student",
    "notifications.send": "Send notifications to a permitted recipient",
    "users.manage": "Manage application accounts",
    "roles.manage": "Manage role assignments and permissions",
    "audit.view": "View administrative change history",
}
SEEDED_PERMISSION_CODES = set(PERMISSIONS) - {"grades.institution", "grades.assigned", "grades.own", "notifications.send"}
STUDENT_ONLY_PERMISSIONS = {"students.view_own", "courses.view_own", "enrollments.view_own", "attendance.view_own"}
ROLE_PERMISSION_REFERENCE = {
    "Super Administrator": set(SEEDED_PERMISSION_CODES),
    "Administrator": set(SEEDED_PERMISSION_CODES) - {"roles.manage"} - STUDENT_ONLY_PERMISSIONS,
    "Registrar": {"students.view", "students.create", "students.update", "students.deactivate",
                   "academics.manage", "courses.view", "courses.manage", "enrollments.view",
                   "enrollments.create", "enrollments.update", "attendance.view", "lessons.record"},
    "Lecturer": {"students.view", "courses.view", "enrollments.view", "attendance.view",
                 "attendance.record", "lessons.record"},
    "Student": {"students.view_own", "courses.view_own", "enrollments.view_own", "attendance.view_own"},
}
PERMISSION_MODULES = {
    "students": "Student management", "lecturers": "Lecturer management", "academics": "Academic structure",
    "courses": "Course management", "enrollments": "Enrolment management", "attendance": "Attendance",
    "lessons": "Academic progress", "grades": "Gradebook and grading", "notifications": "Notifications",
    "users": "User management", "roles": "User management", "audit": "Account activity",
}


class PreviewUserStore:
    """Fictional account records and session-local audit events for preview mode."""
    def __init__(self, portal):
        self.accounts = {}
        self.activities = []
        self.next_id = 1
        today = date.today()
        students = list(portal.students.values())
        student = students[0] if students else None
        linked_students = [
            {"id": student.number, "name": student.name, "department": student.programme}
            for student in students
        ]
        if not linked_students:
            linked_students.append({"id": "PREVIEW-STUDENT-001", "name": "Sample Preview Student", "department": "Practice Programme"})
        linked_students.append({"id": "PREVIEW-STUDENT-002", "name": "Another Preview Student", "department": "Business Studies"})
        linked_students.append({"id": "PREVIEW-STUDENT-003", "name": "Unlinked Preview Student", "department": "Information Technology"})
        lecturers = portal.lookups.get("lecturers", [])
        linked_lecturers = [{"id": str(row.get("id", "")), "name": row.get("name", "Sample Lecturer"),
                             "department": "Practice Department"} for row in lecturers]
        if not linked_lecturers:
            linked_lecturers.append({"id": "PREVIEW-LECTURER-001", "name": "Sample Preview Lecturer", "department": "Practice Department"})
        linked_lecturers.append({"id": "PREVIEW-LECTURER-002", "name": "Another Preview Lecturer", "department": "Business Studies"})
        self.linked_students, self.linked_lecturers = linked_students, linked_lecturers
        self.add({"full_name": linked_students[0]["name"], "username": "student.preview", "email": None,
                  "phone": None, "role": "Student", "department": linked_students[0]["department"],
                  "linked_type": "Student", "linked_id": linked_students[0]["id"], "status": "Active",
                  "created_at": (today - timedelta(days=110)).isoformat(), "last_login": (today - timedelta(days=1)).isoformat()})
        self.add({"full_name": linked_lecturers[0]["name"], "username": "lecturer.preview", "email": None,
                  "phone": None, "role": "Lecturer", "department": linked_lecturers[0]["department"],
                  "linked_type": "Lecturer", "linked_id": linked_lecturers[0]["id"], "status": "Active",
                  "created_at": (today - timedelta(days=80)).isoformat(), "last_login": (today - timedelta(days=2)).isoformat()})
        self.add({"full_name": "Preview Registrar", "username": "registrar.preview", "email": None,
                  "phone": None, "role": "Registrar", "department": "Academic Administration",
                  "linked_type": "", "linked_id": "", "status": "Active",
                  "created_at": (today - timedelta(days=60)).isoformat(), "last_login": None})
        self.add({"full_name": "Preview Administrator", "username": "administrator.preview", "email": None,
                  "phone": None, "role": "Administrator", "department": "Administration",
                  "linked_type": "", "linked_id": "", "status": "Active",
                  "created_at": (today - timedelta(days=30)).isoformat(), "last_login": (today - timedelta(days=3)).isoformat()})
        self.add({"full_name": "Inactive Preview Student", "username": "student.inactive", "email": None,
                  "phone": None, "role": "Student", "department": "Business Studies",
                  "linked_type": "Student", "linked_id": linked_students[1]["id"], "status": "Inactive",
                  "created_at": (today - timedelta(days=15)).isoformat(), "last_login": None})
        self.add({"full_name": "Preview Super Administrator", "username": "superadmin.preview", "email": None,
                  "phone": None, "role": "Super Administrator", "department": "Administration",
                  "linked_type": "", "linked_id": "", "status": "Active",
                  "created_at": (today - timedelta(days=5)).isoformat(), "last_login": None})

    def add(self, values):
        username = str(values.get("username", "")).strip().lower()
        if any(row["username"] == username and row["id"] != values.get("id") for row in self.accounts.values()):
            raise ValueError("That username is already in use in the preview directory.")
        self._validate(values, ignore_id=values.get("id"))
        account_id = values.get("id") or self.next_id
        if not values.get("id"):
            self.next_id += 1
        row = dict(values, id=account_id, username=username)
        row.setdefault("created_at", datetime.now().isoformat(timespec="seconds"))
        row.setdefault("last_login", None)
        self.accounts[account_id] = row
        return row

    def update(self, account_id, values):
        current = self.accounts[account_id]
        username = str(values["username"]).strip().lower()
        if any(row["username"] == username and row["id"] != account_id for row in self.accounts.values()):
            raise ValueError("That username is already in use in the preview directory.")
        self._validate(values, ignore_id=account_id)
        self.accounts[account_id] = {**current, **values, "id": account_id, "username": username}
        return self.accounts[account_id]

    def _validate(self, values, ignore_id=None):
        if not str(values.get("full_name", "")).strip() or not str(values.get("username", "")).strip():
            raise ValueError("Full name and username are required.")
        username = str(values["username"]).strip()
        if len(username) > 80 or re.search(r"\s", username):
            raise ValueError("Username must be 80 characters or fewer and cannot contain spaces.")
        if values.get("role") not in ROLE_NAMES:
            raise ValueError("Choose a role defined by the project.")
        if values.get("status") not in ACCOUNT_STATUSES:
            raise ValueError("Choose a supported account status.")
        email = str(values.get("email") or "").strip()
        if email and (email.count("@") != 1 or any(c.isspace() for c in email) or "." not in email.rsplit("@", 1)[-1]):
            raise ValueError("Enter a valid email address or leave it blank.")
        linked_type, linked_id = values.get("linked_type", ""), str(values.get("linked_id", ""))
        candidates = self.linked_students if linked_type == "Student" else self.linked_lecturers if linked_type == "Lecturer" else []
        if values["role"] in {"Student", "Lecturer"} and not any(str(p["id"]) == linked_id for p in candidates):
            raise ValueError(f"Link this {values['role'].lower()} account to an available {values['role'].lower()} record.")
        if linked_id and any(row["linked_type"] == linked_type and str(row["linked_id"]) == linked_id and row["id"] != ignore_id for row in self.accounts.values()):
            raise ValueError("That student or lecturer profile is already linked to an account.")

    def log(self, actor, account, action, result="Preview only"):
        self.activities.insert(0, {"time": datetime.now().isoformat(timespec="seconds"), "actor": actor,
                                   "action": action, "account_id": account["id"],
                                   "username": account["username"], "result": result})


class RoleChart(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent); self.values = {}; self.setMinimumHeight(120)

    def set_values(self, values):
        self.values = dict(values); self.update()

    def paintEvent(self, event):
        painter = QPainter(self); painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bounds = self.rect().adjusted(8, 8, -8, -8)
        if not self.values:
            painter.setPen(self.palette().color(self.foregroundRole()))
            painter.drawText(bounds, Qt.AlignmentFlag.AlignCenter, "Account distribution unavailable")
            return
        max_count = max(self.values.values(), default=0) or 1
        row_height = max(20, bounds.height() // len(self.values))
        for index, (role, count) in enumerate(self.values.items()):
            y = bounds.top() + index * row_height
            painter.setPen(self.palette().color(self.foregroundRole()))
            painter.drawText(bounds.left(), y, 125, row_height, Qt.AlignmentFlag.AlignVCenter, role)
            x = bounds.left() + 132; width = max(1, int((bounds.width() - 190) * count / max_count))
            painter.setPen(Qt.PenStyle.NoPen); painter.setBrush(QColor("#2874A6" if index % 2 == 0 else "#E4572E"))
            painter.drawRoundedRect(x, y + 5, width, row_height - 10, 4, 4)
            painter.setPen(self.palette().color(self.foregroundRole()))
            painter.drawText(x + width + 6, y, 45, row_height, Qt.AlignmentFlag.AlignVCenter, str(count))


class UserAccountForm(QDialog):
    def __init__(self, parent, store, current=None, can_manage_roles=False):
        super().__init__(parent); self.store = store; self.current = current
        self.can_manage_roles = can_manage_roles
        self.setWindowTitle("Edit preview account" if current else "Create preview account")
        layout = QVBoxLayout(self); form = QFormLayout()
        self.full_name = QLineEdit((current or {}).get("full_name", "")); self.full_name.setMaxLength(160)
        self.username = QLineEdit((current or {}).get("username", "")); self.username.setMaxLength(80)
        self.email = QLineEdit((current or {}).get("email") or ""); self.phone = QLineEdit((current or {}).get("phone") or "")
        self.role = QComboBox()
        allowed = ROLE_NAMES if can_manage_roles else (current["role"],) if current else ("Student",)
        self.role.addItems(allowed)
        self.role.setEnabled(can_manage_roles)
        if current: self.role.setCurrentText(current["role"])
        self.department = QComboBox(); self.department.setEditable(True)
        departments = [r.get("name", "") for r in store.linked_students + store.linked_lecturers]
        self.department.addItems(sorted(set(filter(None, departments)) | {"Administration", "Academic Administration"}))
        self.department.setCurrentText((current or {}).get("department", ""))
        self.linked = QComboBox()
        self.status = QComboBox(); self.status.addItems(ACCOUNT_STATUSES)
        if current: self.status.setCurrentText(current.get("status", "Active"))
        self.role.currentTextChanged.connect(self._refresh_linked)
        self._refresh_linked()
        for label, widget in (("Full name", self.full_name), ("Username", self.username), ("Email (optional)", self.email),
                              ("Phone (optional)", self.phone), ("Role", self.role), ("Department / programme", self.department),
                              ("Linked student / lecturer profile", self.linked), ("Account status", self.status)):
            form.addRow(label, widget)
        layout.addLayout(form)
        note = QLabel("Preview only · no login password is created or stored. Live account and credential setup require backend support.")
        note.setWordWrap(True); note.setObjectName("panelDescription"); layout.addWidget(note)
        buttons = QHBoxLayout(); save = QPushButton("Save preview account"); cancel = QPushButton("Cancel")
        save.clicked.connect(self.accept); cancel.clicked.connect(self.reject); buttons.addWidget(save); buttons.addWidget(cancel); layout.addLayout(buttons)

    def _refresh_linked(self, *_):
        role = self.role.currentText()
        self.linked.clear()
        if role == "Student":
            choices, kind = self.store.linked_students, "Student"
        elif role == "Lecturer":
            choices, kind = self.store.linked_lecturers, "Lecturer"
        else:
            choices, kind = [], ""
        self.linked.addItem("No linked profile", ("", ""))
        for row in choices: self.linked.addItem(f"{row['id']} · {row['name']}", (kind, str(row["id"])))
        if self.current and self.current.get("linked_type") == kind:
            wanted = (kind, str(self.current.get("linked_id", "")))
            index = self.linked.findData(wanted)
            if index >= 0: self.linked.setCurrentIndex(index)

    def values(self):
        linked = self.linked.currentData() or ("", "")
        return {"full_name": self.full_name.text().strip(), "username": self.username.text().strip().lower(),
                "email": self.email.text().strip() or None, "phone": self.phone.text().strip() or None,
                "role": self.role.currentText(), "department": self.department.currentText().strip(),
                "linked_type": linked[0], "linked_id": linked[1], "status": self.status.currentText()}


class UserManagementWindow(QDialog):
    def __init__(self, parent, portal):
        super().__init__(parent); self.portal = portal; self.preview = bool(portal.preview)
        self.user = dict(portal.user); self.roles = set(self.user.get("roles", []))
        self.is_super_admin = "Super Administrator" in self.roles
        self.is_admin = self.is_super_admin or "Administrator" in self.roles
        self.can_manage_accounts = self.preview and self.is_admin
        self.can_manage_roles = self.preview and self.is_super_admin
        self.store = None
        if self.preview:
            self.store = getattr(portal, "preview_user_management", None)
            if self.store is None:
                self.store = PreviewUserStore(portal); portal.preview_user_management = self.store
        self.setWindowTitle("User Management and Permissions"); self.resize(1160, 790)
        root = QVBoxLayout(self); top = QHBoxLayout()
        heading = QLabel("User Management"); heading.setObjectName("pageHeading"); top.addWidget(heading); top.addStretch()
        self.preview_context = QComboBox()
        if self.preview:
            self.preview_context.addItems(ROLE_NAMES)
            initial_role = next((role for role in ROLE_NAMES if role in self.roles), "Administrator")
            self.preview_context.setCurrentText(initial_role)
            self.preview_context.setAccessibleName("Preview role simulation; does not change the signed-in account")
            self.preview_context.setToolTip("Preview only: tests role-based controls in this window and does not change the signed-in account.")
            top.addWidget(QLabel("Simulate role (preview only)")); top.addWidget(self.preview_context)
            self.preview_context.currentTextChanged.connect(self._switch_preview_context)
        self.mode = QLabel("PREVIEW MODE · fictional accounts · session-only" if self.preview else "USER API UNAVAILABLE · read-only integration pending")
        self.mode.setObjectName("panelDescription"); top.addWidget(self.mode); root.addLayout(top)
        self.status_message = QLabel(self._message()); self.status_message.setWordWrap(True); self.status_message.setObjectName("panelDescription"); root.addWidget(self.status_message)
        self.tabs = QTabWidget(); root.addWidget(self.tabs)
        self._build_dashboard(); self._build_directory(); self._build_roles(); self._build_activity()
        close = QPushButton("Close"); close.clicked.connect(self.accept); root.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)
        self._apply_access(); self.refresh_all()

    def _switch_preview_context(self, role):
        if not self.preview or role not in ROLE_NAMES: return
        self.roles = {role}
        self.is_super_admin = role == "Super Administrator"
        self.is_admin = role in {"Administrator", "Super Administrator"}
        self.can_manage_accounts = self.preview and self.is_admin
        self.can_manage_roles = self.preview and self.is_super_admin
        self.status_message.setText(self._message())
        self._apply_access(); self.refresh_all()

    def _message(self):
        if not self.preview:
            return "The existing API has no user-directory, account-write, role-list, or permission-list operation. Live changes are unavailable."
        if self.can_manage_roles:
            return "Fictional preview accounts only · account changes are local to this preview session. Role assignments follow the project's existing role set."
        if self.can_manage_accounts:
            return "Fictional preview accounts only · this role can manage accounts, while role assignment and permission changes are reserved for Super Administrator."
        return "Your role cannot manage user accounts. Account and permission controls are restricted to authorised administrators."

    def _build_dashboard(self):
        page = QWidget(); layout = QVBoxLayout(page); grid = QGridLayout(); self.metrics = {}
        labels = (("total", "Registered accounts"), ("students", "Student accounts"), ("lecturers", "Lecturer accounts"),
                  ("administrators", "Administrative accounts"), ("active", "Active"), ("inactive", "Inactive"))
        for i, (key, text) in enumerate(labels):
            card = QVBoxLayout(); value = QLabel("Unavailable"); value.setObjectName("welcomeHeading")
            caption = QLabel(text); caption.setObjectName("cardTitle"); card.addWidget(value); card.addWidget(caption)
            grid.addLayout(card, i // 3, i % 3); self.metrics[key] = value
        layout.addLayout(grid)
        distribution_title = QLabel("Account distribution by role"); distribution_title.setObjectName("cardTitle"); layout.addWidget(distribution_title)
        self.chart = RoleChart(); layout.addWidget(self.chart)
        recent_title = QLabel("Recently created accounts"); recent_title.setObjectName("cardTitle"); layout.addWidget(recent_title)
        self.recent_table = self._table(["Created", "Full name", "Username", "Role", "Status"]); layout.addWidget(self.recent_table)
        self.tabs.addTab(page, "Overview")

    def _build_directory(self):
        page = QWidget(); layout = QVBoxLayout(page); controls = QHBoxLayout()
        self.search = QLineEdit(); self.search.setPlaceholderText("Search full name or username")
        self.role_filter = QComboBox(); self.role_filter.addItems(["All roles", *ROLE_NAMES])
        self.status_filter = QComboBox(); self.status_filter.addItems(["All statuses", *ACCOUNT_STATUSES])
        self.affiliation_filter = QComboBox(); self.affiliation_filter.addItem("All departments / programmes", "")
        self.reset_button = QPushButton("Reset filters"); self.reset_button.setProperty("variant", "secondary")
        for widget in (self.search, self.role_filter, self.status_filter, self.affiliation_filter, self.reset_button): controls.addWidget(widget)
        layout.addLayout(controls)
        self.directory = self._table(["Account ID", "Full name", "Username", "Email", "Phone", "Role", "Department / programme", "Status", "Created", "Last login"])
        self.directory.setSortingEnabled(True); layout.addWidget(self.directory)
        actions = QHBoxLayout(); self.create_button = QPushButton("Create account"); self.edit_button = QPushButton("Edit selected")
        self.profile_button = QPushButton("View profile"); self.status_button = QPushButton("Change status"); self.activity_button = QPushButton("View account activity")
        for button in (self.create_button, self.edit_button, self.profile_button, self.status_button, self.activity_button): actions.addWidget(button)
        layout.addLayout(actions)
        self.create_button.clicked.connect(self.create_account); self.edit_button.clicked.connect(self.edit_account)
        self.profile_button.clicked.connect(self.show_profile); self.status_button.clicked.connect(self.change_status)
        self.activity_button.clicked.connect(self.show_account_activity); self.reset_button.clicked.connect(self.reset_filters)
        self.search.textChanged.connect(self.refresh_directory)
        for combo in (self.role_filter, self.status_filter, self.affiliation_filter): combo.currentIndexChanged.connect(self.refresh_directory)
        self.directory.cellDoubleClicked.connect(lambda *_: self.show_profile())
        self.tabs.addTab(page, "Account directory")

    def _build_roles(self):
        page = QWidget(); layout = QVBoxLayout(page)
        note = QLabel("Project reference role and permission definitions from the supplied setup. The live API does not return the currently configured role list or grants.")
        note.setWordWrap(True); note.setObjectName("panelDescription"); layout.addWidget(note)
        self.roles_table = self._table(["Role", "Project description"]); layout.addWidget(self.roles_table)
        self.permission_role = QComboBox(); self.permission_role.addItems(ROLE_NAMES); layout.addWidget(self.permission_role)
        self.permission_note = QLabel(); self.permission_note.setWordWrap(True); self.permission_note.setObjectName("panelDescription"); layout.addWidget(self.permission_note)
        self.permissions_table = self._table(["Module / permission", "Description", "Project baseline grant"]); layout.addWidget(self.permissions_table)
        self.permission_role.currentTextChanged.connect(self.refresh_permissions)
        self.tabs.addTab(page, "Roles and permissions")

    def _build_activity(self):
        page = QWidget(); layout = QVBoxLayout(page)
        self.activity_note = QLabel(); self.activity_note.setWordWrap(True); self.activity_note.setObjectName("panelDescription"); layout.addWidget(self.activity_note)
        self.activity_table = self._table(["Date and time", "Responsible account", "Action", "Affected account", "Result"]); layout.addWidget(self.activity_table)
        buttons = QHBoxLayout(); self.activity_refresh = QPushButton("Refresh activity"); self.open_audit = QPushButton("Open persistent audit history")
        buttons.addWidget(self.activity_refresh); buttons.addWidget(self.open_audit); buttons.addStretch(); layout.addLayout(buttons)
        self.activity_refresh.clicked.connect(self.refresh_activity); self.open_audit.clicked.connect(self.open_persistent_audit)
        self.tabs.addTab(page, "Account activity")

    @staticmethod
    def _table(headers):
        table = QTableWidget(0, len(headers)); table.setHorizontalHeaderLabels(headers)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers); table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setAlternatingRowColors(True); table.horizontalHeader().setStretchLastSection(True); table.verticalHeader().hide()
        return table

    def _apply_access(self):
        self.tabs.setTabVisible(0, self.can_manage_accounts or not self.preview and self.is_admin)
        self.tabs.setTabVisible(1, self.can_manage_accounts or not self.preview and self.is_admin)
        self.tabs.setTabVisible(2, self.can_manage_accounts or not self.preview and self.is_admin)
        self.tabs.setTabVisible(3, (self.can_manage_accounts or not self.preview and self.is_admin))
        for button in (self.create_button, self.edit_button, self.status_button): button.setEnabled(self.can_manage_accounts)
        self.activity_button.setEnabled(self.can_manage_accounts)
        self.open_audit.setEnabled(self.is_admin and not self.preview)
        if self.preview:
            self.open_audit.setToolTip("Preview account actions appear in the Account activity tab; this mode has no persistent server history.")
        if self.preview and not self.can_manage_accounts:
            for index in range(self.tabs.count()): self.tabs.setTabVisible(index, False)
        if not self.preview:
            for button in (self.create_button, self.edit_button, self.status_button): button.setEnabled(False)
        if not (self.can_manage_accounts or (not self.preview and self.is_admin)):
            for index in range(self.tabs.count()): self.tabs.setTabVisible(index, False)

    def refresh_all(self):
        self.refresh_dashboard(); self.refresh_directory(); self.refresh_roles(); self.refresh_permissions(); self.refresh_activity()

    def _visible_accounts(self):
        return list(self.store.accounts.values()) if self.store and self.can_manage_accounts else []

    def refresh_dashboard(self):
        if not self.store:
            for value in self.metrics.values(): value.setText("Unavailable")
            self.chart.set_values({}); self._fill(self.recent_table, [], [])
            return
        accounts = self._visible_accounts()
        if not accounts:
            for value in self.metrics.values(): value.setText("No account access")
            self.chart.set_values({}); self._fill(self.recent_table, [], [])
            return
        counts = {role: sum(a["role"] == role for a in accounts) for role in ROLE_NAMES}
        values = {"total": len(accounts), "students": counts["Student"], "lecturers": counts["Lecturer"],
                  "administrators": counts["Administrator"] + counts["Super Administrator"] + counts["Registrar"],
                  "active": sum(a["status"] == "Active" for a in accounts),
                  "inactive": sum(a["status"] == "Inactive" for a in accounts)}
        for key, value in values.items(): self.metrics[key].setText(str(value))
        self.chart.set_values(counts)
        recent = sorted(accounts, key=lambda a: a.get("created_at") or "", reverse=True)[:6]
        self._fill(self.recent_table, [[a.get("created_at") or "Not recorded", a["full_name"], a["username"], a["role"], a["status"]] for a in recent], recent)

    def refresh_directory(self, *_):
        if not self.store:
            self._fill(self.directory, [], []); return
        selected = self._selected_account()
        selected_id = selected.get("id") if selected else None
        query = self.search.text().strip().casefold(); role = self.role_filter.currentText(); status = self.status_filter.currentText()
        affiliation = self.affiliation_filter.currentData() or ""
        rows = [a for a in self._visible_accounts() if (not query or query in a["full_name"].casefold() or query in a["username"].casefold())
                and (role == "All roles" or a["role"] == role) and (status == "All statuses" or a["status"] == status)
                and (not affiliation or a.get("department") == affiliation)]
        affiliations = sorted({a.get("department", "") for a in self._visible_accounts() if a.get("department")})
        chosen = self.affiliation_filter.currentData(); self.affiliation_filter.blockSignals(True); self.affiliation_filter.clear()
        self.affiliation_filter.addItem("All departments / programmes", "")
        for item in affiliations: self.affiliation_filter.addItem(item, item)
        index = self.affiliation_filter.findData(chosen)
        if index >= 0: self.affiliation_filter.setCurrentIndex(index)
        self.affiliation_filter.blockSignals(False)
        rows = [a for a in self._visible_accounts() if (not query or query in a["full_name"].casefold() or query in a["username"].casefold())
                and (role == "All roles" or a["role"] == role) and (status == "All statuses" or a["status"] == status)
                and (not self.affiliation_filter.currentData() or a.get("department") == self.affiliation_filter.currentData())]
        data = [[a["id"], a["full_name"], a["username"], a.get("email") or "Not provided", a.get("phone") or "Not provided",
                 a["role"], a.get("department") or "Not recorded", a["status"], a.get("created_at") or "Not recorded",
                 a.get("last_login") or "Not recorded"] for a in rows]
        self._fill(self.directory, data, rows)
        self.directory.setSortingEnabled(True)
        if selected_id is not None:
            for row in range(self.directory.rowCount()):
                account = self.directory.item(row, 0).data(Qt.ItemDataRole.UserRole)
                if account and account.get("id") == selected_id:
                    self.directory.selectRow(row)
                    break

    def refresh_roles(self):
        self._fill(self.roles_table, [[role, ROLE_DESCRIPTIONS[role]] for role in ROLE_NAMES], list(ROLE_NAMES))

    def refresh_permissions(self, *_):
        role = self.permission_role.currentText()
        if self.preview:
            grants = ROLE_PERMISSION_REFERENCE.get(role, set())
            self.permission_note.setText("PREVIEW ROLE BASELINE · reference from project setup scripts; it does not change permissions in the live database.")
        else:
            grants = set()
            self.permission_note.setText("Current role grants are not exposed by the live API. The list below is a project reference only; grant values are unavailable.")
        rows = []
        for code, description in PERMISSIONS.items():
            status = ("Granted" if code in grants else "Not granted") if self.preview else "Unavailable"
            module = PERMISSION_MODULES.get(code.split(".", 1)[0], "Other")
            rows.append([f"{module} · {code}", description, status])
        # Future modules stay explicit instead of receiving invented permission codes.
        rows.extend([[f"{module} permission catalogue", "No permission code is defined in the current project setup.", "Not defined"]
                     for module in ("Dashboard", "Learning materials", "Assignments", "Grading and feedback",
                                    "Timetable", "Finance", "Reports")])
        self._fill(self.permissions_table, rows, rows)

    def refresh_activity(self):
        if self.preview:
            self.activity_note.setText("Preview activity contains only actions performed during this preview session. No sample history is invented.")
            selected = self._selected_account()
            events = [e for e in self.store.activities if selected is None or e["account_id"] == selected["id"]]
            self._fill(self.activity_table, [[e["time"], e["actor"], e["action"], e["username"], e["result"]] for e in events], events)
        else:
            self.activity_note.setText("Account-specific audit filtering is not exposed. Open the existing persistent audit history and search for an account; only events returned by the backend are shown there.")
            self._fill(self.activity_table, [], [])
        self.open_audit.setEnabled(self.is_admin and not self.preview)

    @staticmethod
    def _fill(table, data, records):
        table.setSortingEnabled(False)
        table.setRowCount(len(data))
        for i, values in enumerate(data):
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value)); item.setData(Qt.ItemDataRole.UserRole, records[i]);
                if column == 7 and value in ACCOUNT_STATUSES:
                    item.setForeground(QColor("#26734D" if value == "Active" else "#925A00"))
                table.setItem(i, column, item)
        table.resizeColumnsToContents()

    def _selected_account(self):
        row = self.directory.currentRow()
        return self.directory.item(row, 0).data(Qt.ItemDataRole.UserRole) if row >= 0 and self.directory.item(row, 0) else None

    def reset_filters(self):
        self.search.clear(); self.role_filter.setCurrentIndex(0); self.status_filter.setCurrentIndex(0); self.affiliation_filter.setCurrentIndex(0)

    def _record_preview_event(self, account, action):
        actor = f"Preview {self.preview_context.currentText()}" if self.preview else (
            self.user.get("name") or self.user.get("username") or "Preview administrator"
        )
        self.store.log(actor, account, action)

    def create_account(self):
        if not self.can_manage_accounts: return
        dialog = UserAccountForm(self, self.store, can_manage_roles=self.can_manage_roles)
        if not dialog.exec(): return
        try: account = self.store.add(dialog.values())
        except ValueError as error: QMessageBox.warning(self, "Account validation", str(error)); return
        self._record_preview_event(account, "Account created")
        self.refresh_all(); QMessageBox.information(self, "Preview account created", "The fictional account exists only in this preview session. No login password was created.")

    def edit_account(self):
        account = self._selected_account()
        if not account or not self.can_manage_accounts: return
        dialog = UserAccountForm(self, self.store, account, self.can_manage_roles)
        if not dialog.exec(): return
        values = dialog.values()
        if values["role"] != account["role"] and not self.can_manage_roles:
            QMessageBox.warning(self, "Role permission required", "This role cannot assign or change account roles."); return
        try: updated = self.store.update(account["id"], values)
        except ValueError as error: QMessageBox.warning(self, "Account validation", str(error)); return
        action = "Role changed" if updated["role"] != account["role"] else "Profile updated"
        self._record_preview_event(updated, action); self.refresh_all()
        QMessageBox.information(self, "Preview account updated", "The change is local to this preview session.")

    def show_profile(self):
        account = self._selected_account()
        if not account: QMessageBox.information(self, "Select an account", "Select an account from the directory first."); return
        values = (("Full name", account["full_name"]), ("Username", account["username"]), ("Account ID", account["id"]),
                  ("Email", account.get("email") or "Not provided"), ("Phone", account.get("phone") or "Not provided"),
                  ("Role", account["role"]), ("Department / programme", account.get("department") or "Not recorded"),
                  ("Linked profile", f"{account.get('linked_type') or 'None'} · {account.get('linked_id') or 'Not linked'}"),
                  ("Status", account["status"]), ("Created", account.get("created_at") or "Not recorded"),
                  ("Last login", account.get("last_login") or "Not recorded"))
        text = "\n".join(f"{label}: {value}" for label, value in values)
        if not self.preview: text += "\n\nLive account details are not available from the current API."
        QMessageBox.information(self, "Account profile", text)

    def change_status(self):
        selected = self._selected_account()
        if not selected or not self.can_manage_accounts: return
        account = self.store.accounts.get(selected["id"])
        if account is None: return
        new_status = "Inactive" if account["status"] == "Active" else "Active"
        prompt = (f"Change account status?\n\nAccount: {account['full_name']} ({account['username']})\n"
                  f"Selected status: {new_status}\n\nThis is a preview-only change.")
        if QMessageBox.question(self, "Confirm account status", prompt) != QMessageBox.StandardButton.Yes: return
        account["status"] = new_status
        self._record_preview_event(account, f"Account {new_status.lower()}")
        self.refresh_all(); QMessageBox.information(self, "Preview status updated", "The account status changed in this preview session only.")

    def show_account_activity(self):
        account = self._selected_account()
        if not account: QMessageBox.information(self, "Select an account", "Select an account first."); return
        if self.preview:
            self.tabs.setCurrentIndex(3); self.refresh_activity()
            return
        self.open_persistent_audit()

    def open_persistent_audit(self):
        if not self.is_admin: return
        dashboard = self.parent()
        if dashboard is not None and hasattr(dashboard, "open_audit_log"):
            dashboard.open_audit_log()
        else:
            QMessageBox.information(self, "Audit history", "Open the portal's persistent Audit log from the dashboard to view backend-recorded account events.")

