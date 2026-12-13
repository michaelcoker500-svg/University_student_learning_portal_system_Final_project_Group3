"""Live academic tools. The service owns authorization and all record changes."""

import base64
from datetime import datetime, timedelta, timezone
from pathlib import Path
from PyQt6.QtCore import Qt, QTimer, QThreadPool
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)
from .portal_client import PortalError

# Visible columns are explicit even when there are no records.
PAGES = {
    "material": (
        "Learning materials",
        "list_resources",
        "id course_code title instructions published filename",
    ),
    "assignment": (
        "Assignments",
        "list_resources",
        "id course_code title instructions due_at published filename",
    ),
    "submission": (
        "Student submissions",
        "list_submissions",
        "id course_code title student_number full_name answer feedback submitted_at filename",
    ),
    "timetable": (
        "Class timetable",
        "list_timetable",
        "id course_code course_title semester_name topic room starts_at ends_at cancelled",
    ),
    "finance": (
        "Student fee ledger",
        "list_fees",
        "id student_number full_name semester_name kind amount currency reference description reverses_id recorded_at",
    ),
    "accounts": (
        "User accounts",
        "list_accounts",
        "id username display_name roles profile_id email affiliation is_active created_at last_login_at",
    ),
    "balances": (
        "Fee statements",
        "fee_balances",
        "student_number full_name session_name semester_name currency charged paid balance",
    ),
    "structures": (
        "Fee structures",
        "list_fee_structures",
        "id programme_name session_name semester_name category amount currency version",
    ),
    "permissions": (
        "Role permissions",
        "list_role_permissions",
        "role_name permission_code description",
    ),
}


class Form(QDialog):
    def __init__(self, parent, title):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.layout = QFormLayout(self)
        self.fields = {}
        self.file_path = None

    def line(self, key, label, value=""):
        field = QLineEdit(str(value or ""))
        self.fields[key] = field.text
        self.layout.addRow(label, field)

    def paragraph(self, key, label, value=""):
        field = QPlainTextEdit(str(value or ""))
        self.fields[key] = field.toPlainText
        self.layout.addRow(label, field)

    def pick(self, key, label, choices):
        field = QComboBox()
        for ident, title in choices:
            field.addItem(str(title), ident)
        self.fields[key] = field.currentData
        self.layout.addRow(label, field)

    def flag(self, key, label, value=False):
        field = QCheckBox(label)
        field.setChecked(value)
        self.fields[key] = field.isChecked
        self.layout.addRow(field)

    def file(self, submission=False):
        self.submission_file = submission
        field = QPushButton(
            "Choose PDF or DOCX (up to 5 MiB)" if submission else "Choose PDF (up to 5 MiB)"
        )

        def choose():
            name, _ = QFileDialog.getOpenFileName(
                self,
                "Choose attachment",
                "",
                "Documents (*.pdf *.docx)" if submission else "PDF (*.pdf)",
            )
            if name:
                self.file_path = Path(name)
                field.setText(self.file_path.name)

        field.clicked.connect(choose)
        self.layout.addRow(field)

    def values(self):
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        def submit():
            try:
                self.saved_fields = self.collect_fields()
            except (OSError, ValueError) as error:
                QMessageBox.warning(self, "Attachment", str(error) if isinstance(error, ValueError)
                                    else "The selected file could not be read. Choose it again.")
                return
            self.accept()

        buttons.accepted.connect(submit)
        buttons.rejected.connect(self.reject)
        self.layout.addRow(buttons)
        if not self.exec():
            return None
        return self.saved_fields if hasattr(self, "saved_fields") else self.collect_fields()

    def collect_fields(self):
        result = {k: get() for k, get in self.fields.items()}
        if self.file_path:
            allowed = {".pdf",".docx"} if getattr(self, "submission_file",False) else {".pdf"}
            if self.file_path.suffix.lower() not in allowed:
                raise ValueError("Choose " + " or ".join(sorted(allowed)))
            limit = 5 * 1024 * 1024
            with self.file_path.open("rb") as attachment:
                contents = attachment.read(limit + 1)
            if not 0 < len(contents) <= limit:
                raise ValueError("Select a file between 1 byte and 5 MiB.")
            result["file"] = {
                "filename": self.file_path.name,
                "base64": base64.b64encode(contents).decode("ascii"),
            }
        return result


