"""Student submission and lecturer review screens with local-only demo data."""
from datetime import date, datetime, timedelta
from pathlib import Path
import shutil
import tempfile
import weakref

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QColor, QDesktopServices
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QInputDialog,
    QLabel, QLineEdit, QListWidget, QMessageBox, QPushButton, QTabWidget,
    QTableWidget, QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget,
)

from .assignments import PreviewAssignments


def _read_cell(table, row, col, value, record_id=None):
    item = QTableWidgetItem("Not recorded" if value in (None, "") else str(value))
    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
    if record_id is not None:
        item.setData(Qt.ItemDataRole.UserRole, record_id)
    table.setItem(row, col, item)


class PreviewSubmissionStore:
    """Temporary demo roster and immutable submission-attempt history."""
    def __init__(self, portal, assignments):
        self.temp = tempfile.TemporaryDirectory(prefix="uslp-submission-preview-")
        weakref.finalize(portal, self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.assignments = assignments
        self.roster = []
        self.rows = {}
        self.next_id = 1
        courses = list(portal.courses.values())
        available_ids = set(assignments.assigned_course_ids)
        course_ids = available_ids or {course.id for course in courses}
        course_codes = {course.id: course.code for course in courses}
        for student in portal.students.values():
            enrolled_codes = {e.course_code for e in portal.enrollments.values()
                              if e.student_number == student.number
                              and e.status.casefold() in {"enrolled", "active", "completed"}}
            permitted = {course_id for course_id, code in course_codes.items()
                         if course_id in course_ids and code in enrolled_codes}
            self.roster.append({"id": student.id, "number": student.number, "name": student.name,
                                "course_ids": permitted,
                                "course_codes": {course_codes.get(cid) for cid in permitted}})
        next_id = max([entry["id"] for entry in self.roster], default=0) + 100
        for index, (number, name) in enumerate((
            ("PREVIEW-002", "Taylor Learner"),
            ("PREVIEW-003", "Jordan Learner"),
            ("PREVIEW-004", "Casey Learner"),
        )):
            self.roster.append({"id": next_id + index, "number": number, "name": name,
                                "course_ids": set(course_ids),
                                "course_codes": {course_codes.get(cid) for cid in course_ids}})
        # Seed one clearly fictional attempt and one returned attempt to demonstrate
        # history and review states without inventing grades or feedback.
        published = next((a for a in assignments.rows.values() if a["status"] == "Published"), None)
        if published and self.roster:
            file_path = self.root / "preview-submission.txt"
            file_path.write_text("Fictional student submission for preview testing.\n", encoding="utf-8")
            self._append(published, self.roster[0], [str(file_path)], "Preview submission sample", "Submitted",
                         datetime.now().astimezone().isoformat(timespec="seconds"))
            if len(self.roster) > 1:
                returned = self.root / "returned-preview-work.txt"
                returned.write_text("Fictional returned submission sample.\n", encoding="utf-8")
                self._append(published, self.roster[1], [str(returned)], "Preview returned sample", "Returned",
                             (datetime.now().astimezone() - timedelta(days=1)).isoformat(timespec="seconds"))

    def _append(self, assignment, student, paths, comment, status, submitted_at):
        key = (assignment["id"], student["number"])
        attempts = self.rows.setdefault(key, [])
        attempt = {
            "id": self.next_id,
            "reference": f"PREVIEW-SUB-{self.next_id:04d}",
            "assignment_id": assignment["id"],
            "student_number": student["number"],
            "student_name": student["name"],
            "attempt": len(attempts) + 1,
            "submitted_at": submitted_at,
            "status": status,
            "files": list(paths),
            "comment": comment,
        }
        self.next_id += 1
        attempts.append(attempt)
        return attempt

    def attempts(self, assignment_id, student_number):
        return list(self.rows.get((assignment_id, student_number), []))

    def latest(self, assignment_id, student_number):
        attempts = self.attempts(assignment_id, student_number)
        return attempts[-1] if attempts else None

    def add_attempt(self, assignment, student, source_files, comment=""):
        copied = []
        key = (assignment["id"], student["number"])
        for index, path in enumerate(source_files, 1):
            source = Path(path)
            target = self.root / f"submission-{self.next_id}-{index}{source.suffix.lower()}"
            shutil.copyfile(source, target)
            copied.append(str(target))
        attempts = self.attempts(*key)
        now = datetime.now().astimezone()
        late = now.date().isoformat() > assignment["deadline"]
        if late:
            status = "Submitted Late"
        elif attempts:
            status = "Resubmitted"
        else:
            status = "Submitted"
        return self._append(assignment, student, copied, comment, status, now.isoformat(timespec="seconds"))


class SubmissionForm(QDialog):
    def __init__(self, parent, assignment, attempt_number):
        super().__init__(parent)
        self.assignment = assignment
        self.paths = []
        self.setWindowTitle("Preview assignment submission")
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"{assignment['title']} · {assignment['course_code']}"))
        layout.addWidget(QLabel(f"Deadline: {assignment['deadline']} · Attempt {attempt_number}"))
        self.files = QListWidget()
        layout.addWidget(self.files, 1)
        file_controls = QHBoxLayout()
        add = QPushButton("Choose file(s)…"); add.clicked.connect(self.choose_files)
        remove = QPushButton("Remove selected"); remove.clicked.connect(self.remove_file)
        file_controls.addWidget(add); file_controls.addWidget(remove); file_controls.addStretch()
        layout.addLayout(file_controls)
        self.comment = QTextEdit(); self.comment.setPlaceholderText("Optional submission comment")
        self.comment.setMaximumHeight(80); layout.addWidget(self.comment)
        self.validation = QLabel(""); self.validation.setWordWrap(True); layout.addWidget(self.validation)
        notice = QLabel("Preview only · submitting copies files to temporary local storage; nothing is sent to the university server.")
        notice.setWordWrap(True); notice.setObjectName("panelDescription"); layout.addWidget(notice)
        buttons = QHBoxLayout()
        submit = QPushButton("Review and submit")
        cancel = QPushButton("Cancel")
        submit.clicked.connect(self.accept_submission); cancel.clicked.connect(self.reject)
        buttons.addStretch(); buttons.addWidget(submit); buttons.addWidget(cancel); layout.addLayout(buttons)

    def permitted_extensions(self):
        return {value.strip().casefold() for value in self.assignment.get("allowed_types", "").split(",")
                if value.strip().startswith(".")}

    def choose_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Select completed assignment file(s)", "",
                                                "Assignment files (*);;All files (*)")
        allowed = self.permitted_extensions()
        multiple = self.assignment.get("allow_multiple_files", False)
        max_files = self.assignment.get("max_submission_files", 1) if multiple else 1
        for path in paths:
            file = Path(path)
            try:
                if file.suffix.casefold() not in allowed:
                    raise ValueError(f"{file.name}: file type is not allowed ({self.assignment.get('allowed_types', 'unspecified')}).")
                size = file.stat().st_size
                if size == 0:
                    raise ValueError(f"{file.name}: empty files cannot be submitted.")
                if size > int(self.assignment.get("max_size_mb", 0)) * 1024 * 1024:
                    raise ValueError(f"{file.name}: exceeds the {self.assignment.get('max_size_mb')} MB limit.")
                if len(self.paths) >= max_files:
                    raise ValueError(f"This assignment allows at most {max_files} file(s) per attempt.")
                if path in self.paths:
                    continue
            except (OSError, ValueError) as error:
                QMessageBox.warning(self, "Submission file", str(error))
                continue
            self.paths.append(path)
            self.files.addItem(f"{file.name} · {file.suffix.upper().lstrip('.')} · {size:,} bytes")

    def remove_file(self):
        row = self.files.currentRow()
        if row >= 0:
            self.files.takeItem(row)
            self.paths.pop(row)

    def accept_submission(self):
        if not self.paths:
            self.validation.setText("Choose at least one valid file before submitting.")
            return
        self.accept()


