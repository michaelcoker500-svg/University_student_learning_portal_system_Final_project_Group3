"""Academic progress screens built only from authorized portal data.

Preview examples are intentionally local to this module and never enter the
Portal snapshot or live API client.
"""

from collections import defaultdict

from PyQt6.QtCore import QObject, QRunnable, QThreadPool, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QProgressBar, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QScrollArea, QWidget,
)


PREVIEW_PROGRESS = [
    {"student_id": "PREVIEW-001", "name": "Sample Student", "programme": "Practice Programme",
     "department": "Practice Faculty", "admission_year": "2024", "academic_year": "Preview Year 2024/25",
     "semester": "Semester 1", "course_code": "DEMO101", "course": "Introduction to Computing",
     "registered_credits": 3, "earned_credits": 3, "result": "Preview mark: 76%",
     "official_grade": "Not supplied", "status": "Completed · preview", "update_date": "2025-01-15"},
    {"student_id": "PREVIEW-001", "name": "Sample Student", "programme": "Practice Programme",
     "department": "Practice Faculty", "admission_year": "2024", "academic_year": "Preview Year 2024/25",
     "semester": "Semester 2", "course_code": "DEMO102", "course": "Digital Systems",
     "registered_credits": 4, "earned_credits": 0, "result": "No result recorded",
     "official_grade": "Not supplied", "status": "Incomplete · preview", "update_date": "2025-06-15"},
    {"student_id": "PREVIEW-002", "name": "Example Learner", "programme": "Business Studies",
     "department": "Practice Faculty", "admission_year": "2025", "academic_year": "Preview Year 2025/26",
     "semester": "Semester 1", "course_code": "BUS110", "course": "Business Foundations",
     "registered_credits": 3, "earned_credits": 3, "result": "Preview mark: 81%",
     "official_grade": "Not supplied", "status": "Completed · preview", "update_date": "2025-09-02"},
    {"student_id": "PREVIEW-002", "name": "Example Learner", "programme": "Business Studies",
     "department": "Practice Faculty", "admission_year": "2025", "academic_year": "Preview Year 2025/26",
     "semester": "Semester 2", "course_code": "BUS120", "course": "Applied Economics",
     "registered_credits": 3, "earned_credits": 0, "result": "Preview mark: 58%",
     "official_grade": "Not supplied", "status": "Outstanding · preview", "update_date": "2026-02-20"},
    {"student_id": "PREVIEW-003", "name": "Demo Learner", "programme": "Information Technology",
     "department": "Practice Faculty", "admission_year": "2023", "academic_year": "Preview Year 2024/25",
     "semester": "Semester 1", "course_code": "ICT120", "course": "Networks",
     "registered_credits": 4, "earned_credits": 4, "result": "Preview mark: 68%",
     "official_grade": "Not supplied", "status": "Completed · preview", "update_date": "2025-01-28"},
    {"student_id": "PREVIEW-003", "name": "Demo Learner", "programme": "Information Technology",
     "department": "Practice Faculty", "admission_year": "2023", "academic_year": "Preview Year 2025/26",
     "semester": "Semester 1", "course_code": "ICT210", "course": "Data Management",
     "registered_credits": 3, "earned_credits": 0, "result": "Result unavailable",
     "official_grade": "Not supplied", "status": "Incomplete · preview", "update_date": "2026-03-10"},
]

PREVIEW_ALERTS = [
    {"student_id": "PREVIEW-001", "category": "Incomplete record", "semester": "Semester 2",
     "date": "Preview date", "status": "Preview · Open", "follow_up": "Review missing result"},
    {"student_id": "PREVIEW-002", "category": "Outstanding course", "semester": "Semester 2",
     "date": "Preview date", "status": "Preview · Open", "follow_up": "Review course result"},
    {"student_id": "PREVIEW-003", "category": "Incomplete record", "semester": "Semester 1",
     "date": "Preview date", "status": "Preview · Open", "follow_up": "Check record completeness"},
]


class ReadSignals(QObject):
    finished = pyqtSignal(object)


class AuthorizedReadTask(QRunnable):
    """Run an existing authorized read without blocking the Qt event loop."""
    def __init__(self, portal, action, fields=None):
        super().__init__(); self.portal = portal; self.action = action; self.fields = fields or {}
        self.signals = ReadSignals()

    def run(self):
        try:
            result = self.portal.request(self.action, **self.fields)
        except Exception as error:
            result = error
        self.signals.finished.emit(result)


