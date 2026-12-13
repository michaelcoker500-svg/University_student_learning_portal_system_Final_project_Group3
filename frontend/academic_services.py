"""Release 23 extensions to Academic tools. No database or network client here."""
from PyQt6 import sip
from pathlib import Path
from datetime import datetime
from PyQt6.QtCore import Qt, QThreadPool, QTimer, QSaveFile, QIODevice
from PyQt6.QtWidgets import (
    QDialog,
    QLabel,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QMessageBox,
    QFileDialog,
    QLineEdit,
    QInputDialog,
    QMenu,
    QComboBox,
)
from .academic_progress import AuthorizedReadTask
from .live_modules import Form
from .portal_client import PortalError

GROUPS = {
    "Registration": {
        "registration_options": "Open courses",
        "my_registrations": "My requests",
        "registration_queue": "Review requests",
        "set_registration_window": "Set registration dates and capacity",
    },
    "Calendar and exams": {
        "calendar_events": "Academic calendar",
        "list_exams": "Examinations",
        "save_calendar_event": "Create calendar draft",
        "schedule_exam": "Create exam draft",
        "teaching_history": "Lecturer attendance history",
    },
    "Student support": {
        "academic_progress": "Published averages by course",
        "advising_history": "Recommendations",
        "add_recommendation": "Add recommendation",
        "available_surveys": "Open surveys",
        "create_survey": "Create survey",
        "survey_summary": "Survey results",
    },
    "Reports and data": {
        "admin_summary": "University totals",
        "finance_report": "Semester finances",
        "admin_health": "Service health",
        "preview_import": "Import CSV",
        "export_csv": "Export CSV",
    },
    "Communication and account": {
        "search_portal": "Search classes, resources and inbox",
        "notification_summary": "Inbox totals",
        "schedule_announcement": "Schedule course announcement",
        "change_password": "Change password",
    },
}
CONTEXT = {
    "assignment": {
        "configure_assignment": "Submission rules",
        "link_assignment": "Link gradebook",
        "submission_report": "Submission counts",
    },
    "submission": {
        "submission_history": "Previous attempts",
        "resubmit_work": "Resubmit",
        "save_submission_grade": "Grade submission",
    },
}
CHILD = {
    "registration_options": {"request_registration": "Request registration"},
    "my_registrations": {"cancel_registration": "Cancel pending request"},
    "registration_queue": {"decide_registration": "Review selected request"},
    "available_surveys": {"submit_survey": "Answer survey"},
}
CHILD["calendar_events"] = CHILD["list_exams"] = {
    "edit_calendar_draft": "Edit draft",
    "publish_calendar_event": "Publish selected draft",
    "cancel_calendar_event": "Cancel selected event",
}
PAGED = set(
    "registration_options my_registrations registration_queue calendar_events list_exams teaching_history advising_history available_surveys search_portal".split()
)
SINGLE = {"admin_health", "admin_summary", "notification_summary", "submission_report"}
READS = PAGED | SINGLE | {"submission_history", "academic_progress", "survey_summary", "finance_report"}
FIELDS = {
    "set_registration_window": "offering_id opens_at closes_at capacity",
    "calendar_events": "semester_id",
    "list_exams": "semester_id",
    "save_calendar_event": "semester_id kind title starts_at ends_at venue offering_id",
    "edit_calendar_draft": "title starts_at ends_at venue",
    "schedule_exam": "semester_id offering_id title starts_at ends_at venue",
    "finance_report": "semester_id",
    "schedule_announcement": "offering_id title message due_at",
    "add_recommendation": "enrollment_id recommendation state follow_up",
    "create_survey": "title questions opens_at closes_at minimum_responses offering_id",
    "survey_summary": "id",
    "decide_registration": "decision reason",
    "configure_assignment": "allow_resubmit allow_late closed",
    "link_assignment": "max_marks assessment_id",
    "save_submission_grade": "points",
    "resubmit_work": "answer",
    "change_password": "current_password new_password repeat_password",
    "search_portal": "query",
    "preview_import": "kind",
    "export_csv": "kind",
}
NUM = {
    "semester_id",
    "offering_id",
    "enrollment_id",
    "assessment_id",
    "max_marks",
    "capacity",
    "minimum_responses",
    "id",
}
TIMES = {"starts_at", "ends_at", "due_at", "opens_at", "closes_at", "follow_up"}
LABELS = {
    "id": "Survey ID",
    "minimum_responses": "Minimum responses for report (2 or more)",
    "questions": "Rating questions · one per line",
    "assessment_id": "Existing draft ID · blank creates a new assessment",
    "answer": "Replacement answer or attachment description",
    "new_password": "New password · 12–256 characters",
}