class SubmissionsWindow(QDialog):
    """Preview student submission and lecturer review dashboards."""
    def __init__(self, parent, portal):
        super().__init__(parent)
        self.portal = portal
        self.preview = bool(portal.preview)
        self.setWindowTitle("Student Assignment Submissions")
        self.resize(1080, 710)
        self.assignment_store = None
        self.store = None
        if self.preview:
            self.assignment_store = getattr(portal, "preview_assignments", None)
            if self.assignment_store is None:
                self.assignment_store = PreviewAssignments(portal)
                portal.preview_assignments = self.assignment_store
            self.store = getattr(portal, "preview_submissions", None)
            if self.store is None:
                self.store = PreviewSubmissionStore(portal, self.assignment_store)
                portal.preview_submissions = self.store
        roles = portal.user.get("roles", [])
        self.role = "student" if "Student" in roles and "Lecturer" not in roles else "lecturer"
        root = QVBoxLayout(self)
        header = QHBoxLayout()
        heading = QLabel("Assignment Submissions"); heading.setObjectName("welcomeHeading")
        header.addWidget(heading); header.addStretch()
        self.mode = QLabel("PREVIEW MODE · fictional student work · local only" if self.preview
                           else "LIVE MODE · submission service unavailable")
        self.mode.setObjectName("noticeSummary"); header.addWidget(self.mode); root.addLayout(header)
        self.role_picker = QComboBox(); self.role_picker.addItem("Student view", "student"); self.role_picker.addItem("Lecturer view", "lecturer")
        self.role_picker.setCurrentIndex(0 if self.role == "student" else 1)
        self.role_picker.setEnabled(self.preview); self.role_picker.currentIndexChanged.connect(self.role_changed)
        root.addWidget(self.role_picker, alignment=Qt.AlignmentFlag.AlignRight)
        if not self.preview:
            note = QLabel("No confirmed assignment submission or file-storage API exists. No live submission records are displayed and no files are uploaded.")
            note.setWordWrap(True); note.setObjectName("panelDescription"); root.addWidget(note)
        self.tabs = QTabWidget(); root.addWidget(self.tabs, 1)
        self.student_page = self._student_page(); self.tabs.addTab(self.student_page, "Student submissions")
        self.lecturer_page = self._lecturer_page(); self.tabs.addTab(self.lecturer_page, "Lecturer review")
        self.student_actions = self._student_actions()
        self.lecturer_actions = self._lecturer_actions()
        close = QPushButton("Close"); close.clicked.connect(self.accept); root.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)
        if not self.preview:
            for widget in self._live_controls(): widget.setEnabled(False)
        self.role_changed()

    def _student_page(self):
        page = QWidget(); layout = QVBoxLayout(page)
        self.student_picker = QComboBox()
        if self.store:
            for student in self.store.roster:
                self.student_picker.addItem(f"{student['name']} · {student['number']}", student["number"])
        self.student_picker.currentIndexChanged.connect(self.refresh_student)
        self.student_picker.setVisible(self.preview)
        layout.addWidget(self.student_picker)
        filters = QHBoxLayout()
        self.student_search = QLineEdit(); self.student_search.setPlaceholderText("Search assignments")
        self.student_search.textChanged.connect(self.refresh_student)
        self.student_filter = QComboBox()
        for label, key in (("All assignments", "all"), ("Not submitted", "not_submitted"),
                           ("Submitted", "submitted"), ("Late", "late"),
                           ("Returned", "returned"), ("Closed", "closed")):
            self.student_filter.addItem(label, key)
        self.student_filter.currentIndexChanged.connect(self.refresh_student)
        filters.addWidget(self.student_search, 2); filters.addWidget(self.student_filter, 1)
        layout.addLayout(filters)
        self.student_stats = {}
        grid = QGridLayout()
        for col, key in enumerate(("available", "not_submitted", "submitted", "late", "returned", "upcoming")):
            card = QWidget(); card.setObjectName("panelCard"); box = QVBoxLayout(card)
            label = QLabel({"available":"Available assignments", "not_submitted":"Not submitted", "submitted":"Submitted", "late":"Late submissions", "returned":"Returned", "upcoming":"Upcoming deadlines"}[key]); label.setObjectName("cardTitle")
            value = QLabel("Unavailable" if not self.preview else "0"); value.setObjectName("cardValue")
            box.addWidget(label); box.addWidget(value); grid.addWidget(card, 0, col); self.student_stats[key] = value
        layout.addLayout(grid)
        self.student_table = self._table(["Assignment", "Course", "Deadline", "Submission status", "Attempts", "Latest submission"])
        layout.addWidget(self.student_table, 1)
        self.student_table.doubleClicked.connect(self.student_details)
        self.recent_submissions = QLabel("Recently submitted: unavailable")
        layout.addWidget(self.recent_submissions)
        return page

    def _lecturer_page(self):
        page = QWidget(); layout = QVBoxLayout(page); filters = QHBoxLayout()
        self.lecturer_course = QComboBox(); self.lecturer_assignment = QComboBox()
        self.lecturer_course.currentIndexChanged.connect(self.fill_assignments)
        self.lecturer_assignment.currentIndexChanged.connect(self.refresh_lecturer)
        filters.addWidget(QLabel("Assigned course")); filters.addWidget(self.lecturer_course, 1)
        filters.addWidget(QLabel("Assignment")); filters.addWidget(self.lecturer_assignment, 2)
        layout.addLayout(filters)
        self.lecturer_stats = {}
        grid = QGridLayout()
        for col, key in enumerate(("eligible", "submitted", "not_submitted", "late", "returned")):
            card = QWidget(); card.setObjectName("panelCard"); box = QVBoxLayout(card)
            label = QLabel({"eligible":"Eligible students", "submitted":"Submitted", "not_submitted":"Not submitted", "late":"Submitted late", "returned":"Returned"}[key]); label.setObjectName("cardTitle")
            value = QLabel("Unavailable" if not self.preview else "0"); value.setObjectName("cardValue")
            box.addWidget(label); box.addWidget(value); grid.addWidget(card, 0, col); self.lecturer_stats[key] = value
        layout.addLayout(grid)
        self.lecturer_table = self._table(["Student ID", "Student name", "Status", "Attempts", "Submitted at", "Latest files"])
        layout.addWidget(self.lecturer_table, 1); self.lecturer_table.doubleClicked.connect(self.lecturer_details)
        return page

    @staticmethod
    def _table(headers):
        table = QTableWidget(0, len(headers)); table.setHorizontalHeaderLabels(headers)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers); table.setAlternatingRowColors(True)
        table.verticalHeader().hide(); table.horizontalHeader().setStretchLastSection(True)
        return table

    def _student_actions(self):
        row = QHBoxLayout()
        self.submit_btn = QPushButton("Submit / resubmit files"); self.submit_btn.clicked.connect(self.submit_selected)
        self.student_detail_btn = QPushButton("View assignment and history"); self.student_detail_btn.clicked.connect(self.student_details)
        row.addWidget(self.submit_btn); row.addWidget(self.student_detail_btn); row.addStretch()
        container = QWidget(); container.setLayout(row)
        self.student_page.layout().addWidget(container)
        return [container]

    def _lecturer_actions(self):
        row = QHBoxLayout()
        self.review_btn = QPushButton("Review selected submission"); self.review_btn.clicked.connect(self.lecturer_details)
        row.addWidget(self.review_btn); row.addStretch()
        container = QWidget(); container.setLayout(row)
        self.lecturer_page.layout().addWidget(container)
        return [container]

    def _live_controls(self):
        return [self.student_picker, self.student_search, self.student_filter, self.submit_btn,
                self.student_detail_btn, self.lecturer_course, self.lecturer_assignment, self.review_btn]

    def role_changed(self, *_):
        self.role = self.role_picker.currentData() or self.role
        student_view = self.role == "student"
        self.tabs.setTabVisible(0, student_view)
        self.tabs.setTabVisible(1, not student_view)
        if self.preview:
            self.student_picker.setVisible(True)
            self.fill_courses()
        self.refresh_student()
        self.fill_assignments()

    def fill_courses(self):
        if not self.preview: return
        self.lecturer_course.blockSignals(True); self.lecturer_course.clear()
        course_ids = self.assignment_store.assigned_course_ids
        for course in self.portal.courses.values():
            if course.id in course_ids:
                self.lecturer_course.addItem(f"{course.code} · {course.title}", course.id)
        self.lecturer_course.blockSignals(False)

    def fill_assignments(self, *_):
        if not self.preview: return
        course_id = self.lecturer_course.currentData()
        self.lecturer_assignment.blockSignals(True); self.lecturer_assignment.clear()
        for assignment in self.assignment_store.rows.values():
            if assignment["course_id"] == course_id and assignment["status"] in {"Published", "Closed"}:
                self.lecturer_assignment.addItem(f"{assignment['title']} · {assignment['status']}", assignment["id"])
        self.lecturer_assignment.blockSignals(False)
        self.refresh_lecturer()

    def student_number(self):
        return self.student_picker.currentData() if self.preview else None

    def student_assignments(self):
        if not self.preview: return []
        student = next((r for r in self.store.roster if r["number"] == self.student_number()), None)
        if not student: return []
        rows = [a for a in self.assignment_store.rows.values()
                if a["course_id"] in student["course_ids"] and a["status"] in {"Published", "Closed"}]
        return rows

    def status_for(self, assignment, student):
        attempts = self.store.attempts(assignment["id"], student["number"])
        if not attempts:
            return "Closed" if assignment["status"] == "Closed" else "Not Submitted"
        latest = attempts[-1]
        return latest["status"]

    @staticmethod
    def status_group(status):
        if status == "Not Submitted": return "not_submitted"
        if status in {"Submitted", "Resubmitted", "Under Review"}: return "submitted"
        if status == "Submitted Late": return "late"
        if status == "Returned": return "returned"
        if status == "Closed": return "closed"
        return "all"

    def refresh_student(self, *_):
        if not hasattr(self, "student_table") or not self.preview: return
        student = next((r for r in self.store.roster if r["number"] == self.student_number()), None)
        records = self.student_assignments()
        counts = {key: 0 for key in self.student_stats}
        counts["available"] = sum(a["status"] == "Published" for a in records)
        for assignment in records:
            status = self.status_for(assignment, student)
            group = self.status_group(status)
            if group in counts: counts[group] += 1
            if (assignment["status"] == "Published" and
                    date.today().isoformat() <= assignment["deadline"] <=
                    (date.today() + timedelta(days=14)).isoformat()):
                counts["upcoming"] += 1
        for key, value in counts.items(): self.student_stats[key].setText(str(value))
        query = self.student_search.text().casefold().strip()
        filter_key = self.student_filter.currentData()
        shown = []
        for assignment in records:
            status = self.status_for(assignment, student)
            if filter_key == "closed" and assignment["status"] != "Closed": continue
            if filter_key not in {"all", "closed"} and self.status_group(status) != filter_key: continue
            if query and query not in f"{assignment['title']} {assignment['course_code']} {assignment['course_title']}".casefold(): continue
            shown.append((assignment, status))
        self.student_table.setRowCount(len(shown))
        for row, (assignment, status) in enumerate(shown):
            attempts = self.store.attempts(assignment["id"], student["number"])
            latest = attempts[-1] if attempts else None
            values = [assignment["title"], assignment["course_code"], assignment["deadline"], status,
                      len(attempts), latest["submitted_at"] if latest else "—"]
            for col, value in enumerate(values):
                _read_cell(self.student_table, row, col, value, assignment["id"])
                if col == 3 and status == "Submitted Late": self.student_table.item(row, col).setForeground(QColor("#A93232"))
        recent = sorted((attempt for (aid, number), attempts in self.store.rows.items()
                         if number == student["number"] for attempt in attempts),
                        key=lambda item: item["submitted_at"], reverse=True)[:1]
        self.recent_submissions.setText("Recently submitted: " + (f"{recent[0]['reference']} · {recent[0]['submitted_at']}" if recent else "No submissions yet."))
        selected = self.selected_assignment()
        self.submit_btn.setEnabled(bool(selected and self.can_submit(selected, student)))
        self.student_detail_btn.setEnabled(bool(selected))

    def selected_assignment(self):
        row = self.student_table.currentRow()
        if row < 0 or not self.assignment_store: return None
        try: return self.assignment_store.rows.get(int(self.student_table.item(row, 0).data(Qt.ItemDataRole.UserRole)))
        except (TypeError, ValueError): return None

    def can_submit(self, assignment, student):
        if assignment["status"] != "Published": return False
        attempts = self.store.attempts(assignment["id"], student["number"])
        if not attempts: return True  # First attempts remain visible as late when past due.
        if not assignment.get("allow_resubmissions", False): return False
        resubmit_by = assignment.get("resubmission_deadline", assignment["deadline"])
        return date.today().isoformat() <= resubmit_by

    def submit_selected(self):
        assignment = self.selected_assignment()
        student = next((r for r in self.store.roster if r["number"] == self.student_number()), None)
        if not assignment or not student: return
        attempts = self.store.attempts(assignment["id"], student["number"])
        attempt_number = len(attempts) + 1
        form = SubmissionForm(self, assignment, attempt_number)
        if not form.exec(): return
        names = [Path(path).name for path in form.paths]
        confirmation = (f"Assignment: {assignment['title']}\nCourse: {assignment['course_code']} · {assignment['course_title']}\n"
                        f"Files: {', '.join(names)}\nDeadline: {assignment['deadline']}\nAttempt: {attempt_number}\n\n"
                        "This is a local preview submission and will not be uploaded to the university server. Continue?")
        if QMessageBox.question(self, "Confirm preview submission", confirmation,
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                                QMessageBox.StandardButton.Cancel) != QMessageBox.StandardButton.Yes:
            return
        try:
            receipt = self.store.add_attempt(assignment, student, form.paths, form.comment.toPlainText().strip())
        except OSError as error:
            QMessageBox.warning(self, "Preview submission", f"Local preview files could not be copied: {error}")
            return
        QMessageBox.information(self, "Preview submission receipt",
            f"PREVIEW RECEIPT · NOT OFFICIAL\n\nAssignment: {assignment['title']}\nStudent: {student['name']}\n"
            f"Reference: {receipt['reference']}\nSubmitted: {receipt['submitted_at']}\n"
            f"Files: {', '.join(names)}\nStatus: {receipt['status']}\n\nNo server upload occurred.")
        self.refresh_student()

    def student_details(self, *_):
        assignment = self.selected_assignment()
        student = next((r for r in self.store.roster if r["number"] == self.student_number()), None) if self.store else None
        if assignment is None or student is None: return
        attempts = self.store.attempts(assignment["id"], student["number"])
        history = "\n".join(f"Attempt {a['attempt']} · {a['submitted_at']} · {a['status']} · "
                             f"{', '.join(Path(p).name for p in a['files'])}" for a in attempts) or "No submission attempts."
        QMessageBox.information(self, "Assignment and submission history",
            f"{assignment['title']} · {assignment['course_code']} · {assignment['course_title']}\n"
            f"Lecturer: {assignment['lecturer']}\nIssue date: {assignment['issue_date']} · Deadline: {assignment['deadline']}\n"
            f"Maximum marks: {assignment['max_marks']} · Allowed types: {assignment['allowed_types']} · Max {assignment['max_size_mb']} MB\n\n"
            f"Instructions\n{assignment['instructions']}\n\nSubmission attempts\n{history}")

    def eligible_students(self, assignment):
        return [student for student in self.store.roster if assignment["course_id"] in student["course_ids"]]

    def refresh_lecturer(self, *_):
        if not hasattr(self, "lecturer_table") or not self.preview: return
        assignment_id = self.lecturer_assignment.currentData()
        assignment = self.assignment_store.rows.get(assignment_id) if assignment_id else None
        students = self.eligible_students(assignment) if assignment else []
        values = {"eligible": len(students), "submitted": 0, "not_submitted": 0, "late": 0, "returned": 0}
        self.lecturer_table.setRowCount(len(students))
        for row, student in enumerate(students):
            attempts = self.store.attempts(assignment["id"], student["number"])
            latest = attempts[-1] if attempts else None
            status = latest["status"] if latest else "Not Submitted"
            values["submitted"] += int(status in {"Submitted", "Resubmitted", "Under Review"})
            values["not_submitted"] += int(status == "Not Submitted")
            values["late"] += int(status == "Submitted Late")
            values["returned"] += int(status == "Returned")
            files = ", ".join(Path(p).name for p in latest["files"]) if latest else "—"
            data = [student["number"], student["name"], status, len(attempts),
                    latest["submitted_at"] if latest else "—", files]
            for col, value in enumerate(data):
                _read_cell(self.lecturer_table, row, col, value, student["number"])
                if col == 2 and status == "Submitted Late": self.lecturer_table.item(row, col).setForeground(QColor("#A93232"))
        for key, value in values.items(): self.lecturer_stats[key].setText(str(value))
        self.review_btn.setEnabled(bool(assignment and self.lecturer_table.currentRow() >= 0))

    def lecturer_details(self, *_):
        assignment_id = self.lecturer_assignment.currentData()
        assignment = self.assignment_store.rows.get(assignment_id) if self.assignment_store and assignment_id else None
        row = self.lecturer_table.currentRow()
        if assignment is None or row < 0: return
        number = self.lecturer_table.item(row, 0).text()
        attempts = self.store.attempts(assignment["id"], number)
        history = "\n".join(f"Attempt {a['attempt']} · {a['submitted_at']} · {a['status']} · "
                             f"{', '.join(Path(p).name for p in a['files'])}" for a in attempts) or "No attempts submitted."
        QMessageBox.information(self, "Submission review · preview",
            f"{self.lecturer_table.item(row, 1).text()} · {number}\n{assignment['title']}\n\n{history}\n\n"
            "Preview review only. Grading and feedback are handled in a separate module.")
        if attempts and attempts[-1]["files"]:
            files = attempts[-1]["files"]
            names = [Path(p).name for p in files]
            name, ok = QInputDialog.getItem(self, "Preview submitted file", "Open a local preview file", names, 0, False)
            if ok and name:
                path = next(p for p in files if Path(p).name == name)
                QDesktopServices.openUrl(QUrl.fromLocalFile(path))