class LiveWindow(QDialog):
    def __init__(self, parent, portal, kind):
        super().__init__(parent)
        self.portal, self.kind, self.offset = portal, kind, 0
        title, self.action, columns = PAGES[kind]
        self.columns = columns.split()
        self.setWindowTitle(title)
        self.resize(980, 540)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(title))
        self.table = QTableWidget(0, len(self.columns))
        self.table.setHorizontalHeaderLabels([c.replace("_", " ").title() for c in self.columns])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        self.buttons = QHBoxLayout()
        layout.addLayout(self.buttons)
        self.previous = self.button("Previous", lambda: self.move(-100))
        self.next = self.button("Next", lambda: self.move(100))
        self.button("Refresh", self.load)
        if kind in ("assignment", "material"):
            self.button("Create", lambda: self.resource(False), "create_resource")
            self.button("Edit", lambda: self.resource(True), "update_resource")
        if kind == "assignment":
            self.button("Submit work", self.submit, "submit_work")
        if kind == "submission":
            self.button("Review / feedback", self.review, "review_work")
        if kind in ("assignment", "material", "submission"):
            self.button("Download file", self.download, "download_coursework")
        if kind == "structures":
            self.button("Create fee structure", lambda: self.structure(False), "save_fee_structure")
            self.button("Edit fee structure", lambda: self.structure(True), "save_fee_structure")
        if kind == "finance":
            self.button(
                "Statements", lambda: LiveWindow(self, portal, "balances").exec(), "fee_balances"
            )
            self.button(
                "Fee structures",
                lambda: LiveWindow(self, portal, "structures").exec(),
                "list_fee_structures",
            )
            self.button("Record entry", self.fee, "record_fee")
            self.button("Reverse entry", self.reverse, "reverse_fee")
        if kind == "accounts":
            self.button("Invite account", self.invite, "invite_account")
            self.button("Change active status", self.account, "set_account_active")
            self.button(
                "Role permissions",
                lambda: LiveWindow(self, portal, "permissions").exec(),
                "list_role_permissions",
            )
        if kind == "timetable":
            self.button("Schedule class", lambda: self.schedule(False), "schedule_class")
            self.button("Change room", self.change_room, "change_schedule")
            self.button("Edit / cancel class", lambda: self.schedule(True), "change_schedule")
        from .academic_services import contextual
        contextual(self)
        self._generation = 0
        self._pending = None
        self.run(self.load)
        if kind == "submission":
            self.timer = QTimer(self)
            self.timer.timeout.connect(self.poll_submissions)
            self.timer.start(5000)
            self.finished.connect(self.timer.stop)

    def poll_submissions(self):
        if (
            self._pending is not None
            or not self.isActiveWindow()
            or self.offset
            or self.action not in self.portal.actions
        ):
            return
        from .academic_progress import AuthorizedReadTask

        task = AuthorizedReadTask(self.portal, self.action, {"limit": 100, "offset": 0})
        self._pending = task
        self._read_generation = self._generation
        task.signals.finished.connect(self.receive_submissions)
        QThreadPool.globalInstance().start(task)

    def receive_submissions(self, result):
        self._pending = None
        if self._read_generation != self._generation or not self.isVisible():
            return
        if isinstance(result, Exception):
            self.status.setText("Refresh failed. Showing the last loaded list. " + str(result))
            return
        if result["items"] != self.records:
            index = self.table.currentRow()
            selected_id = self.records[index]["id"] if index >= 0 else None
            self.render_page(result)
            for pos, record in enumerate(self.records):
                if record["id"] == selected_id:
                    self.table.selectRow(pos)
                    break
            self.status.setText("Submissions updated. Most recent first.")
        elif self.status.text().startswith("Refresh failed"):
            self.status.setText("Submissions up to date.")

    def run(self, fn):
        try:
            fn()
        except (PortalError, OSError, ValueError) as exc:
            self.status.setText(str(exc))

    def button(self, label, fn, permission=None):
        b = QPushButton(label)
        self.buttons.addWidget(b)
        b.setAutoDefault(False)
        b.setVisible(permission is None or permission in self.portal.actions)
        b.clicked.connect(lambda: self.run(fn))
        return b

    def move(self, delta):
        self.offset = max(0, self.offset + delta)
        self.load()

    def load(self):
        self._generation += 1
        fields = dict(kind=self.kind) if self.action == "list_resources" else {}
        # Retain visible data on failure, but invalidate stale selections.
        self.table.clearSelection()
        self.table.setCurrentCell(-1,-1)
        self.records = getattr(self, "records", [])
        self.stale = True
        self.previous.setEnabled(self.offset > 0)
        self.next.setEnabled(False)
        if self.action not in self.portal.actions:
            self.status.setText(
                "This account has no access to this module, or the host still needs the module update."
            )
            return
        page = self.portal.request(self.action, offset=self.offset, limit=100, **fields)
        if not isinstance(page.get("items"),list) or not all(isinstance(r,dict) for r in page["items"]):
            raise ValueError("Incomplete response. Refresh before continuing.")
        self.render_page(page)

    def render_page(self, page):
        self.stale=False
        self.table.clearSelection()
        self.table.setCurrentCell(-1, -1)
        self.records = page["items"]
        self.table.setRowCount(len(self.records))
        for i, record in enumerate(self.records):
            for j, key in enumerate(self.columns):
                value = record.get(key)
                self.table.setItem(i, j, QTableWidgetItem("—" if value is None else str(value)))
        self.table.resizeColumnsToContents()
        self.next.setEnabled(len(self.records) == 100)
        self.status.setText(
            f"Showing {self.offset + 1}–{self.offset + len(self.records)}"
            if self.records
            else "No records on this page."
        )

    def selected(self):
        if getattr(self,"stale",False):raise ValueError("Refresh before selecting records.")
        i = self.table.currentRow()
        if i < 0 or i >= len(self.records):
            raise ValueError("Select a row first.")
        return self.records[i]

    def save(self, form, action, **fixed):
        values = form.values()
        if values is not None:
            result = self.portal.request(action, **fixed, **values)
            message = "Saved to the portal database."
            if action in ("create_resource", "update_resource"):
                message = {
                    "published": "Published. Notifications sent to active accounts.",
                    "draft": "Draft saved. Only you received a notice. Edit and publish to notify students.",
                    "unpublished": "Saved as unpublished. No student notification sent.",
                }.get(
                    result.get("notice"), "Saved. Notification unconfirmed. Check the host API version."
                )
                refresh = getattr(self.parent(), "load_inbox_count", None)
                if refresh:
                    refresh()
            self.load()
            self.status.setText(message)

    def offerings(self):
        options = self.portal.request("teaching_offerings")["items"]
        return [(o["id"], o["label"]) for o in options]

    def resource(self, editing):
        row = self.selected() if editing else {}
        f = Form(self, "Edit resource" if editing else "Create resource")
        fixed = {"kind": self.kind}
        if editing:
            fixed.update(id=row["id"], version=row["version"])
        else:
            f.pick("offering_id", "Course offering", self.offerings())
        f.line("title", "Title", row.get("title"))
        f.paragraph("instructions", "Instructions or description", row.get("instructions"))
        if self.kind == "assignment":
            due = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(timespec="minutes")
            f.line(
                "due_at",
                "Deadline (ISO date and time with offset)",
                str(row.get("due_at") or due).replace(" ", "T"),
            )
        f.flag(
            "published",
            "Publish to enrolled students and send notifications",
            row.get("published", False),
        )
        f.file()
        self.save(f, "update_resource" if editing else "create_resource", **fixed)

    def submit(self):
        row = self.selected()
        f = Form(self, "Submit " + row["title"])
        f.paragraph("answer", "Answer (optional with a file)")
        f.file(True)
        values = f.values()
        if values is None:
            return
        if not values["answer"].strip():
            if "file" not in values:
                raise ValueError("Enter an answer or attach your work before submitting.")
            values["answer"] = "Attached file: " + values["file"]["filename"]
        receipt = self.portal.request("submit_work", assignment_id=row["id"], **values)
        self.status.setText(
            f"Submission #{receipt['id']} saved for {row['title']}. Check Academic tools → Submissions."
        )

    def review(self):
        row = self.selected()
        f = Form(self, "Feedback on " + row["title"])
        f.paragraph("feedback", "Feedback visible to this student", row.get("feedback"))
        self.save(f, "review_work", id=row["id"], version=row["version"])

    def download(self):
        row = self.selected()
        if not row.get("filename"):
            raise ValueError("This record has no attachment.")
        dest, _ = QFileDialog.getSaveFileName(self, "Save attachment", Path(row["filename"]).name)
        if dest:
            file = self.portal.request("download_coursework", kind=self.kind, id=row["id"])
            from .academic_services import save_bytes
            if not isinstance(file.get("base64"),str) or file.get("filename")!=row["filename"]:
                raise ValueError("File changed or unavailable. Refresh the list.")
            payload = base64.b64decode(file["base64"], validate=True)
            if not 0 < len(payload) <= 5*1024*1024:
                raise ValueError("Invalid file size.")
            save_bytes(dest,payload)
            self.status.setText("File saved.")

    def fee(self):
        options = self.portal.request("fee_options")
        f = Form(self, "Record fee entry")
        for key, title in (("student_id", "Student"), ("semester_id", "Semester")):
            f.pick(key, title, [(r["id"], r["label"]) for r in options[key]])
        f.pick("kind", "Entry type", [("charge", "Charge"), ("payment", "Payment received")])
        f.line("amount", "Amount")
        f.line("currency", "Currency", "SLE")
        f.line("reference", "Unique reference")
        f.line("description", "Description / payment method")
        self.save(f, "record_fee")

    def reverse(self):
        row = self.selected()
        f = Form(self, "Reverse entry " + str(row["id"]))
        f.line("reference", "New reversal reference")
        f.line("reason", "Correction reason")
        self.save(f, "reverse_fee", id=row["id"])

    def account(self):
        r = self.selected()
        active = not r["is_active"]
        verb = "Activate" if active else "Deactivate"
        if (
            QMessageBox.question(self, verb + " account", f"{verb} {r['username']}?")
            == QMessageBox.StandardButton.Yes
        ):
            self.portal.request("set_account_active", id=r["id"], version=r["version"], active=active)
            self.load()

    def structure(self, editing):
        row = self.selected() if editing else {}
        f = Form(self, "Fee structure")
        if not editing:
            options = self.portal.request("fee_options")
            for key, title in (("programme_id", "Programme"), ("semester_id", "Semester")):
                f.pick(key, title, [(r["id"], r["label"]) for r in options[key]])
        f.line("category", "Category", row.get("category"))
        f.line("currency", "Currency", row.get("currency", "SLE"))
        f.line("amount", "Amount", row.get("amount"))
        self.save(
            f, "save_fee_structure", **({"id": row["id"], "version": row["version"]} if editing else {})
        )

    def invite(self):
        f = Form(self, "Invite a student or lecturer")
        f.pick("role", "Profile type", [("Student", "Student"), ("Lecturer", "Lecturer")])
        f.line("profile_id", "Official student ID or lecturer staff number")
        f.line("username", "Portal username")
        values = f.values()
        if values is not None:
            data = self.portal.request("invite_account", **values)
            box = QMessageBox(self)
            box.setWindowTitle("Private activation code")
            box.setTextFormat(Qt.TextFormat.PlainText)
            box.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            box.setText(
                f"Give this code privately to {data['username']}. It expires in 24 hours.\n\n{data['activation_code']}"
            )
            box.exec()
            self.load()

    def change_room(self):
        row = self.selected()
        if row["cancelled"]:
            raise ValueError("Cancelled classes cannot be edited.")
        form = Form(self, f"Change room · {row['course_code']} · {row['starts_at']}")
        form.line("room", "Room number or name", row.get("room"))
        values = form.values()
        if values is None:
            return
        room = values["room"].strip()
        if not room or room == row.get("room"):
            raise ValueError("Enter a different room number or name.")
        fields = dict(id=row["id"], version=row["version"], room=room)
        try:
            self.portal.request("change_schedule", **fields)
        except PortalError as exc:
            # The older host rejects partial payloads before executing the write.
            # Never replay an ambiguous timeout or a version conflict.
            if (
                exc.status != 400
                or str(exc) != "The request is missing a field or contains an unknown field."
            ):
                raise
            self.portal.request(
                "change_schedule",
                **fields,
                topic=row["topic"],
                starts_at=row["starts_at"].replace(" ", "T", 1),
                ends_at=row["ends_at"].replace(" ", "T", 1),
                cancelled=False,
            )
        self.load()
        self.status.setText(f"{row['course_code']} · Room changed to {room}.")

    def schedule(self, editing):
        row = self.selected() if editing else {}
        f = Form(self, "Edit scheduled class" if editing else "Schedule class")
        if not editing:
            f.pick("offering_id", "Course offering", self.offerings())
        f.line("topic", "Topic", row.get("topic"))
        f.line("room", "Room", row.get("room"))
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        for key, default in (("starts_at", now), ("ends_at", now + timedelta(hours=1))):
            f.line(
                key,
                key.replace("_", " ").title() + " (with UTC offset)",
                str(row.get(key) or default.isoformat()).replace(" ", "T"),
            )
        if editing:
            f.flag("cancelled", "Cancel this class")
            self.save(f, "change_schedule", id=row["id"], version=row["version"])
        else:
            self.save(f, "schedule_class")