class AcademicProgressWindow(QDialog):
    """Student progress overview; does not derive official grades or standing."""

    HEADERS = ("Student ID", "Student", "Programme", "Academic year", "Semester",
               "Course code", "Course", "Registered credits", "Earned credits",
               "Assessment result", "Official grade", "Course status")

    def __init__(self, parent, portal):
        super().__init__(parent)
        self.portal = portal
        self.user = portal.user
        self.is_student = "Student" in self.user.get("roles", []) and not self.user.get("staff")
        self.show_awards = not portal.preview and "transcript" in portal.actions
        self.load_error = None
        self.setWindowTitle("Academic Progress")
        area = (parent or self).screen().availableGeometry()
        self.resize(min(1240, int(area.width() * .94)), min(760, int(area.height() * .88)))
        self.rows = self._load_rows()
        self._enrolments = [dict(r) for r in self.rows]
        self._gradebook_task = None
        self._build()
        if hasattr(self, "load_results_button"):
            self.load_published_results()

    def _load_rows(self):
        if self.portal.preview:
            rows = [dict(row) for row in PREVIEW_PROGRESS]
            # Preview students can only see their own fictional profile.
            if self.is_student:
                rows = [row for row in rows if row["student_id"] == "PREVIEW-001"]
            return rows

        students = list(self.portal.students.values())
        enrollments = list(self.portal.enrollments.values())
        student_by_number = {s.number: s for s in students}
        rows = []
        for enrollment in enrollments:
            student = student_by_number.get(enrollment.student_number)
            if student is None:
                continue
            course = next((item for item in self.portal.courses.values()
                           if item.code == enrollment.course_code), None)
            semester, separator, academic_year = str(enrollment.term or "").partition(" / ")
            rows.append({
                "enrollment_id": getattr(enrollment, "id", None), "student_id": student.number, "name": student.name,
                "programme": student.programme or "Not available",
                "department": student.department or "Not supplied",
                "admission_year": str(student.admitted_on or "Not available")[:4],
                "academic_year": academic_year if separator else enrollment.term or "Not available",
                "semester": semester if separator else enrollment.term or "Not available",
                "course_code": enrollment.course_code,
                "course": enrollment.course,
                "registered_credits": course.credits if course is not None else None,
                "earned_credits": None,
                "result": "Awaiting marks" if "gradebook" in self.portal.actions else "Marks unavailable",
                "official_grade": "Pending" if self.show_awards else "Not supplied by current API",
                "status": enrollment.status.title() if enrollment.status else "Not available",
                "alert": "",
            })
        # Gradebook results are published marks only. Never infer GPA, credits
        # earned, letter grades, standing, or warnings from percentages.
        if self.is_student:
            # Restrict again at the UI boundary. If the account identity cannot
            # be matched, never display an unfiltered student directory.
            number = str(self.user.get("student_number") or self.user.get("linked_student_number") or "")
            if number:
                rows = [r for r in rows if r["student_id"] == number]
            elif self.user.get("name"):
                matches = {r["student_id"] for r in rows
                           if r["name"].casefold() == str(self.user["name"]).casefold()}
                rows = [r for r in rows if len(matches) == 1 and r["student_id"] in matches]
            else:
                rows = []
        return rows

    def _build(self):
        shell = QVBoxLayout(self)
        shell.setContentsMargins(12, 10, 12, 10)
        header = QHBoxLayout()
        self.back_button = QPushButton("← Back to dashboard")
        self.back_button.setAutoDefault(False)
        self.back_button.clicked.connect(self.reject)
        header.addWidget(self.back_button)
        shell.addLayout(header)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        shell.addWidget(self.scroll, 1)
        body = QWidget()
        root = QVBoxLayout(body)
        root.setContentsMargins(24, 22, 24, 22)
        root.setSpacing(12)
        heading = QLabel("Academic Progress")
        heading.setObjectName("welcomeHeading")
        header.addWidget(heading, 1)
        self.mode = QLabel(
            "PREVIEW MODE · fictional examples · unofficial and not university policy" if self.portal.preview else
            "Live view · only records returned within your account's access scope"
        )
        self.mode.setObjectName("noticeSummary")
        self.mode.setWordWrap(True)
        root.addWidget(self.mode)
        note = QLabel(
            "Published assessment marks and enrolment records are shown where supplied. "
            "Open approved results for earned credits and grades. GPA/CGPA uses only approved, included results."
            if not self.portal.preview and "transcript" in self.portal.actions else
            "This view shows assessment marks. GPA/CGPA requires approved results and grade points.")
        if not self.portal.preview:
            from .academic_services import launch
            for action, caption in (("transcript","Approved results"),("credit_summary","Credits and GPA")):
                if action in self.portal.actions:
                    button=QPushButton(caption)
                    button.setAutoDefault(False)
                    button.clicked.connect(lambda checked=False, op=action: launch(self,op))
                    header.addWidget(button)
        note.setObjectName("panelDescription")
        note.setWordWrap(True)
        root.addWidget(note)
        self.gradebook_status = QLabel()
        self.gradebook_status.setObjectName("panelDescription")
        root.addWidget(self.gradebook_status)
        if not self.portal.preview and "gradebook" in self.portal.actions:
            self.load_results_button = QPushButton("Refresh published marks")
            self.load_results_button.clicked.connect(self.load_published_results)
            root.addWidget(self.load_results_button, alignment=Qt.AlignmentFlag.AlignLeft)
            self.gradebook_status.setText("Published marks load in the background when requested.")

        metrics = QGridLayout()
        self.metric_labels = {}
        for index, (key, title) in enumerate((
            ("students", "Students in visible records"), ("targets", "Target status (if supplied)"),
            ("registered", "Registered credits"),
            ("earned", "Earned credits"), ("results", "Available marks"),
            ("incomplete", "Records without results"), ("attention", "Academic attention status"),
        )):
            card = QFrame(); card.setObjectName("statCard")
            box = QVBoxLayout(card)
            value = QLabel("—"); value.setObjectName("cardValue")
            caption = QLabel(title); caption.setObjectName("cardTitle")
            box.addWidget(caption); box.addWidget(value)
            if not self.portal.preview and (key in ("targets","attention") or (key=="earned" and not self.show_awards)):
                card.setParent(self)
                card.hide()
            else:
                pos = metrics.count()
                metrics.addWidget(card, pos // 3, pos % 3)
            self.metric_labels[key] = value
        root.addLayout(metrics)

        controls = QHBoxLayout()
        self.search = QLineEdit(); self.search.setPlaceholderText("Search student, course or term")
        self.search.textChanged.connect(self._render)
        controls.addWidget(self.search, 2)
        self.student_filter = QComboBox(); self.student_filter.addItem("All students", "")
        self.semester = QComboBox(); self.semester.addItem("All semesters", "")
        controls.addWidget(self.semester, 1)
        self.programme = QComboBox(); self.programme.addItem("All programmes", "")
        self.year = QComboBox(); self.year.addItem("All academic years", "")
        self.course = QComboBox(); self.course.addItem("All courses", "")
        controls.addWidget(self.student_filter, 1)
        controls.addWidget(self.programme, 1)
        controls.addWidget(self.year, 1)
        controls.addWidget(self.course, 1)
        self.semester.currentIndexChanged.connect(self._render)
        self.programme.currentIndexChanged.connect(self._render)
        self.year.currentIndexChanged.connect(self._render)
        self.course.currentIndexChanged.connect(self._render)
        self.student_filter.currentIndexChanged.connect(self._render)
        self._refresh_filter_options()
        root.addLayout(controls)

        self.table = QTableWidget(0, len(self.HEADERS))
        self.table.setHorizontalHeaderLabels(self.HEADERS)
        header = self.table.horizontalHeader()
        header.setSectionsClickable(True)
        header.sectionClicked.connect(self._expand_column)
        self.table.setHorizontalScrollMode(QTableWidget.ScrollMode.ScrollPerPixel)
        self.table.setWordWrap(False)
        self.search.setMinimumWidth(145)
        if not self.portal.preview and not self.show_awards:
            self.table.setColumnHidden(8, True)
            self.table.setColumnHidden(10, True)
        root.addWidget(QLabel("Click a column heading to show its full contents."))
        self.table.setAlternatingRowColors(True); self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.itemSelectionChanged.connect(self._show_profile)
        self.table.setMinimumHeight(240)
        root.addWidget(self.table, 1)
        self.profile = QLabel("Select a row to view the available student and semester details.")
        self.profile.setObjectName("panelDescription"); self.profile.setWordWrap(True)
        root.addWidget(self.profile)
        updates_title = QLabel("Recent academic performance updates")
        updates_title.setObjectName("panelHeading")
        root.addWidget(updates_title)
        self.updates = QListWidget()
        root.addWidget(self.updates)
        self.chart_title = QLabel("Academic performance summaries")
        self.chart_title.setObjectName("panelHeading")
        root.addWidget(self.chart_title)
        self.chart = QVBoxLayout(); root.addLayout(self.chart)
        alerts_title = QLabel("Academic alerts and record checks")
        alerts_title.setObjectName("panelHeading")
        root.addWidget(alerts_title)
        self.alerts_note = QLabel()
        self.alerts_note.setObjectName("panelDescription")
        self.alerts_note.setWordWrap(True)
        root.addWidget(self.alerts_note)
        self.alerts = QListWidget()
        root.addWidget(self.alerts)
        self.empty = QLabel("No academic records are available in this view.")
        self.empty.setObjectName("emptyState"); self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self.empty)
        footer = QHBoxLayout()
        self.chart_summary = QLabel()
        self.chart_summary.setObjectName("panelDescription")
        footer.addWidget(self.chart_summary, 1)
        records = QPushButton("Open academic record search")
        records.clicked.connect(self._open_academic_records)
        footer.addWidget(records)
        reports = QPushButton("Open academic reports")
        reports.clicked.connect(self._open_reports)
        footer.addWidget(reports)
        close = QPushButton("Close"); close.clicked.connect(self.accept); footer.addWidget(close)
        root.addLayout(footer)
        self.scroll.setWidget(body)
        self._render()

    def _refresh_filter_options(self):
        definitions = (
            (self.student_filter, "All students", "student_id", "name"),
            (self.semester, "All semesters", "semester", None),
            (self.programme, "All programmes", "programme", None),
            (self.year, "All academic years", "academic_year", None),
            (self.course, "All courses", "course_code", "course"),
        )
        for combo, placeholder, key, label_key in definitions:
            selected = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            combo.addItem(placeholder, "")
            options = {}
            for record in self.rows:
                value = str(record.get(key, "") or "")
                if value:
                    options[value] = str(record.get(label_key, value)) if label_key else value
            for value, label in sorted(options.items(), key=lambda item: item[1].casefold()):
                combo.addItem(f"{label} ({value})" if label_key else label, value)
            index = combo.findData(selected)
            combo.setCurrentIndex(index if index >= 0 else 0)
            combo.blockSignals(False)

    def _open_reports(self):
        if hasattr(self.parent(), "open_reports_analytics"):
            self.parent().open_reports_analytics()

    def _open_academic_records(self):
        if hasattr(self.parent(), "open_integrations"):
            self.parent().open_integrations("academic")

    def load_published_results(self):
        if self._gradebook_task is not None:
            return
        self.gradebook_status.setText("Loading authorized published marks…")
        self.load_results_button.setEnabled(False)
        task = AuthorizedReadTask(self.portal, "gradebook")
        self._gradebook_task = task
        task.signals.finished.connect(self._gradebook_loaded)
        QThreadPool.globalInstance().start(task)

    def _gradebook_loaded(self, result):
        self._gradebook_task = None
        self.load_results_button.setEnabled(True)
        if isinstance(result, Exception):
            self.load_error = str(result)
            self.gradebook_status.setText(f"Published marks could not be loaded: {result}")
            return
        self.rows = [dict(r, result="No published mark") for r in self._enrolments]
        if self.show_awards:
            approved = {x["enrollment_id"]:x for x in result.get("approved",[]) if isinstance(x,dict) and x.get("enrollment_id")}
            for r in self.rows:
                final=approved.get(r.get("enrollment_id"))
                if final:
                    r.update(official_grade=final.get("grade"),earned_credits=final.get("earned"))
                    if final.get("grade")=="S":r["result"]="Approved pass"
        matches = {(str(r["student_id"]), r["course_code"], r["semester"], r["academic_year"]): r for r in self.rows}
        students = {s.number: s for s in self.portal.students.values()}
        own_ids = {row["student_id"] for row in self.rows}
        linked_number = str(self.user.get("student_number") or self.user.get("linked_student_number") or "")
        appended = 0
        for mark in result.get("results", []):
            number = mark.get("student_number")
            if self.is_student:
                if number and linked_number and str(number) != linked_number:
                    continue
                if not number and len(own_ids) == 1:
                    number = next(iter(own_ids))
                if not number or (own_ids and str(number) not in own_ids):
                    continue
            row = matches.pop((str(number), mark.get("course_code"), mark.get("semester_name"), mark.get("session_name")), None)
            if row is not None:
                row["result"] = f"Published assessment: {mark['mark_percent']}% · {mark.get('title', 'Assessment')}"
                appended += 1
                continue
            student = students.get(number) if number else None
            self.rows.append({
                "student_id": number or "Not supplied",
                "name": student.name if student else self.user.get("name", "Not supplied") if self.is_student else "Not supplied",
                "programme": student.programme if student else "Not supplied",
                "department": student.department if student and student.department else "Not supplied",
                "admission_year": str(student.admitted_on or "Not available")[:4] if student else "Not available",
                "academic_year": mark.get("session_name", "Not supplied"),
                "semester": mark.get("semester_name", "Not supplied"),
                "course_code": mark.get("course_code", "Not supplied"),
                "course": mark.get("course_title", "Course"),
                "registered_credits": None,
                "earned_credits": None,
                "result": f"Published assessment: {mark.get('mark_percent', 'Not available')}% · {mark.get('title', 'Assessment')}",
                "official_grade": "Not supplied by current API",
                "status": "Published assessment mark",
                "alert": "",
            })
            appended += 1
        self._refresh_filter_options()
        self.gradebook_status.setText(
            f"Loaded {appended} authorized published assessment mark record(s). "
            "GPA and official grades are not calculated.")
        self._render()

    def _expand_column(self, column):
        self._fit_column(column, True)
        self.table.horizontalScrollBar().setValue(self.table.columnViewportPosition(column) + self.table.horizontalScrollBar().value())

    def _fit_column(self, column, expand=False):
        header = self.table.horizontalHeader()
        title = max(header.sectionSizeHint(column), header.fontMetrics().horizontalAdvance(self.HEADERS[column]) + 54)
        fm = self.table.fontMetrics()
        width = max((fm.horizontalAdvance(self.table.item(r, column).text()) + 32
                     for r in range(self.table.rowCount())), default=title)
        self.table.setColumnWidth(column, max(title, width if expand else min(width, 320)))

    def _render(self, *_):
        query = self.search.text().strip().casefold()
        student_id = self.student_filter.currentData()
        term = self.semester.currentData()
        programme = self.programme.currentData()
        academic_year = self.year.currentData()
        course_code = self.course.currentData()
        filtered = [r for r in self.rows if (not query or query in " ".join(map(str, r.values())).casefold())
                    and (not student_id or r["student_id"] == student_id)
                    and (not term or r["semester"] == term)
                    and (not programme or r["programme"] == programme)
                    and (not academic_year or r["academic_year"] == academic_year)
                    and (not course_code or r.get("course_code") == course_code)]
        students = {r["student_id"] for r in filtered if r["student_id"] != "Not supplied"}
        results = sum("Published assessment:" in r["result"] or "Preview mark:" in r["result"] for r in filtered)
        self.metric_labels["students"].setText(str(len(students)))
        self.metric_labels["targets"].setText("Not supplied")
        registered = [r.get("registered_credits") for r in filtered if isinstance(r.get("registered_credits"), (int, float))]
        earned = [r.get("earned_credits") for r in filtered if isinstance(r.get("earned_credits"), (int, float))]
        self.metric_labels["registered"].setText(str(sum(registered)) if registered else "Not supplied")
        self.metric_labels["earned"].setText(str(sum(earned)) if earned else ("Pending" if self.show_awards else "Not supplied"))
        self.metric_labels["results"].setText(str(results))
        incomplete = sum(
            "Published assessment:" not in record["result"]
            and "Preview mark:" not in record["result"] and record["result"]!="Approved pass"
            for record in filtered)
        self.metric_labels["incomplete"].setText(str(incomplete))
        self.metric_labels["attention"].setText(
            f"Preview: {len({r['student_id'] for r in filtered if r.get('alert')})}" if self.portal.preview
            else "Not supplied")
        self.table.setRowCount(len(filtered))
        for row_index, record in enumerate(filtered):
            for column, key in enumerate(("student_id", "name", "programme", "academic_year", "semester",
                                          "course_code", "course", "registered_credits", "earned_credits",
                                          "result", "official_grade", "status")):
                value = record.get(key)
                if key in ("registered_credits", "earned_credits"):
                    if value is None:
                        value = "—" if self.show_awards else "Not supplied by current API"
                    elif self.portal.preview:
                        value = f"{value} · preview"
                item = QTableWidgetItem(str(value if value not in (None, "") else "Not supplied"))
                item.setToolTip(item.text())
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(row_index, column, item)
        for col in range(self.table.columnCount()):
            if not self.table.isColumnHidden(col):
                self._fit_column(col)
        self.empty.setVisible(not filtered)
        self._update_chart(filtered)
        self._update_alerts(filtered)
        self._update_recent_updates(filtered)
        self.chart_summary.setWordWrap(True)
        self.chart_summary.setText("Performance trend: unavailable · no approved comparable semester marks were supplied." if not results else
                                   f"Available marks: {results}. Preview averages are illustrative only; no official GPA, grade distribution or ranking is calculated.")

    def _show_profile(self):
        row = self.table.currentRow()
        if row < 0 or row >= self.table.rowCount():
            self.profile.setText("Select a row to view the available student and semester details.")
            return
        selected_id = self.table.item(row, 0).text()
        records = [record for record in self.rows if record["student_id"] == selected_id]
        current = next((record for record in records
                        if record["academic_year"] == self.table.item(row, 3).text()
                        and record["semester"] == self.table.item(row, 4).text()), records[0])
        registered = [record["registered_credits"] for record in records
                      if isinstance(record.get("registered_credits"), (int, float))]
        earned = [record["earned_credits"] for record in records
                  if isinstance(record.get("earned_credits"), (int, float))]
        completed_semesters = {(record["academic_year"], record["semester"]) for record in records
                               if "completed" in record["status"].casefold()}
        self.profile.setText(
            f"Student: {current['name']} · ID: {selected_id} · Programme: {current['programme']} · "
            f"Faculty/department: {current.get('department', 'Not supplied')} · "
            f"Admission year: {current.get('admission_year', 'Not supplied')} · "
            f"Academic year/semester: {current['academic_year']} / {current['semester']} · "
            f"Completed semesters: {len(completed_semesters)} · "
            f"Registered credits: {sum(registered) if registered else 'Not supplied'} · "
            f"Earned credits: {sum(earned) if earned else 'Not supplied'} · "
            f"Outstanding credits: {sum(registered) - sum(earned) if registered and earned else 'Not supplied'} · "
            "GPA/CGPA: see Credits, semester GPA and CGPA if authorised. Standing is not shown here.")

    def _update_alerts(self, records):
        self.alerts.clear()
        if not self.portal.preview:
            self.alerts_note.setText(
                "For advising notes, open Recommendations if authorised. This page does not determine official alert status.")
            self.alerts.addItem("No official alert data is available; no thresholds or warnings are inferred.")
            return
        visible_ids = {record["student_id"] for record in records}
        alerts = [alert for alert in PREVIEW_ALERTS if alert["student_id"] in visible_ids]
        self.alerts_note.setText("Fictional preview alerts only; they are not official university decisions.")
        for alert in alerts:
            student = next((record["name"] for record in PREVIEW_PROGRESS
                            if record["student_id"] == alert["student_id"]), "Preview student")
            self.alerts.addItem(
                f"{student} ({alert['student_id']}) · {alert['category']} · {alert['semester']} · "
                f"{alert['date']} · {alert['status']} · Follow-up: {alert['follow_up']}")
        if not alerts:
            self.alerts.addItem("No fictional preview alerts match these filters.")

    def _update_recent_updates(self, records):
        self.updates.clear()
        if not self.portal.preview:
            self.updates.addItem("Update dates are not supplied by the current academic data contract.")
            return
        dated = sorted((record for record in records if record.get("update_date")),
                       key=lambda record: record["update_date"], reverse=True)
        for record in dated[:5]:
            self.updates.addItem(
                f"{record['update_date']} · {record['name']} ({record['student_id']}) · "
                f"{record['course_code']} · {record['result']} · preview only")
        if not dated:
            self.updates.addItem("No fictional preview updates match these filters.")

    def _update_chart(self, records):
        while self.chart.count():
            item = self.chart.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        marks = []
        by_semester = defaultdict(list)
        by_programme = defaultdict(list)
        by_course = defaultdict(list)
        credit_totals = defaultdict(lambda: [0, 0])
        for record in records:
            text = record.get("result", "")
            marker = "Published assessment:" if "Published assessment:" in text else "Preview mark:" if "Preview mark:" in text else None
            if marker:
                try:
                    value = int(float(text.split(marker, 1)[1].split("%", 1)[0].strip()))
                except (TypeError, ValueError):
                    continue
                label = f"{record['student_id']} · {record['course_code']} · {record['semester']}"
                marks.append((label, max(0, min(100, value))))
                by_semester[f"{record['academic_year']} · {record['semester']}"].append(value)
                by_programme[record["programme"]].append(value)
                by_course[f"{record['course_code']} · {record['course']}"].append(value)
            registered = record.get("registered_credits")
            earned = record.get("earned_credits")
            if isinstance(registered, (int, float)) and isinstance(earned, (int, float)):
                credit_totals[record["student_id"]][0] += registered
                credit_totals[record["student_id"]][1] += earned
        self.chart_title.setText("Performance and credit summaries")
        self.chart.setSpacing(4)
        if not marks:
            label = QLabel("No published assessment percentages are available for a performance chart.")
            label.setObjectName("panelDescription"); self.chart.addWidget(label)
        else:
            if self.portal.preview:
                for title, groups in (("Performance by semester", by_semester),
                                      ("Performance by programme", by_programme),
                                      ("Performance by course", by_course)):
                    heading = QLabel(f"{title} · illustrative preview averages")
                    heading.setObjectName("panelDescription"); self.chart.addWidget(heading)
                    for group, values in sorted(groups.items()):
                        average = round(sum(values) / len(values))
                        row = QHBoxLayout(); label = QLabel(group); label.setMinimumWidth(220)
                        label.setObjectName("panelDescription")
                        bar = QProgressBar(); bar.setRange(0, 100); bar.setValue(average)
                        bar.setFormat(f"{average}% · preview only")
                        row.addWidget(label, 2); row.addWidget(bar, 3); self.chart.addLayout(row)
            else:
                label = QLabel(
                    "Published assessment marks only; they are not semester averages, "
                    "semester GPA or final course grades.")
                label.setObjectName("panelDescription"); self.chart.addWidget(label)
                for label_text, value in marks[:10]:
                    row = QHBoxLayout(); label = QLabel(label_text); label.setObjectName("panelDescription")
                    label.setMinimumWidth(220); bar = QProgressBar(); bar.setRange(0, 100)
                    bar.setValue(value); bar.setFormat(f"{value}% · published mark")
                    row.addWidget(label, 2); row.addWidget(bar, 3); self.chart.addLayout(row)
        heading = QLabel("Credit completion")
        heading.setObjectName("panelDescription"); self.chart.addWidget(heading)
        if not credit_totals:
            label = QLabel("No credit totals for this selection. Approved credit summaries are available to authorised accounts.")
            label.setObjectName("panelDescription"); self.chart.addWidget(label)
        else:
            for student_id, (registered, earned) in sorted(credit_totals.items()):
                row = QHBoxLayout(); label = QLabel(student_id); label.setObjectName("panelDescription")
                bar = QProgressBar(); bar.setRange(0, max(1, registered)); bar.setValue(min(earned, registered))
                bar.setFormat(f"{earned} earned / {registered} registered · preview")
                row.addWidget(label, 1); row.addWidget(bar, 3); self.chart.addLayout(row)
        grades = QLabel("Official grade distribution: unavailable; no grading scale is inferred.")
        grades.setObjectName("panelDescription"); self.chart.addWidget(grades)


def open_academic_progress(parent, portal):
    window = AcademicProgressWindow(parent, portal)
    window.exec()
