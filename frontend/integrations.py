"""Small dialogs for confirmed backend operations outside the core snapshot."""
from PyQt6.QtCore import Qt, QDateTime
from PyQt6.QtWidgets import (
    QComboBox, QDateTimeEdit, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QPushButton, QTabWidget, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from .portal_client import PortalError


def _table(headers, parent=None):
    table = QTableWidget(0, len(headers), parent)
    table.setHorizontalHeaderLabels(headers)
    table.setAlternatingRowColors(True)
    table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    table.verticalHeader().hide()
    table.horizontalHeader().setStretchLastSection(True)
    return table


def _cell(table, row, col, value):
    item = QTableWidgetItem("Not recorded" if value in (None, "") else str(value))
    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
    table.setItem(row, col, item)


class ApiDialog(QDialog):
    def __init__(self, parent, portal, title, size=(760, 520)):
        super().__init__(parent)
        self.portal = portal
        self.setWindowTitle(title)
        self.resize(*size)
        self.layout = QVBoxLayout(self)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.layout.addWidget(self.status)

    def call(self, action, **fields):
        try:
            result = self.portal.request(action, **fields)
            self.status.setText("")
            return result
        except PortalError as error:
            self.status.setText(str(error))
            return None


class AcademicSearchDialog(ApiDialog):
    def __init__(self, parent, portal):
        super().__init__(parent, portal, "Academic record search")
        self.offset, self.limit, self.total = 0, 50, 0
        form = QHBoxLayout()
        self.resource = QComboBox()
        self.resource.addItems(["students", "courses", "enrollments"])
        self.query = QLineEdit()
        self.query.setPlaceholderText("Search permitted academic records")
        self.record_id = QLineEdit()
        self.record_id.setPlaceholderText("Internal ID (optional)")
        self.record_id.setMaximumWidth(150)
        self.search = QPushButton("Search")
        self.search.clicked.connect(self.load)
        form.addWidget(self.resource); form.addWidget(self.query, 1)
        form.addWidget(self.record_id); form.addWidget(self.search)
        self.layout.addLayout(form)
        self.table = _table(["Record details"])
        self.layout.addWidget(self.table, 1)
        nav = QHBoxLayout()
        self.page_label = QLabel("0 results")
        self.previous = QPushButton("Previous")
        self.next = QPushButton("Next")
        self.previous.clicked.connect(lambda: self.change_page(-self.limit))
        self.next.clicked.connect(lambda: self.change_page(self.limit))
        nav.addWidget(self.previous); nav.addWidget(self.page_label); nav.addWidget(self.next)
        self.layout.addLayout(nav)

    def load(self):
        value = self.record_id.text().strip()
        if value and not value.isdigit():
            self.status.setText("Internal ID must be a whole number.")
            return
        args = dict(resource=self.resource.currentText(), query=self.query.text().strip(),
                    limit=self.limit, offset=self.offset)
        if value:
            args["id"] = int(value)
        data = self.call("academic_records", **args)
        if data is None:
            return
        records = data.get("records")
        if not isinstance(records, list) or any(not isinstance(row, dict) for row in records):
            self.status.setText("The server returned an unexpected record response.")
            return
        self.total = data.get("total", len(records))
        self.table.setColumnCount(max(1, len(records[0]) if records else 1))
        keys = list(records[0]) if records else ["No matching records"]
        self.table.setHorizontalHeaderLabels(keys)
        self.table.setRowCount(len(records))
        for ri, record in enumerate(records):
            for ci, key in enumerate(keys):
                _cell(self.table, ri, ci, record.get(key))
        self.page_label.setText(f"{self.offset + 1 if self.total else 0}–{min(self.total, self.offset + len(records))} of {self.total}")
        self.previous.setEnabled(self.offset > 0)
        self.next.setEnabled(self.offset + len(records) < self.total)
        if not records:
            self.status.setText("No permitted records matched this search.")

    def change_page(self, delta):
        self.offset = max(0, self.offset + delta)
        self.load()


class NotificationsDialog(ApiDialog):
    def __init__(self, parent, portal):
        super().__init__(parent, portal, "Notifications")
        self.table = _table(["ID", "Title", "Message", "Created", "Status"])
        self.layout.addWidget(self.table, 1)
        controls = QHBoxLayout()
        self.unread = QLabel("Unread: —")
        one = QPushButton("Mark selected read")
        all_button = QPushButton("Mark all read")
        reload_button = QPushButton("Refresh")
        one.clicked.connect(self.mark_one)
        all_button.clicked.connect(self.mark_all)
        reload_button.clicked.connect(lambda: self.load())
        controls.addWidget(self.unread); controls.addStretch()
        self.offset = 0
        self.newer = QPushButton("Newer")
        self.older = QPushButton("Older")
        self.newer.setEnabled(False)
        self.older.setEnabled(False)
        self.newer.clicked.connect(lambda: self.load(max(0, self.offset - 100)))
        self.older.clicked.connect(lambda: self.load(self.offset + 100))
        controls.addWidget(self.newer)
        controls.addWidget(self.older)
        controls.addWidget(one); controls.addWidget(all_button); controls.addWidget(reload_button)
        self.layout.addLayout(controls)
        self.unread_count = None
        if portal.preview:
            self.status.setText("Preview mode · this inbox is not connected to the live service.")
            for button in (one, all_button): button.setEnabled(False)
            self.table.setRowCount(1)
            self.table.setColumnCount(1)
            self.table.setHorizontalHeaderLabels(["Preview status"])
            _cell(self.table, 0, 0, "Notifications are not simulated in preview mode.")
        else:
            self.load()

    def load(self, offset=None):
        offset = self.offset if offset is None else offset
        data = self.call("notifications", limit=100, offset=offset)
        if data is None:
            return
        items = data.get("items")
        if (not isinstance(items, list) or any(not isinstance(row, dict) for row in items)
                or type(data.get("unread")) is not int or data["unread"] < 0):
            self.status.setText("The server returned an unexpected notification response.")
            return
        if not items and offset > self.offset:
            self.older.setEnabled(False)
            self.status.setText("You have reached the oldest notification.")
            return
        self.offset = offset
        self.newer.setEnabled(offset > 0)
        self.older.setEnabled(len(items) == 100)
        self.items = {row.get("id"): row for row in items}
        self.table.setRowCount(len(items))
        for r, item in enumerate(items):
            values = [item.get("id"), item.get("title"), item.get("message"),
                      item.get("created_at"), "Read" if item.get("read_at") else "Unread"]
            for c, value in enumerate(values):
                _cell(self.table, r, c, value)
        self.unread.setText(f"Unread: {data['unread']}")
        self.unread_count = data["unread"]
        if not items:
            self.status.setText("You have no notifications.")

    def mark_one(self):
        row = self.table.currentRow()
        if row < 0:
            self.status.setText("Select a notification first.")
            return
        notification_id = self.table.item(row, 0).text()
        if self.call("mark_notifications_read", id=int(notification_id)) is not None:
            self.load()

    def mark_all(self):
        if self.call("mark_notifications_read", all=True) is not None:
            self.load()


class LecturerManagerDialog(ApiDialog):
    def __init__(self, parent, portal):
        super().__init__(parent, portal, "Lecturer directory", (920, 580))
        self.table = _table(["ID", "Staff number", "Name", "Department", "Email", "Phone", "Gender", "Status", "Courses", "Offerings"])
        self.layout.addWidget(self.table, 1)
        controls = QHBoxLayout()
        buttons = [("View profile", self.profile)]
        if "add_lecturer" in portal.actions: buttons.append(("Add lecturer", self.add))
        if "edit_lecturer" in portal.actions: buttons.append(("Edit lecturer", self.edit))
        buttons.append(("Refresh", self.load))
        for text, callback in buttons:
            button = QPushButton(text); button.clicked.connect(callback); controls.addWidget(button)
        self.layout.addLayout(controls)
        self.load()

    def load(self):
        data = self.call("list_lecturers")
        if data is None: return
        if (not isinstance(data.get("lecturers"), list)
                or any(not isinstance(row, dict) for row in data["lecturers"])
                or not isinstance(data.get("totals"), dict)):
            self.status.setText("The server returned an unexpected lecturer response."); return
        self.entries = {x["id"]: x for x in data["lecturers"]}
        self.table.setRowCount(len(self.entries))
        for r, lecturer in enumerate(self.entries.values()):
            vals = [lecturer.get("id"), lecturer.get("staff_number"), lecturer.get("full_name"),
                    lecturer.get("department"), lecturer.get("email"), lecturer.get("phone_number"),
                    lecturer.get("gender"), "Active" if lecturer.get("is_active") else "Inactive",
                    lecturer.get("assigned_courses"), lecturer.get("assigned_offerings")]
            for c, val in enumerate(vals): _cell(self.table, r, c, val)
        totals = data["totals"]
        self.status.setText(f"Active lecturers: {totals.get('active', '—')} · Inactive lecturers: {totals.get('inactive', '—')} · Distinct assigned courses: {totals.get('assigned_courses', '—')}")

    def selected(self):
        row = self.table.currentRow()
        if row < 0: return None
        try: return self.entries[int(self.table.item(row, 0).text())]
        except (KeyError, ValueError): return None

    def profile(self):
        lecturer = self.selected()
        if lecturer is None:
            self.status.setText("Select a lecturer first."); return
        data = self.call("get_lecturer", id=lecturer["id"])
        if data is None: return
        details = data.get("lecturer", {})
        offerings = data.get("offerings", [])
        course_ids = {row.get("course_id") for row in offerings}
        offer_lines = [f"{row.get('course_code')} · {row.get('course_title')} · {row.get('semester_name')}"
                       for row in offerings]
        message = "\n".join(
            f"{key.replace('_', ' ').title()}: {value if value not in (None, '') else 'Not recorded'}"
            for key, value in details.items())
        message += f"\n\nAssigned courses: {len(course_ids)} · Assigned offerings: {len(offerings)}"
        if offer_lines: message += "\n" + "\n".join(offer_lines)
        QMessageBox.information(self, "Lecturer profile", message)

    def edit(self):
        lecturer = self.selected()
        if lecturer is None:
            self.status.setText("Select a lecturer to edit.")
            return
        self.form(lecturer)
    def add(self): self.form(None)

    def form(self, current):
        departments = self.portal.lookups.get("departments", [])
        if not departments:
            self.status.setText("Department choices are not available to this account."); return
        dlg = QDialog(self); dlg.setWindowTitle("Edit lecturer" if current else "Add lecturer")
        form = QFormLayout(dlg); widgets = {}
        for key, title in (("staff_number", "Staff number"), ("first_name", "First name"),
                           ("last_name", "Last name"), ("email", "Email"),
                           ("phone_number", "Phone"), ("gender", "Gender")):
            edit = QLineEdit(str((current or {}).get(key) or "")); widgets[key] = edit; form.addRow(title, edit)
        dep = QComboBox(); widgets["department_id"] = dep
        for item in departments: dep.addItem(item["name"], item["id"])
        if current: dep.setCurrentIndex(max(0, dep.findData(current.get("department_id"))))
        form.addRow("Department", dep)
        active = QComboBox(); active.addItem("Active", True); active.addItem("Inactive", False)
        if current: active.setCurrentIndex(0 if current.get("is_active") else 1)
        if current: form.addRow("Status", active)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dlg.accept); buttons.rejected.connect(dlg.reject); form.addRow(buttons)
        if not dlg.exec(): return
        values = {key: edit.text().strip() for key, edit in widgets.items() if key != "department_id"}
        values["department_id"] = dep.currentData()
        if any(not values[k] for k in ("staff_number", "first_name", "last_name", "email", "phone_number", "gender")):
            self.status.setText("Complete all required lecturer fields."); return
        if current:
            values.update(id=current["id"], version=current["version"], is_active=active.currentData())
            action = "edit_lecturer"
        else: action = "add_lecturer"
        if self.call(action, **values) is not None: self.load()