PAGED.add("attendance_changes")
READS.add("attendance_changes")


GROUPS["Registration"].update(
    {
        "list_prerequisites": "Course prerequisites",
        "add_prerequisite": "Set prerequisite",
        "request_drop": "Request a course drop",
        "my_drops": "My drop requests",
        "drop_queue": "Review drop requests",
    }
)
GROUPS["Results and credits"] = {
    "weight_sheet": "Assessment weights",
    "result_candidates": "Calculate course results",
    "result_queue": "Review proposed results",
    "transcript": "Approved course results",
    "credit_summary": "Credits, semester GPA and CGPA",
    "performance_report": "Course performance",
}
GROUPS["Calendar and exams"].update(
    {
        "exam_roster": "Review exam eligibility",
        "my_clearances": "My exam eligibility",
        "teaching_report": "Teaching attendance and explanations",
    }
)
GROUPS["Reports and data"].update(
    {
        "survey_directory": "Survey directory",
        "archived_resources": "Archived coursework",
        "payment_schedule": "Charges and instalments",
    }
)
for kind in ("assignment", "material"):
    CONTEXT.setdefault(kind, {})["archive_resource"] = "Archive selected item"
CONTEXT["finance"] = {
    "payment_receipt": "View payment receipt",
    "allocate_payment": "Allocate payment to charge",
    "add_installment": "Schedule instalment",
}
CONTEXT["accounts"] = {"send_notification": "Send private notification"}
CHILD.update(
    {
        "list_prerequisites": {"remove_prerequisite": "Remove prerequisite"},
        "drop_queue": {"decide_drop": "Review request"},
        "weight_sheet": {"set_weight": "Set weight"},
        "result_candidates": {
            "propose_result": "Propose result",
            "propose_pass": "Propose special S pass",
        },
        "survey_directory": {"survey_summary": "Open results"},
        "submission_history": {"previous_file": "Save prior file"},
        "result_queue": {"decide_result": "Review result"},
        "exam_roster": {"set_clearance": "Set eligibility"},
        "teaching_history": {"explain_teaching": "Explain attendance"},
        "teaching_report": {"review_teaching": "Review explanation"},
        "archived_resources": {"restore_resource": "Restore as draft"},
    }
)
PAGED.update(
    "list_prerequisites my_drops drop_queue weight_sheet result_candidates result_queue transcript credit_summary performance_report exam_roster my_clearances survey_directory payment_schedule teaching_report archived_resources".split()
)
SINGLE.add("payment_receipt")
READS.update(PAGED | SINGLE)
FIELDS.update(
    {
        "add_prerequisite": "course_id required_course reference",
        "request_drop": "enrollment_id reason",
        "decide_drop": "decision reason",
        "set_weight": "weight",
        "propose_pass": "rule_reference reason",
        "propose_result": "rule_reference grade_points include_in_gpa",
        "decide_result": "decision reason",
        "set_clearance": "eligible reason",
        "allocate_payment": "charge_id amount",
        "add_installment": "due_on amount reference",
        "explain_teaching": "explanation",
        "review_teaching": "decision reason",
        "send_notification": "title message",
    }
)
NUM.update({"charge_id", "course_id", "required_course"})
LABELS.update(
    {
        "weight": "Weight % (0 removes it)",
        "grade_points": "Approved grade points",
        "rule_reference": "Policy reference and repeat decision",
        "include_in_gpa": "Include in GPA under approved policy",
        "due_on": "Due date · YYYY-MM-DD",
        "charge_id": "Charge ID from the fee ledger",
        "reference": "Reference",
        "required_course": "Must first pass",
        "course_id": "Course",
    }
)
NOTES = {
    "weight_sheet": "Set every assessment weight for the offering. The total must be 100%.",
    "result_candidates": "A blank percentage means marks or weights are incomplete. Confirm the campus scale before proposing.",
    "result_queue": "Review weights, grade points and policy reference. A different account must approve.",
    "transcript": "Only reviewed and approved results appear. This view is not a certified transcript.",
    "credit_summary": "Only approved results explicitly included in GPA count. A dash means no eligible points.",
    "exam_roster": "A dash under Eligible means awaiting review.",
    "payment_receipt": "Internal ledger record. Verify payment status before using this receipt.",
    "payment_schedule": "Remaining balance is per charge. Do not sum repeated balances across instalments.",
}


