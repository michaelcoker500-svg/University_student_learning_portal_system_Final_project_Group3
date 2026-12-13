"""Role-scoped reports built from the data already exposed to the frontend."""

import csv
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout,
)
from .academic_progress import AuthorizedReadTask


class ReportsAnalyticsWindow(QDialog):
    """Filter and export authorized snapshot rows; does not widen API scope."""

    def __init__(self, parent, portal):
        super().__init__(parent)
        self.portal = portal
        self.setWindowTitle("Reports & Analytics")
        self.resize(1050, 680)
        self.rows = []
        self.headers = []
        self._read_task = None
        self._build()
        self._load_report(self.report.currentText())

    def _available_reports(self):
        roles = set(self.portal.user.get("roles", []))
        student = "Student" in roles and not self.portal.user.get("staff")
        lecturer = "Lecturer" in roles
        reports = ["Students", "Courses", "Enrolments"]
        if "gradebook" in self.portal.actions or student:
            reports.extend(("Academic results", "Academic progress"))
        if "attendance_reports" in self.portal.actions:
            reports.append("Attendance")
        if self.portal.preview or lecturer or "list_resources" in self.portal.actions:
            reports.extend(("Assignments", "Submissions", "Timetable"))
        if "list_lecturers" in self.portal.actions and not student:
            reports.append("Lecturers")
        if "list_fees" in self.portal.actions or roles.intersection({"Administrator", "Super Administrator", "Finance", "Finance Staff"}):
            reports.append("Finance")
        return reports

    def _preview_store(self, attribute, factory):
        store = getattr(self.portal, attribute, None)
        if store is None:
            store = factory(self.portal)
            setattr(self.portal, attribute, store)
        return store

    def _build(self):
        root = QVBoxLayout(self); root.setContentsMargins(24, 22, 24, 22); root.setSpacing(12)
        top = QHBoxLayout()
        heading = QLabel("Reports & Analytics"); heading.setObjectName("welcomeHeading"); top.addWidget(heading)
        top.addStretch()
        self.mode = QLabel("PREVIEW MODE · fictional snapshot · unofficial" if self.portal.preview else
                           "Live snapshot · limited to records and actions available to your account")
        self.mode.setObjectName("noticeSummary"); top.addWidget(self.mode)
        root.addLayout(top)
        note = QLabel("Reports use records currently loaded or returned by existing authorized operations. A section with unavailable source data is shown as unavailable; no sample values are mixed into live reports.")
        note.setObjectName("panelDescription"); note.setWordWrap(True); root.addWidget(note)

        cards = QGridLayout(); self.metrics = {}
        for i, (key, title) in enumerate((("students", "Visible students"), ("courses", "Visible courses"),
                                           ("enrolments", "Visible enrolments"), ("activities", "Available activity"))):
            from PyQt6.QtWidgets import QFrame
            card = QFrame(); card.setObjectName("statCard"); box = QVBoxLayout(card)
            value = QLabel("0"); value.setObjectName("cardValue")
            caption = QLabel(title); caption.setObjectName("cardTitle")
            box.addWidget(value); box.addWidget(caption); cards.addWidget(card, 0, i); self.metrics[key] = value
        root.addLayout(cards)

        controls = QHBoxLayout()
        self.report = QComboBox(); self.report.addItems(self._available_reports()); self.report.currentTextChanged.connect(self._load_report)
        controls.addWidget(self.report, 1)
        self.search = QLineEdit(); self.search.setPlaceholderText("Search report rows")
        self.search.textChanged.connect(self._render); controls.addWidget(self.search, 2)
        self.filter = QComboBox(); self.filter.addItem("All values", "")
        self.filter.currentIndexChanged.connect(self._render); controls.addWidget(self.filter, 1)
        self.export_button = QPushButton("Export CSV"); self.export_button.clicked.connect(self.export_csv); controls.addWidget(self.export_button)
        root.addLayout(controls)
        self.filter_note = QLabel(); self.filter_note.setObjectName("panelDescription"); root.addWidget(self.filter_note)
        self.breakdown_title = QLabel("Record breakdown")
        self.breakdown_title.setObjectName("panelHeading"); root.addWidget(self.breakdown_title)
        self.breakdown = QVBoxLayout(); root.addLayout(self.breakdown)
        self.table = QTableWidget(0, 0); self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setStretchLastSection(True); root.addWidget(self.table, 1)
        self.empty = QLabel("No records are available for this report."); self.empty.setObjectName("emptyState")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter); root.addWidget(self.empty)
        close = QPushButton("Close"); close.clicked.connect(self.accept); root.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)

    def _load_report(self, kind):
        self.search.clear()
        self.filter.blockSignals(True); self.filter.clear(); self.filter.addItem("All values", "")
        operations = {"Assignments": ("list_resources", {"kind":"assignment"}),
                      "Submissions": ("list_submissions", {}), "Timetable": ("list_timetable", {}),
                      "Finance": ("list_fees", {}), "Lecturers": ("list_lecturers", {})}
        if not self.portal.preview and kind in operations and operations[kind][0] in self.portal.actions:
            action,fields = operations[kind]
            self.rows, self.headers = [], []
            self.filter.blockSignals(False)
            self._render()
            self._queue_read(kind,action,**fields)
            return
        if kind == "Students":
            self.headers = ["Student ID", "Name", "Programme", "Department", "Status"]
            self.rows = [[s.number, s.name, s.programme, s.department or "Not available", s.status.title()]
                         for s in self.portal.students.values()]
            self._set_filter(2)
        elif kind == "Courses":
            self.headers = ["Course code", "Course", "Department", "Credits", "Lesson count"]
            self.rows = [[c.code, c.title, c.department, c.credits,
                          c.total_lessons if c.total_lessons is not None else "Not supplied"]
                         for c in self.portal.courses.values()]
            self._set_filter(2)
        elif kind == "Enrolments":
            self.headers = ["Student ID", "Student", "Course code", "Course", "Term", "Status", "Lesson progress"]
            self.rows = [[e.student_number, e.student, e.course_code, e.course, e.term, e.status.title(),
                          f"{e.lessons_completed}/{e.total_lessons}" if e.total_lessons is not None else "Not supplied"]
                         for e in self.portal.enrollments.values()]
            self._set_filter(4)
        elif kind == "Academic results":
            self.headers = ["Course", "Assessment", "Published mark (%)"]
            self.rows = []
            if self.portal.preview:
                self.filter_note.setText("Preview snapshot has no gradebook source; academic results are unavailable rather than filled with fictional marks.")
            elif "gradebook" in self.portal.actions:
                self._queue_read(kind, "gradebook")
            else:
                self.filter_note.setText("Gradebook data is not available to this account.")
        elif kind == "Academic progress":
            from .academic_progress import PREVIEW_PROGRESS
            self.headers = ["Student ID", "Student", "Programme", "Academic year", "Semester", "Course", "Result", "Status"]
            if self.portal.preview:
                self.rows = [[r["student_id"], r["name"], r["programme"], r["academic_year"], r["semester"], r["course"], r["result"], r["status"]]
                             for r in PREVIEW_PROGRESS]
                self.filter_note.setText("Fictional examples only; unofficial and not based on university grade rules.")
            elif "gradebook" in self.portal.actions:
                self._queue_read(kind, "gradebook")
            else:
                self.filter_note.setText("Academic progress data is not available to this account.")
        elif kind == "Attendance":
            self.headers = ["Attendance data"]
            self.rows = []
            if "attendance_reports" in self.portal.actions and not self.portal.preview:
                self._queue_read(kind, "attendance_reports", group_by="course", filters={}, limit=100, offset=0)
            else:
                self.filter_note.setText("Attendance report data is not available in this mode or to this account.")
        elif kind == "Assignments":
            self.headers = ["Title", "Course", "Academic year", "Semester", "Deadline", "Status"]
            self.rows = []
            if self.portal.preview:
                from .assignments import PreviewAssignments
                store = self._preview_store("preview_assignments", PreviewAssignments)
                self.rows = [[r.get("title"), f"{r.get('course_code')} · {r.get('course_title')}", r.get("academic_year"),
                              r.get("semester"), r.get("deadline"), r.get("status")] for r in store.rows.values()]
                self.filter_note.setText("Fictional assignments from the existing session-only preview store.")
            else:
                self.filter_note.setText("No confirmed live assignment report contract is available.")
        elif kind == "Submissions":
            self.headers = ["Reference", "Student ID", "Student", "Assignment", "Submitted", "Status"]
            self.rows = []
            if self.portal.preview:
                from .assignments import PreviewAssignments
                from .submissions import PreviewSubmissionStore
                assignments = self._preview_store("preview_assignments", PreviewAssignments)
                store = self._preview_store("preview_submissions", lambda p: PreviewSubmissionStore(p, assignments))
                for attempts in store.rows.values():
                    for attempt in attempts:
                        assignment = assignments.rows.get(attempt["assignment_id"], {})
                        self.rows.append([attempt["reference"], attempt["student_number"], attempt["student_name"],
                                          assignment.get("title", "Not supplied"), attempt["submitted_at"], attempt["status"]])
                self.filter_note.setText("Fictional submissions from the existing temporary preview store.")
            else:
                self.filter_note.setText("No confirmed live submission report contract is available.")
        elif kind == "Timetable":
            self.headers = ["Course", "Lecturer", "Day", "Start", "End", "Room", "Semester"]
            self.rows = []
            if self.portal.preview:
                from .timetable import PreviewTimetableStore
                store = self._preview_store("preview_timetable", PreviewTimetableStore)
                self.rows = [[r.get("course_code"), r.get("lecturer"), r.get("day"), r.get("start"), r.get("end"),
                              r.get("room"), r.get("semester")] for r in store.rows]
                self.filter_note.setText("Fictional entries from the existing preview timetable store.")
            else:
                self.filter_note.setText("Timetable data is not exposed by the current report contract.")
        elif kind == "Lecturers":
            self.headers = ["Lecturer", "Department"]
            lecturers = self.portal.lookups.get("lecturers", [])
            self.rows = [[r.get("name", ""), r.get("department", "Not supplied")] for r in lecturers]
            self.filter_note.setText("Limited to lecturer directory fields returned to this account.")
        else:
            self.headers = ["Payment reference", "Student", "Programme", "Date", "Amount", "Status"]
            self.rows = []
            if self.portal.preview:
                from .finance import PreviewFinanceStore
                store = self._preview_store("preview_finance", PreviewFinanceStore)
                self.rows = [[r.get("reference"), r.get("student_name"), r.get("programme"), r.get("payment_date"),
                              f"SLE {r.get('amount', 0):,.2f}", r.get("status")] for r in store.payments.values()]
                self.filter_note.setText("Fictional transactions from the existing finance preview store; no payments were processed.")
            else:
                self.filter_note.setText("Finance reporting requires the finance permission and the host update.")
        if "Student" in self.portal.user.get("roles", []) and not self.portal.user.get("staff"):
            number = str(self.portal.user.get("student_number") or self.portal.user.get("linked_student_number") or "")
            name = str(self.portal.user.get("name") or "").casefold()
            column, name_column = {"Students": (0, 1), "Enrolments": (0, 1), "Academic progress": (0, 1),
                                  "Submissions": (1, 2), "Finance": (1, 1)}.get(kind, (None, None))
            if column is not None:
                if number:
                    self.rows = [row for row in self.rows if len(row) > column and str(row[column]) == number]
                elif name:
                    matches = {str(row[column]) for row in self.rows
                               if len(row) > max(column, name_column)
                               and str(row[name_column]).casefold() == name}
                    self.rows = [row for row in self.rows
                                 if len(row) > column and len(matches) == 1
                                 and str(row[column]) in matches]
                else:
                    self.rows = []
        self.filter.blockSignals(False)
        if kind in ("Students", "Courses", "Enrolments"):
            self.filter_note.setText("Filter values come from this account's visible records.")
        elif kind == "Academic results" and not self.filter_note.text():
            self.filter_note.setText("Published marks only. GPA, grades and official classifications are not derived here.")
        self._render()

    def _queue_read(self, report_kind, action, **fields):
        if self._read_task is not None:
            self.filter_note.setText("Another authorized report read is still finishing. Please wait a moment.")
            return
        self.report.setEnabled(False)
        self.filter_note.setText("Loading authorized report data in the background…")
        task = AuthorizedReadTask(self.portal, action, fields)
        self._read_task = task
        task.signals.finished.connect(lambda result, kind=report_kind: self._read_finished(kind, result))
        from PyQt6.QtCore import QThreadPool
        QThreadPool.globalInstance().start(task)

    def _read_finished(self, kind, result):
        self._read_task = None
        self.report.setEnabled(True)
        if self.report.currentText() != kind:
            return
        if isinstance(result, Exception):
            self.filter_note.setText(f"Report data could not be loaded: {result}")
            return
        if kind in ("Assignments","Submissions","Timetable","Finance","Lecturers"):
            records = result.get("lecturers" if kind=="Lecturers" else "items", [])
            self.headers = list(records[0]) if records else ["Records"]
            self.rows = [[r.get(k,"") for k in self.headers] for r in records]
            self.filter_note.setText(f"{len(records)} authorized records loaded." +
                                     (" Open the module for further pages." if len(records)==100 else ""))
        elif kind == "Attendance":
            records = result.get("groups", {}).get("items", [])
            if records:
                self.headers = list(records[0])
                self.rows = [[record.get(key, "") for key in self.headers] for record in records]
            else:
                self.filter_note.setText("The authorized attendance response contains no report rows.")
        else:
            marks = result.get("results", [])
            if kind == "Academic results":
                self.headers = ["Student ID", "Student", "Course", "Assessment", "Published mark (%)"]
                self.rows = [[r.get("student_number",""),r.get("student_name",""),r.get("course_code", ""), r.get("title", ""), r.get("mark_percent", "Not supplied")]
                             for r in marks]
                self.filter_note.setText("Published assessment marks only; no GPA or grade classification is calculated.")
            else:
                self.rows = [[r.get("student_number", "Not supplied"), r.get("student_name", "Not supplied"),
                              r.get("programme_name", "Not supplied"), r.get("session_name", "Not supplied"), r.get("semester_name", "Not supplied"),
                              r.get("course_code", ""), f"{r.get('mark_percent', 'Not supplied')}% · {r.get('title', '')}",
                              "Published assessment"] for r in marks]
                self.filter_note.setText("Published assessment data only; official calculations are not inferred.")
        self._render()

    def _set_filter(self, column):
        choices = sorted({str(row[column]) for row in self.rows if len(row) > column and row[column] not in (None, "")})
        for choice in choices: self.filter.addItem(choice, choice)

    def _render(self, *_):
        query = self.search.text().strip().casefold(); value = self.filter.currentData()
        visible = [row for row in self.rows if (not query or query in " ".join(map(str, row)).casefold())
                   and (not value or value in [str(cell) for cell in row])]
        self.table.setColumnCount(len(self.headers)); self.table.setHorizontalHeaderLabels(self.headers)
        self.table.setRowCount(len(visible))
        for r, record in enumerate(visible):
            for c, cell in enumerate(record):
                item = QTableWidgetItem(str(cell)); item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(r, c, item)
        self.empty.setVisible(not visible)
        self._render_breakdown(visible)
        self.metrics["students"].setText(str(len(self.portal.students)))
        self.metrics["courses"].setText(str(len(self.portal.courses)))
        self.metrics["enrolments"].setText(str(len(self.portal.enrollments)))
        self.metrics["activities"].setText(str(len(self.rows)))
        self._visible_rows = visible

    def _render_breakdown(self, rows):
        while self.breakdown.count():
            item = self.breakdown.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        report = self.report.currentText()
        column = {"Students": 2, "Courses": 2, "Enrolments": 4, "Attendance": 0,
                  "Assignments": 5, "Submissions": 5, "Timetable": 2, "Lecturers": 1,
                  "Academic results": 0, "Academic progress": 2, "Finance": 5}.get(report)
        if column is None or not rows or not any(len(row) > column for row in rows):
            label = QLabel("No supported breakdown is available for this report.")
            label.setObjectName("panelDescription"); self.breakdown.addWidget(label)
            return
        from collections import Counter
        counts = Counter(str(row[column]) for row in rows if len(row) > column and str(row[column]).strip())
        top = counts.most_common(5)
        self.breakdown_title.setText(f"Record counts by {self.headers[column] if column < len(self.headers) else 'group'}")
        from PyQt6.QtWidgets import QProgressBar
        maximum = max((count for _, count in top), default=1)
        for label_text, count in top:
            line = QHBoxLayout(); label = QLabel(label_text); label.setObjectName("panelDescription")
            bar = QProgressBar(); bar.setRange(0, maximum); bar.setValue(count); bar.setFormat(str(count))
            line.addWidget(label, 3); line.addWidget(bar, 2); self.breakdown.addLayout(line)

    def export_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export report", f"uslp_{self.report.currentText().lower().replace(' ', '_')}.csv", "CSV files (*.csv)")
        if not path: return
        try:
            with Path(path).open("w", newline="", encoding="utf-8-sig") as output:
                writer = csv.writer(output); writer.writerow(self.headers); writer.writerows(self._visible_rows)
        except OSError as error:
            QMessageBox.warning(self, "Export report", f"The report could not be written: {error}"); return
        QMessageBox.information(self, "Export report", "CSV report exported.")


def open_reports_analytics(parent, portal):
    ReportsAnalyticsWindow(parent, portal).exec()