class AttendanceDialog(ApiDialog):
    STATUSES = ("present", "absent", "late", "excused")

    def __init__(self, parent, portal):
        super().__init__(parent, portal, "Attendance", (960, 650))
        self.tabs = QTabWidget(); self.layout.addWidget(self.tabs, 1)
        self.build_take(); self.build_register(); self.build_reports()
        self.load_dashboard()

    def build_take(self):
        page = QWidget(); lay = QVBoxLayout(page); row = QHBoxLayout()
        self.offering = QComboBox(); self.session = QComboBox()
        for combo in (self.offering, self.session):
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(12)
            combo.currentTextChanged.connect(combo.setToolTip)
        self.offering.currentIndexChanged.connect(self.load_sessions)
        self.session.currentIndexChanged.connect(self.load_eligible)
        row.addWidget(QLabel("Offering")); row.addWidget(self.offering, 2)
        row.addWidget(QLabel("Session")); row.addWidget(self.session, 2)
        lay.addLayout(row)
        controls = QHBoxLayout(); self.topic = QLineEdit(); self.topic.setPlaceholderText("Session topic")
        self.start = QDateTimeEdit(QDateTime.currentDateTime()); self.start.setCalendarPopup(True); self.start.setDisplayFormat("yyyy-MM-dd HH:mm")
        self.end = QDateTimeEdit(QDateTime.currentDateTime().addSecs(3600)); self.end.setCalendarPopup(True); self.end.setDisplayFormat("yyyy-MM-dd HH:mm")
        create = QPushButton("Create session"); create.clicked.connect(self.create_session)
        create.setEnabled("create_class_session" in self.portal.actions)
        controls.addWidget(self.topic, 2); controls.addWidget(self.start); controls.addWidget(self.end); controls.addWidget(create)
        lay.addLayout(controls)
        self.roster = QTableWidget(0, 3); self.roster.setHorizontalHeaderLabels(["Student ID", "Student name", "Attendance status"])
        self.roster.setAlternatingRowColors(True); self.roster.horizontalHeader().setStretchLastSection(True); self.roster.verticalHeader().hide()
        self.roster.setColumnWidth(0, 160)
        self.roster.setColumnWidth(1, 260)
        self.roster.horizontalHeader().setMinimumSectionSize(135)
        self.roster.verticalHeader().setDefaultSectionSize(max(44, self.fontMetrics().height() + 24))
        lay.addWidget(self.roster, 1)
        footer = QHBoxLayout(); mark_all = QPushButton("Mark all present"); save = QPushButton("Save attendance")
        mark_all.setEnabled("record_attendance" in self.portal.actions)
        save.setEnabled("record_attendance" in self.portal.actions)
        mark_all.clicked.connect(self.mark_all_present); save.clicked.connect(self.save_attendance)
        refresh = QPushButton("Refresh marks")
        refresh.clicked.connect(self.refresh_marks)
        footer.addWidget(refresh)
        footer.addStretch(); footer.addWidget(mark_all); footer.addWidget(save); lay.addLayout(footer)
        self.tabs.addTab(page, "Take attendance")

    def build_register(self):
        page = QWidget(); lay = QVBoxLayout(page); controls = QHBoxLayout()
        self.filter_session = QLineEdit(); self.filter_session.setPlaceholderText("Session ID (optional)")
        load = QPushButton("Load register"); load.clicked.connect(self.load_register)
        controls.addWidget(self.filter_session); controls.addWidget(load); lay.addLayout(controls)
        self.register = _table(["Student ID", "Student", "Course", "Date", "Status", "Session", "Attendance ID"])
        lay.addWidget(self.register, 1)
        actions = QHBoxLayout()
        history = QPushButton("View student history")
        history.clicked.connect(self.view_history)
        correction = QPushButton("Correct selected mark")
        correction.setEnabled("correct_attendance" in self.portal.actions)
        correction.clicked.connect(self.correct_mark)
        actions.addWidget(history)
        if "attendance_changes" in self.portal.actions and not self.portal.preview:
            changes = QPushButton("Mark change history")
            changes.clicked.connect(self.mark_changes)
            actions.addWidget(changes)
        actions.addStretch(); actions.addWidget(correction); lay.addLayout(actions)
        self.tabs.addTab(page, "Register")

    def build_reports(self):
        page = QWidget(); lay = QVBoxLayout(page); controls = QHBoxLayout()
        self.group = QComboBox(); self.group.addItems(["offering", "course", "student", "semester", "academic_year"])
        load = QPushButton("Load report"); load.clicked.connect(self.load_report)
        controls.addWidget(self.group); controls.addWidget(load); lay.addLayout(controls)
        self.report_summary = QLabel("Reports use records visible to this account."); lay.addWidget(self.report_summary)
        self.report = _table(["Group", "Sessions", "Marked", "Present", "Absent", "Late", "Excused", "Attendance %"])
        lay.addWidget(self.report, 1); self.tabs.addTab(page, "Reports")

    def load_dashboard(self):
        data = self.call("attendance_snapshot", limit=100)
        if data is None: return
        offers = data.get("offerings")
        sessions = data.get("sessions")
        if not isinstance(offers, dict) or not isinstance(sessions, dict):
            self.status.setText("The server returned an unexpected attendance response."); return
        self.offerings = offers.get("items", []); self.offer_map = {x["offering_id"]: x for x in self.offerings}
        self.offering.blockSignals(True)
        self.offering.clear()
        for item in self.offerings:
            self.offering.addItem(f"{item.get('course_code')} · {item.get('course_title')} · {item.get('semester_name')}", item.get("offering_id"))
        self.offering.blockSignals(False)
        self.load_sessions()

    def load_sessions(self, *_):
        oid = self.offering.currentData()
        self.session.clear(); self.eligible = []
        if oid is None: return
        data = self.call("attendance_sessions", filters={"offering_id": oid}, limit=100, offset=0)
        if data is None: return
        self.sessions = data.get("items", [])
        self.session.blockSignals(True)
        for item in self.sessions:
            start = str(item.get("starts_at") or "").replace("T", " ")[:16]
            label = f"#{item.get('class_session_id')} · {item.get('topic') or 'Class session'} · {start}"
            self.session.addItem(label, item.get("class_session_id"))
        self.session.blockSignals(False)
        self.load_eligible()

    def load_eligible(self, *_, keep_current=False):
        sid = self.session.currentData()
        if not keep_current or sid is None:
            self.roster.setRowCount(0)
            self.eligible = []
        if sid is None:
            return
        data = self.call("attendance_eligible", class_session_id=sid, limit=200, offset=0)
        if data is None: return
        self.roster.setRowCount(0)
        self.eligible = data.get("items", []); self.roster.setRowCount(len(self.eligible))
        for r, student in enumerate(self.eligible):
            _cell(self.roster, r, 0, student.get("student_number")); _cell(self.roster, r, 1, student.get("student_name"))
            combo = QComboBox(); combo.addItems(self.STATUSES)
            combo.setPlaceholderText("Unmarked")
            combo.setCurrentIndex(-1)
            if student.get("status") in self.STATUSES:
                combo.setCurrentText(student["status"])
            combo.setEnabled(student.get("attendance_id") is None and "record_attendance" in self.portal.actions)
            self.roster.setCellWidget(r, 2, combo)

    def refresh_marks(self):
        if self.session.currentData() is None:
            self.status.setText("Select a session first.")
            return
        pending = {s["enrollment_id"]: self.roster.cellWidget(i, 2).currentText()
                   for i, s in enumerate(self.eligible) if s.get("attendance_id") is None}
        self.load_eligible(keep_current=True)
        for i, student in enumerate(self.eligible):
            value = pending.get(student["enrollment_id"])
            if value in self.STATUSES and student.get("attendance_id") is None:
                self.roster.cellWidget(i, 2).setCurrentText(value)

    def mark_all_present(self):
        for r in range(self.roster.rowCount()):
            combo = self.roster.cellWidget(r, 2)
            if combo.isEnabled():
                combo.setCurrentText("present")

    def create_session(self):
        oid = self.offering.currentData()
        if oid is None or not self.topic.text().strip():
            self.status.setText("Select an offering and enter a session topic."); return
        fields = dict(offering_id=oid,
                      starts_at=self.start.dateTime().toPyDateTime().astimezone().isoformat(),
                      ends_at=self.end.dateTime().toPyDateTime().astimezone().isoformat(), topic=self.topic.text().strip())
        if self.call("create_class_session", **fields) is not None:
            self.topic.clear(); self.load_sessions()

    def save_attendance(self):
        sid = self.session.currentData()
        if sid is None or not self.eligible:
            self.status.setText("Select a session with eligible students."); return
        marks = [{"enrollment_id": s["enrollment_id"], "status": self.roster.cellWidget(r, 2).currentText()}
                 for r, s in enumerate(self.eligible) if s.get("attendance_id") is None
                 and self.roster.cellWidget(r, 2).currentText() in self.STATUSES]
        if not marks:
            self.status.setText("No new marks selected. Choose a status or use Mark all present."); return
        if self.call("record_attendance", class_session_id=sid, marks=marks) is not None:
            self.status.setText("Attendance recorded successfully."); self.load_eligible()

    def load_register(self):
        value = self.filter_session.text().strip(); filters = {}
        if value:
            if not value.isdigit(): self.status.setText("Session ID must be a whole number."); return
            filters["class_session_id"] = int(value)
        data = self.call("attendance_register", filters=filters, limit=100, offset=0)
        if data is None: return
        self.register_rows = data.get("items", []); self.register.setRowCount(len(self.register_rows))
        keys = ("student_number", "student_name", "course_code", "starts_at", "status", "class_session_id", "attendance_id")
        for r, item in enumerate(self.register_rows):
            for c, key in enumerate(keys): _cell(self.register, r, c, item.get(key))
        if not self.register_rows: self.status.setText("No attendance marks match these filters.")

    def mark_changes(self):
        from .academic_services import launch
        row = self.register.currentRow()
        if row < 0 or row >= len(self.register_rows):
            self.status.setText("Choose an attendance record first.")
            return
        launch(self, "attendance_changes", self.register_rows[row])

    def correct_mark(self):
        row = self.register.currentRow()
        if row < 0: self.status.setText("Select an attendance mark first."); return
        record = self.register_rows[row]
        dialog = QDialog(self); dialog.setWindowTitle("Correct attendance"); form = QFormLayout(dialog)
        status = QComboBox(); status.addItems(self.STATUSES); status.setCurrentText(record["status"])
        reason = QLineEdit(); reason.setMaxLength(2000); reason.setPlaceholderText("Required correction reason")
        form.addRow("New status", status); form.addRow("Reason", reason)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept); buttons.rejected.connect(dialog.reject); form.addRow(buttons)
        if not dialog.exec(): return
        if not reason.text().strip(): self.status.setText("Enter a reason for the correction."); return
        fields = dict(attendance_id=record["attendance_id"], status=status.currentText(),
                      reason=reason.text().strip(), version=record["version"])
        if self.call("correct_attendance", **fields) is not None: self.load_register()

    def view_history(self):
        row = self.register.currentRow()
        if row < 0:
            self.status.setText("Select a student attendance row first."); return
        record = self.register_rows[row]
        data = self.call("student_attendance_history", student_id=record["student_id"],
                         filters={}, limit=100, offset=0)
        if data is None: return
        summary = data.get("summary", {})
        records = data.get("records", {}).get("items", [])
        QMessageBox.information(self, "Student attendance history",
            f"{record.get('student_name')} · {record.get('student_number')}\n"
            f"Sessions: {summary.get('total_sessions', '—')} · Present: {summary.get('present', '—')} · "
            f"Absent: {summary.get('absent', '—')} · Late: {summary.get('late', '—')} · "
            f"Attendance: {summary.get('percentage', '—')}%\n\n"
            f"History rows returned: {len(records)}")

    def load_report(self):
        data = self.call("attendance_reports", group_by=self.group.currentText(), filters={}, limit=100, offset=0)
        if data is None: return
        summary = data.get("overall", {})
        self.report_summary.setText("Overall: " + " · ".join(f"{k.replace('_',' ').title()}: {v}" for k, v in summary.items()))
        groups = data.get("groups", {}).get("items", [])
        self.report.setRowCount(len(groups))
        for r, group in enumerate(groups):
            label = " · ".join(str(group.get(k)) for k in ("course_code", "course_title", "student_number", "student_name", "semester_name", "academic_year") if group.get(k) is not None)
            vals = [label, group.get("total_sessions"), group.get("marked"), group.get("present"), group.get("absent"), group.get("late"), group.get("excused"), group.get("percentage")]
            for c, v in enumerate(vals): _cell(self.report, r, c, v)


class IntegrationHub(QDialog):
    def __init__(self, parent, portal, section="academic"):
        super().__init__(parent)
        self.setWindowTitle("Portal services")
        root = QVBoxLayout(self)
        factories = {
            "academic": ("Academic record search", AcademicSearchDialog),
            "attendance": ("Attendance", AttendanceDialog),
            "notifications": ("Notifications", NotificationsDialog),
            "lecturers": ("Lecturer directory", LecturerManagerDialog),
        }
        title, factory = factories.get(section, factories["academic"])
        self.setWindowTitle(title)
        child = factory(self, portal)
        child.setWindowFlags(Qt.WindowType.Widget)
        child.setSizeGripEnabled(False)
        self.resize(child.sizeHint().expandedTo(child.minimumSizeHint()))
        if section == "attendance":
            from .attendance_windows import frame
            self.attendance_dialog = child
            frame(self, root, child, 1080, 680)
        else:
            root.addWidget(child, 1)
        if section == "notifications":
            self.notification_dialog = child
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        root.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)

    @property
    def unread_count(self):
        return getattr(getattr(self, "notification_dialog", None), "unread_count", None)