def menu(parent, services):
    if parent.portal.preview:
        return
    for title, options in GROUPS.items():
        allowed = [a for a in options if a in parent.portal.actions]
        if not allowed:
            continue
        sub = services.addMenu(title)
        for a in allowed:
            sub.addAction(options[a]).triggered.connect(lambda checked=False, k=a: launch(parent, k))


def contextual(window):
    if window.portal.preview:
        return
    options = CONTEXT.get(window.kind, {})
    allowed = [a for a in options if a in window.portal.actions]
    if not allowed:
        return
    button = QPushButton("More actions")
    button.setAutoDefault(False)
    sub = QMenu(button)
    for a in allowed:
        sub.addAction(options[a]).triggered.connect(
            lambda checked=False, k=a: window.run(lambda: launch(window, k, window.selected()))
        )
    button.setMenu(sub)
    window.buttons.addWidget(button)


def launch(parent, op, row=None, query=None):
    if parent.portal.preview or op not in parent.portal.actions:
        return
    window = ServiceWindow(parent, op, row or {}, query)
    window.exec()
    if window.changed:
        refresh = getattr(parent, "refresh_async", None) or getattr(parent, "load", None)
        if refresh:
            if hasattr(parent, "run"):
                parent.run(refresh)
            else:
                refresh()


def prepare(parent, op, row):
    p = parent.portal
    fixed = {}
    if op in {"decide_drop", "decide_result", "remove_prerequisite", "review_teaching"}:
        if not row.get("id") or row.get("state", "pending") != "pending":
            raise ValueError("Select a pending record.")
        fixed["id"] = row["id"]
    if op in {"restore_resource", "archive_resource"}:
        fixed.update(id=row["id"], version=row["version"])
    if op == "edit_calendar_draft":
        if row.get("published"):
            raise ValueError("Only drafts can be edited. Cancel and replace a published event.")
        fixed.update(id=row["id"], version=row["version"])
    if op == "send_notification":
        fixed["recipient_id"] = row["id"]
    if op == "explain_teaching":
        fixed["class_session_id"] = row["class_session_id"]
    if op == "set_weight":
        fixed["assessment_id"] = row["assessment_id"]
    if op == "propose_pass":
        fixed["enrollment_id"] = row["enrollment_id"]
    if op == "propose_result":
        if row.get("weighted_percent") is None:
            raise ValueError("Check published marks and assessment weights first.")
        fixed.update(enrollment_id=row["enrollment_id"], percentage=str(row["weighted_percent"]))
    if op == "set_clearance":
        fixed.update(exam_id=row["exam_id"], enrollment_id=row["enrollment_id"])
    if op in {"allocate_payment", "payment_receipt", "add_installment"}:
        kind = "charge" if op == "add_installment" else "payment"
        if row.get("kind") != kind:
            raise ValueError("Select a " + kind + " in the ledger.")
        fixed[kind + "_id"] = row["id"]
    if op == "survey_summary" and row.get("id"):
        return {"id": row["id"]}
    if op == "attendance_changes":
        return {"attendance_id": row["attendance_id"]}
    if op in ("request_registration",):
        fixed["offering_id"] = row["offering_id"]
    if op in (
        "cancel_registration",
        "decide_registration",
        "submit_survey",
        "submission_history",
    ):
        fixed["id"] = row["id"]
    if op in ("cancel_registration", "decide_registration") and row.get("state", "pending") != "pending":
        raise ValueError("Choose a pending request.")
    if op in (
        "publish_calendar_event",
        "cancel_calendar_event",
        "resubmit_work",
        "save_submission_grade",
    ):
        fixed.update(id=row["id"], version=row["version"])
    if op in ("link_assignment", "submission_report", "configure_assignment"):
        fixed["assignment_id"] = row["id"]
        if op != "submission_report":
            fixed["version"] = row["version"]
    if op == "link_assignment" and row.get("assessment_id"):
        raise ValueError("Already linked to an assessment.")
    if op == "save_submission_grade" and not row.get("assessment_id"):
        raise ValueError("Link the assignment to the gradebook first.")
    if op not in FIELDS and op != "submit_survey":
        return fixed
    f = Form(parent, op.replace("_", " ").title())
    if op == "submit_survey":
        for i, q in enumerate(row["questions"]):
            f.pick(
                str(i),
                q,
                [(None, "Choose a rating")] + [(j, str(j)) for j in range(1, 6)],
            )
    for key in FIELDS.get(op, "").split():
        label = LABELS.get(key, key.replace("_", " ").capitalize())
        optional = key in ("assessment_id", "follow_up", "grade_points") or (
            key == "offering_id" and op in ("save_calendar_event", "create_survey")
        )
        if optional and key != "assessment_id":
            label += " (optional)"
        if op == "edit_calendar_draft":
            f.line(key, label + (" · YYYY-MM-DDTHH:MM+00:00" if key in TIMES else ""), row[key])
        elif key == "include_in_gpa":
            f.flag(key, label, False)
        elif key == "eligible":
            f.pick(key, label, [(None, "Choose a decision"), (True, "Eligible"), (False, "Ineligible")])
        elif key in {"course_id", "required_course"} and p.courses:
            f.pick(key, label, [(i, r.code + " · " + r.title) for i, r in p.courses.items()])
        elif "password" in key:
            field = QLineEdit()
            field.setEchoMode(QLineEdit.EchoMode.Password)
            f.layout.addRow(label, field)
            f.fields[key] = field.text
        elif key in {"allow_late", "allow_resubmit", "closed"}:
            f.flag(key, label, bool(row[key]))
        elif key == "kind" or key in ("state", "decision"):
            choices = {
                "state": "open follow_up resolved",
                "decision": "approve reject",
                "kind": (
                    "holiday event deadline"
                    if op == "save_calendar_event"
                    else "students courses enrollments" + (" lecturers" if op == "preview_import" else "")
                ),
            }[key]
            f.pick(key, label, [(x, x.replace("_", " ").title()) for x in choices.split()])
        elif key in ("message", "recommendation", "questions", "answer"):
            f.paragraph(key, label)
        elif key in ("offering_id", "semester_id") and p.lookups.get(key.split("_")[0] + "s"):
            f.pick(
                key,
                label,
                ([(None, "All")] if optional else [])
                + [(r["id"], r["name"]) for r in p.lookups[key.split("_")[0] + "s"]],
            )
        elif key == "enrollment_id" and p.enrollments:
            f.pick(
                key,
                label,
                [
                    (i, f"{r.student_number} · {r.course_code} · {r.term}")
                    for i, r in p.enrollments.items()
                ],
            )
        else:
            f.line(key, label + (" · YYYY-MM-DDTHH:MM+00:00" if key in TIMES else ""))
    if op == "resubmit_work":
        f.file(True)
    data = f.values()
    if data is None:
        return None
    if op == "submit_survey":
        if None in data.values():
            raise ValueError("Rate each question.")
        return dict(**fixed, ratings=list(data.values()))
    for k, v in list(data.items()):
        if (
            k in ("assessment_id", "follow_up", "offering_id", "grade_points")
            and v in ("", None)
            and (k != "offering_id" or op in ("create_survey", "save_calendar_event"))
        ):
            del data[k]
            continue
        if k == "eligible" and v is None:
            raise ValueError("Choose an eligibility decision.")
        if k in NUM:
            if not str(v).isdigit() or int(v) < 1:
                raise ValueError("Enter a positive number for " + k)
            data[k] = int(v)
        if k in TIMES and datetime.fromisoformat(v.replace("Z", "+00:00")).utcoffset() is None:
            raise ValueError("Include a time zone.")
    if op == "create_survey":
        data["questions"] = [x.strip() for x in data["questions"].splitlines() if x.strip()]
    if op == "change_password" and data.pop("repeat_password") != data["new_password"]:
        raise ValueError("Passwords do not match.")
    if op == "preview_import":
        path, _ = QFileDialog.getOpenFileName(parent, "Choose CSV", "", "CSV (*.csv)")
        if not path:
            return None
        if Path(path).stat().st_size > 512000:
            raise ValueError("Split this CSV into smaller files.")
        data["data"] = Path(path).read_bytes().decode("utf-8-sig")
    return dict(**fixed, **data)


def report_pdf(title, records, offset):
    from html import escape
    from PyQt6.QtCore import QBuffer, QIODevice
    from PyQt6.QtGui import QPdfWriter, QTextDocument

    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    writer = QPdfWriter(buffer)
    writer.setResolution(96)
    writer.setTitle(title)
    doc = QTextDocument()
    content = [
        f"<h1>USLP · {escape(title)}</h1><p>Private portal copy · visible page only · records {offset + 1}–{offset + len(records)}<br>Generated {datetime.now().astimezone().isoformat(timespec='minutes')} · Uncertified</p>"
    ]
    for i, row in enumerate(records, 1 + offset):
        content.append(f"<h3>Record {i}</h3>")
        for k, v in row.items():
            content.append(
                f"<b>{escape(k.replace('_', ' ').capitalize())}</b> &nbsp; {escape(str(v)) if v is not None else '—'}<br>"
            )
    doc.setHtml("".join(content))
    doc.print(writer)
    del writer
    buffer.close()
    data = bytes(buffer.data())
    if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"):
        raise ValueError("PDF could not be generated.")
    return data


def save_bytes(path, data):
    target = QSaveFile(path)
    if (
        not target.open(QIODevice.OpenModeFlag.WriteOnly)
        or target.write(data) != len(data)
        or not target.commit()
    ):
        raise OSError("Could not save this file.")


class ServiceWindow(QDialog):
    def __init__(self, parent, op, row, query):
        super().__init__(parent)
        self.portal = parent.portal
        self.op = op
        self.row = row
        self.query = query
        self.task = None
        self.changed = False
        self.records = []
        self.offset = 0
        self.params = None
        self.confirm = None
        title = next((d[op] for d in [*GROUPS.values(), *CONTEXT.values()] if op in d), op)
        self.setWindowTitle(title)
        self.resize(920, 520)
        layout = QVBoxLayout(self)
        heading = QLabel(title)
        heading.setObjectName("welcomeHeading")
        layout.addWidget(heading)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        self.table = QTableWidget()
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        layout.addWidget(self.table)
        self.table.horizontalHeader().setSectionsClickable(True)
        self.table.horizontalHeader().sectionClicked.connect(self.table.resizeColumnToContents)
        self.bar = QHBoxLayout()
        layout.addLayout(self.bar)

        def add(name, fn):
            b = QPushButton(name)
            b.setAutoDefault(False)
            b.clicked.connect(lambda: self.safe(fn))
            self.bar.addWidget(b)
            return b

        self.retry = add("Refresh" if op in READS else "Open form", self.start)
        self.prev = add("Previous", lambda: self.page(self.offset - 50))
        self.next = add("Next", lambda: self.page(self.offset + 50))
        if op == "search_portal":
            add("Open module", self.open_search_module)
            self.table.itemActivated.connect(lambda *_: self.safe(self.open_search_module))
        for b in (self.prev, self.next):
            b.setVisible(op in PAGED)
            b.setEnabled(False)
        for k, v in CHILD.get(op, {}).items():
            if k in self.portal.actions:
                add(v, lambda key=k: self.selected(key))
        self.commit = add("Confirm import", self.commit_import)
        self.commit.hide()
        if op in (
            "transcript",
            "credit_summary",
            "performance_report",
            "payment_receipt",
            "payment_schedule",
            "my_clearances",
        ):
            add("Save page as PDF", self.export_page)
        add("Close", self.reject)
        QTimer.singleShot(
            0,
            lambda: self.safe(self.start)
            if not sip.isdeleted(self) and self.isVisible()
            else None
        )

    def open_search_module(self):
        row = self.table.currentRow()
        if not 0 <= row < len(self.records):
            raise ValueError("Select a search result first.")
        destinations = {
            "class": ("list_timetable", "open_timetable"),
            "material": ("list_resources", "open_learning_materials"),
            "assignment": ("list_resources", "open_assignments"),
            # The authenticated inbox read is scoped by recipient and is not
            # listed as a separate snapshot capability by the Release 24 host.
            "notification": (None, "open_notifications"),
        }
        target = destinations.get(self.records[row].get("kind"))
        if target is None or (target[0] and target[0] not in self.portal.actions):
            raise ValueError("This module is unavailable to your account.")
        owner = self.parent()
        while owner is not None and not hasattr(owner, target[1]):
            owner = owner.parent()
        if owner is None:
            raise ValueError("Open this module from the dashboard.")
        getattr(owner, target[1])()

    def export_page(self):
        if not self.records:
            raise ValueError("Load records first.")
        dest, _ = QFileDialog.getSaveFileName(
            self, "Save this page privately", self.op + ".pdf", "PDF (*.pdf)"
        )
        if not dest:
            return
        save_bytes(dest, report_pdf(self.windowTitle(), self.records, self.offset))
        self.status.setText("Saved the visible page only. Keep the PDF private.")

    def safe(self, fn):
        if self.task:
            return
        try:
            fn()
        except (OSError, ValueError, KeyError, TypeError, PortalError) as e:
            self.status.setText(
                str(e)
                if isinstance(e, (ValueError, PortalError)) and not isinstance(e, UnicodeError)
                else "Check the file, selected record and server version."
            )

    def start(self):
        if self.op == "preview_import":
            self.confirm = None
            self.commit.hide()
        data = {"query": self.query} if self.query else prepare(self, self.op, self.row)
        if data is None:
            return
        if self.op == "save_submission_grade":
            self.pending_grade = data
            self.send("assessment_sheet", {"assessment_id": self.row["assessment_id"]})
            return
        if self.op in READS:
            self.params = data
            self.page(0)
        elif self.op in ("preview_import", "export_csv"):
            self.send(self.op, data)
        else:
            self.write(self.op, data)

    def page(self, offset):
        args = dict(self.params)
        self.request_offset = max(0, offset)
        if self.op in PAGED:
            args.update(limit=50, offset=self.request_offset)
        self.send(self.op, args)

    def selected(self, k):
        i = self.table.currentRow()
        if not 0 <= i < len(self.records):
            raise ValueError("Select a record first.")
        if k == "survey_summary":
            launch(self, "survey_summary", self.records[i])
            return
        if k == "previous_file":
            r = self.records[i]
            if not r.get("filename"):
                raise ValueError("No attachment on that attempt.")
            self.send(k, dict(submission_id=self.row["id"], version=r["version"]))
            return
        data = prepare(self, k, self.records[i])
        if data is not None:
            self.write(k, data)

    def commit_import(self):
        if self.confirm:
            self.write("confirm_import", self.confirm)

    def write(self, op, data):
        msg = op.replace("_", " ").capitalize() + "?"
        if op == "propose_pass":
            msg = "Request a special S pass without a percentage or GPA points? Only use this for a documented pass-only decision."
        if op == "propose_result":
            msg = f"Submit {data['percentage']}% for independent review? Confirm the campus policy first. The provisional scale starts A at 80, A− at 75 and D at 40."
        if op == "decide_result":
            msg = (
                data["decision"].capitalize()
                + " this result? Approval completes the enrolment and releases the result."
            )
        if op == "resubmit_work":
            msg = "Replace the previous answer and attachment? Include the full replacement file."
        if op == "decide_registration":
            msg = data["decision"].capitalize() + " this registration request?"
        if op == "save_submission_grade":
            msg = f"Save {data['points']} out of {self.row['max_marks']} as a draft? Publish separately in Gradebook."
        if QMessageBox.question(self, "Confirm", msg) == QMessageBox.StandardButton.Yes:
            self.send(op, data)

    def send(self, op, args):
        if self.task:
            return
        if op not in self.portal.actions and not (
            op == "assessment_sheet" and "save_submission_grade" in self.portal.actions
        ):
            raise ValueError("Access unavailable. Refresh your dashboard.")
        self.sent = op
        self.args = args
        self.task = AuthorizedReadTask(self.portal, op, args)
        self.task.signals.finished.connect(self.finish)
        for i in range(self.bar.count()):
            self.bar.itemAt(i).widget().setEnabled(False)
        self.status.setText("Contacting the portal…")
        QThreadPool.globalInstance().start(self.task)

    def reject(self):
        if not self.task:
            super().reject()

    def finish(self, result):
        self.task = None
        for i in range(self.bar.count()):
            self.bar.itemAt(i).widget().setEnabled(True)
        self.prev.setEnabled(self.offset > 0)
        self.next.setEnabled(len(self.records) == 50)
        op = self.sent
        params = self.args
        self.args = {}
        if isinstance(result, Exception):
            self.status.setText(
                str(result)
                if isinstance(result, PortalError)
                else "No confirmation received. Refresh before trying again."
            )
            if getattr(result, "status", 0) == 401:
                self.signout()
            return
        if not isinstance(result, dict) or not result:
            self.status.setText("No usable response. Refresh before retrying.")
            return
        try:
            if op == "assessment_sheet":
                if result["published"]:
                    raise ValueError("Results already published.")
                self.write(
                    "save_submission_grade",
                    dict(**self.pending_grade, assessment_version=result["version"]),
                )
                return
            if op == "previous_file":
                import base64
                from pathlib import PureWindowsPath

                name = PureWindowsPath(result["filename"]).name
                if Path(name).suffix.lower() not in (".pdf", ".docx"):
                    raise ValueError()
                dest, _ = QFileDialog.getSaveFileName(self, "Save prior attempt privately", name)
                if dest:
                    save_bytes(dest, base64.b64decode(result["base64"], validate=True))
                self.status.setText("Saved." if dest else "Save cancelled.")
                return
            if op == "export_csv":
                dest, _ = QFileDialog.getSaveFileName(
                    self,
                    "Save in a private folder",
                    params["kind"] + ".csv",
                    "CSV (*.csv)",
                )
                if dest:
                    save_bytes(dest, result["csv"].encode("utf-8-sig"))
                self.status.setText("Export saved." if dest else "Save cancelled.")
                return
            if op == "preview_import":
                errors = result["errors"]
                self.render(errors or result["sample"])
                self.status.setText(
                    f"{result['total']} records · {len(errors)} errors. Review before confirming."
                )
                if not errors and "confirm_import" in self.portal.actions:
                    self.confirm = dict(**params, confirmation=result["confirmation"])
                    self.commit.show()
                return
            if op in READS:
                items = (
                    [result]
                    if op in SINGLE
                    else result["previous" if op == "submission_history" else "items"]
                )
                if not isinstance(items, list) or not all(isinstance(r, dict) for r in items):
                    raise TypeError
                self.offset = self.request_offset
                self.render(items)
                if "next_offset" in result:
                    self.next.setEnabled(result["next_offset"] is not None)
                note = (
                    "No records returned."
                    if not items
                    else f"{len(items)} records · starting at {self.offset + 1}"
                )
                if op == "survey_summary" and not items:
                    note = "Results require a closed survey and enough responses."
                if op == "academic_progress":
                    note += " · Published averages only. No GPA calculation."
                self.status.setText(note + "  " + NOTES.get(op, ""))
                return
            if (
                not any(
                    k in result
                    for k in (
                        "id",
                        "offering_id",
                        "saved",
                        "accepted",
                        "imported",
                        "sign_in_again",
                    )
                )
                or result.get("accepted") is False
            ):
                raise KeyError
            self.changed = True
            if op in CHILD.get(self.op, {}):
                self.records = []
                self.table.setRowCount(0)
                self.page(self.offset)
                self.status.setText("Saved. Refreshing records…")
                return
            if op == "change_password":
                self.signout()
                return
            self.confirm = None
            self.commit.hide()
            self.retry.setEnabled(False)
            self.render([result])
            self.status.setText(
                "Saved. Close to return." if op == self.op else "Saved. Refresh for the latest list."
            )
        except (KeyError, TypeError, ValueError, OSError):
            self.status.setText(
                "Could not display or save the reply. Refresh and verify before repeating the action."
            )

    def signout(self):
        owner = self.parent()
        while owner and not hasattr(owner, "logout_requested"):
            if isinstance(owner, QDialog):
                owner.reject()
            owner = owner.parent()
        self.changed = False
        self.reject()
        if owner:
            owner.logout_requested.emit()

    def render(self, items):
        self.records = items
        self.table.clear()
        self.table.setCurrentCell(-1, -1)
        keys = list(dict.fromkeys(k for r in items for k in r))
        self.table.setColumnCount(len(keys))
        self.table.setRowCount(len(items))
        self.table.setHorizontalHeaderLabels([k.replace("_", " ").capitalize() for k in keys])
        for i, row in enumerate(items):
            for j, k in enumerate(keys):
                v = row.get(k)
                item = QTableWidgetItem("—" if v is None else str(v))
                self.table.setItem(i, j, item)
        self.table.resizeColumnsToContents()
        self.prev.setEnabled(self.offset > 0)
        self.next.setEnabled(len(items) == 50)
