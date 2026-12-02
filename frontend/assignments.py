"""Assignment management UI with fictional, session-only preview records."""
from datetime import date, datetime, timedelta
from pathlib import Path
import shutil
import tempfile
import weakref

from PyQt6.QtCore import QDate, Qt, QUrl
from PyQt6.QtGui import QColor, QDesktopServices
from PyQt6.QtWidgets import (
    QComboBox, QDateEdit, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMessageBox,
    QCheckBox, QInputDialog, QPushButton, QSpinBox, QTabWidget, QTableWidget, QTableWidgetItem, QTextEdit,
    QVBoxLayout, QWidget,
)


CATEGORIES = ("Coursework", "Quiz", "Project", "Laboratory", "Essay")
STATUSES = ("Draft", "Published", "Closed", "Archived")


def split_term(value):
    semester, separator, year = str(value or "").partition(" / ")
    return (year, semester) if separator else ("Preview Academic Year", semester or "Preview Semester")


class PreviewAssignments:
    """Fictional assignments and local-only attachments for one preview session."""
    def __init__(self, portal):
        self.temp = tempfile.TemporaryDirectory(prefix="uslp-assignment-preview-")
        weakref.finalize(portal, self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.rows = {}
        self.next_id = 1
        courses = list(portal.courses.values())
        course = courses[0] if courses else None
        terms = portal.lookups.get("semesters", [])
        year, semester = split_term(terms[0].get("name") if terms else "Preview Semester")
        course_id = course.id if course else None
        course_code = course.code if course else "DEMO101"
        course_title = course.title if course else "Sample Course"
        self.assigned_course_ids = {course_id} if course_id is not None else set()
        self.assigned_course_codes = {course_code} if course_id is not None else set()
        sample = self.root / "sample-assignment-instructions.txt"
        sample.write_text("Fictional assignment attachment for USLP preview testing.\n", encoding="utf-8")
        self.add(dict(title="Course Concepts Reflection", description="Explain the key concepts introduced in the first topic.",
                      instructions="Submit a short, structured response. Cite any sources you use.",
                      course_id=course_id, course_code=course_code, course_title=course_title,
                      academic_year=year, semester=semester, lecturer="Sample Lecturer",
                      category="Coursework", issue_date=(date.today()-timedelta(days=2)).isoformat(),
                      deadline=(date.today()+timedelta(days=5)).isoformat(), max_marks=20,
                      submission_format="PDF or DOCX", allowed_types=".pdf, .docx", max_size_mb=10,
                      attachments=[str(sample)], status="Published"))
        self.add(dict(title="Practice Quiz", description="A draft item visible only in lecturer preview.",
                      instructions="Preview instructions only.", course_id=course_id,
                      course_code=course_code, course_title=course_title,
                      academic_year=year, semester=semester,
                      lecturer="Sample Lecturer", category="Quiz", issue_date=date.today().isoformat(),
                      deadline=(date.today()+timedelta(days=10)).isoformat(), max_marks=10,
                      submission_format="Online response", allowed_types="Text", max_size_mb=1,
                      attachments=[], status="Draft"))

    def add(self, values):
        row = dict(values)
        row.setdefault("allow_resubmissions", True)
        row.setdefault("allow_multiple_files", True)
        row.setdefault("max_submission_files", 3 if row["allow_multiple_files"] else 1)
        row["id"] = self.next_id
        row["created_at"] = datetime.now().isoformat(timespec="seconds")
        row["archived"] = row.get("status") == "Archived"
        self.rows[self.next_id] = row
        self.next_id += 1
        return row

    def copy_files(self, paths):
        copied = []
        for path in paths:
            src = Path(path)
            try:
                if src.resolve().is_relative_to(self.root.resolve()):
                    copied.append(str(src))
                    continue
            except OSError:
                pass
            target = self.root / f"attachment-{self.next_id}-{len(copied)+1}{src.suffix.lower()}"
            shutil.copyfile(src, target)
            copied.append(str(target))
        return copied


class AssignmentForm(QDialog):
    def __init__(self, parent, courses, semesters, current=None):
        super().__init__(parent)
        self.setWindowTitle("Edit preview assignment" if current else "Create preview assignment")
        self.current = current
        self.paths = list((current or {}).get("attachments", []))
        layout = QFormLayout(self)
        self.title = QLineEdit((current or {}).get("title", "")); self.title.setMaxLength(180)
        self.description = QTextEdit((current or {}).get("description", "")); self.description.setMaximumHeight(85)
        self.instructions = QTextEdit((current or {}).get("instructions", "")); self.instructions.setMinimumHeight(100)
        self.course = QComboBox()
        for item in courses: self.course.addItem(f"{item.code} · {item.title}", item.id)
        if current: self.course.setCurrentIndex(max(0, self.course.findData(current.get("course_id"))))
        self.semester = QComboBox()
        for item in semesters: self.semester.addItem(item.get("name", "Semester"), item.get("name"))
        if not semesters: self.semester.addItem("Preview Semester", "Preview Semester")
        if current: self.semester.setCurrentIndex(max(0, self.semester.findData(current.get("semester"))))
        self.category = QComboBox(); self.category.addItems(CATEGORIES)
        if current: self.category.setCurrentText(current.get("category", CATEGORIES[0]))
        self.issue = QDateEdit(); self.issue.setCalendarPopup(True); self.issue.setDisplayFormat("yyyy-MM-dd")
        self.deadline = QDateEdit(); self.deadline.setCalendarPopup(True); self.deadline.setDisplayFormat("yyyy-MM-dd")
        self.issue.setDate(QDate.fromString((current or {}).get("issue_date", date.today().isoformat()), "yyyy-MM-dd"))
        self.deadline.setDate(QDate.fromString((current or {}).get("deadline", (date.today()+timedelta(days=7)).isoformat()), "yyyy-MM-dd"))
        self.marks = QSpinBox(); self.marks.setRange(1, 10000); self.marks.setValue(int((current or {}).get("max_marks", 100)))
        self.format = QLineEdit((current or {}).get("submission_format", "PDF document"))
        self.allowed = QLineEdit((current or {}).get("allowed_types", ".pdf, .docx"))
        self.max_size = QSpinBox(); self.max_size.setRange(1, 1000); self.max_size.setSuffix(" MB")
        self.max_size.setValue(int((current or {}).get("max_size_mb", 10)))
        self.allow_resubmissions = QCheckBox("Allow resubmission in preview")
        self.allow_resubmissions.setChecked((current or {}).get("allow_resubmissions", True))
        self.allow_multiple = QCheckBox("Allow multiple files per attempt")
        self.allow_multiple.setChecked((current or {}).get("allow_multiple_files", True))
        self.max_files = QSpinBox(); self.max_files.setRange(1, 20)
        self.max_files.setValue(int((current or {}).get("max_submission_files", 3)))
        self.files = QListWidget(); self._refresh_files()
        pick = QPushButton("Add attachments…"); pick.clicked.connect(self.choose_files)
        remove = QPushButton("Remove selected"); remove.clicked.connect(self.remove_file)
        file_controls = QHBoxLayout(); file_controls.addWidget(pick); file_controls.addWidget(remove)
        layout.addRow("Assignment title", self.title)
        layout.addRow("Short description", self.description)
        layout.addRow("Instructions", self.instructions)
        layout.addRow("Course", self.course)
        layout.addRow("Academic year / semester", self.semester)
        layout.addRow("Category", self.category)
        layout.addRow("Issue date", self.issue)
        layout.addRow("Submission deadline", self.deadline)
        layout.addRow("Maximum marks", self.marks)
        layout.addRow("Submission format", self.format)
        layout.addRow("Allowed file types", self.allowed)
        layout.addRow("Maximum attachment size", self.max_size)
        layout.addRow("Resubmissions", self.allow_resubmissions)
        layout.addRow("Multiple files", self.allow_multiple)
        layout.addRow("Maximum files per attempt", self.max_files)
        layout.addRow("Selected attachments", self.files)
        layout.addRow(file_controls)
        hint = QLabel("Preview only · attachments and assignment changes stay in this temporary local session.")
        hint.setWordWrap(True); hint.setObjectName("panelDescription"); layout.addRow(hint)
        actions = QHBoxLayout()
        self.save_draft = QPushButton("Save draft")
        self.publish = QPushButton("Publish preview assignment")
        self.cancel = QPushButton("Cancel")
        self.save_draft.clicked.connect(lambda: self.submit(1))
        self.publish.clicked.connect(lambda: self.submit(2))
        self.cancel.clicked.connect(self.reject)
        actions.addWidget(self.save_draft); actions.addWidget(self.publish); actions.addWidget(self.cancel)
        layout.addRow(actions)

    def _refresh_files(self):
        self.files.clear()
        for path in self.paths:
            p = Path(path)
            try: size = p.stat().st_size
            except OSError: size = 0
            self.files.addItem(f"{p.name} · {p.suffix.upper().lstrip('.')} · {size:,} bytes")

    def choose_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Choose assignment attachments", "",
                                                "Documents (*.pdf *.doc *.docx *.ppt *.pptx *.txt);;All files (*)")
        for path in paths:
            p = Path(path)
            try:
                permitted = {part.strip().casefold() for part in self.allowed.text().split(",") if part.strip()}
                if p.suffix.lower() not in permitted:
                    raise ValueError(f"{p.name} does not match allowed types ({self.allowed.text()}).")
                if p.stat().st_size == 0:
                    raise ValueError(f"The selected file is empty: {p.name}")
                if p.stat().st_size > self.max_size.value() * 1024 * 1024:
                    raise ValueError(f"The file exceeds the selected {self.max_size.value()} MB limit: {p.name}")
            except (OSError, ValueError) as error:
                QMessageBox.warning(self, "Assignment attachment", str(error))
                continue
            self.paths.append(path)
        self._refresh_files()

    def remove_file(self):
        row = self.files.currentRow()
        if row >= 0:
            self.paths.pop(row); self._refresh_files()

    def submit(self, result):
        _, error = self.values()
        if error:
            QMessageBox.warning(self, "Assignment details", error)
            return
        self.done(result)

    def values(self):
        title = self.title.text().strip()
        if not title: return None, "Enter an assignment title."
        if not self.description.toPlainText().strip(): return None, "Enter a short assignment description."
        if not self.instructions.toPlainText().strip(): return None, "Enter assignment instructions."
        if self.course.currentData() is None: return None, "Select a course."
        if self.deadline.date() < self.issue.date(): return None, "The deadline cannot be earlier than the issue date."
        course = next((c for c in self.parent().portal.courses.values() if c.id == self.course.currentData()), None)
        if course is None: return None, "The selected course is unavailable."
        return dict(title=title, description=self.description.toPlainText().strip(),
                    instructions=self.instructions.toPlainText().strip(), course_id=course.id,
                    course_code=course.code, course_title=course.title,
                    academic_year=split_term(self.semester.currentData())[0],
                    semester=split_term(self.semester.currentData())[1],
                    category=self.category.currentText(), issue_date=self.issue.date().toString("yyyy-MM-dd"),
                    deadline=self.deadline.date().toString("yyyy-MM-dd"), max_marks=self.marks.value(),
                    submission_format=self.format.text().strip(), allowed_types=self.allowed.text().strip(),
                    max_size_mb=self.max_size.value(), allow_resubmissions=self.allow_resubmissions.isChecked(),
                    allow_multiple_files=self.allow_multiple.isChecked(),
                    max_submission_files=self.max_files.value() if self.allow_multiple.isChecked() else 1,
                    attachments=list(self.paths)), None


class AssignmentWindow(QDialog):
    def __init__(self, parent, portal):
        super().__init__(parent)
        self.portal = portal
        self.preview = bool(portal.preview)
        self.setWindowTitle("Assignment Management")
        self.resize(1080, 700)
        self.store = None
        if self.preview:
            self.store = getattr(portal, "preview_assignments", None)
            if self.store is None:
                self.store = PreviewAssignments(portal)
                portal.preview_assignments = self.store
        roles = portal.user.get("roles", [])
        self.role = "student" if "Student" in roles and "Lecturer" not in roles else "lecturer"
        root = QVBoxLayout(self)
        header = QHBoxLayout()
        heading = QLabel("Assignment Management"); heading.setObjectName("welcomeHeading")
        header.addWidget(heading); header.addStretch()
        self.mode = QLabel("PREVIEW MODE · fictional assignments · local only" if self.preview else "LIVE MODE · assignment service unavailable")
        self.mode.setObjectName("noticeSummary"); header.addWidget(self.mode); root.addLayout(header)
        self.role_picker = QComboBox(); self.role_picker.addItem("Lecturer view", "lecturer"); self.role_picker.addItem("Student view", "student")
        self.role_picker.setCurrentIndex(0 if self.role == "lecturer" else 1)
        self.role_picker.setEnabled(self.preview); self.role_picker.currentIndexChanged.connect(self.role_changed)
        root.addWidget(self.role_picker, alignment=Qt.AlignmentFlag.AlignRight)
        if not self.preview:
            note = QLabel("No confirmed assignment-management API exists in this project. The live view is empty; creation, publishing and attachments are disabled.")
            note.setObjectName("panelDescription"); note.setWordWrap(True); root.addWidget(note)
        filters = QHBoxLayout()
        self.search = QLineEdit(); self.search.setPlaceholderText("Search assignment title or course")
        self.search.setClearButtonEnabled(True); self.search.textChanged.connect(self.refresh)
        self.course_filter = QComboBox(); self.course_filter.currentIndexChanged.connect(self.refresh)
        self.section = QComboBox()
        for label, key in (("All assignments", "all"), ("Upcoming assignments", "upcoming"),
                           ("Recently published", "recent"), ("Closed assignments", "closed")):
            self.section.addItem(label, key)
        self.section.currentIndexChanged.connect(self.refresh)
        filters.addWidget(self.search, 2); filters.addWidget(self.course_filter, 1); filters.addWidget(self.section, 1)
        root.addLayout(filters)
        self.tabs = QTabWidget(); root.addWidget(self.tabs, 1)
        self.dashboard = self._dashboard_tab(); self.tabs.addTab(self.dashboard, "Overview")
        self.table = QTableWidget(0, 7); self.table.setHorizontalHeaderLabels(["Title", "Course", "Semester", "Category", "Issue date", "Deadline", "Status"])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers); self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setStretchLastSection(True); self.table.doubleClicked.connect(self.details)
        listing = QWidget(); list_layout = QVBoxLayout(listing); list_layout.addWidget(self.table)
        self.empty = QLabel("No assignments match these filters."); self.empty.setObjectName("emptyState"); self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        list_layout.addWidget(self.empty); self.tabs.addTab(listing, "Assignment directory")
        buttons = QHBoxLayout()
        self.add_btn = QPushButton("Create assignment"); self.add_btn.clicked.connect(self.create)
        self.edit_btn = QPushButton("Edit assignment"); self.edit_btn.clicked.connect(self.edit)
        self.publish_btn = QPushButton("Publish draft"); self.publish_btn.clicked.connect(self.publish)
        self.close_btn = QPushButton("Close assignment"); self.close_btn.clicked.connect(lambda: self.change_status("Closed"))
        self.archive_btn = QPushButton("Archive"); self.archive_btn.clicked.connect(lambda: self.change_status("Archived"))
        self.details_btn = QPushButton("View details"); self.details_btn.clicked.connect(self.details)
        self.attachment_btn = QPushButton("Open attachment"); self.attachment_btn.clicked.connect(self.open_attachment)
        for btn in (self.add_btn, self.edit_btn, self.publish_btn, self.close_btn, self.archive_btn, self.details_btn, self.attachment_btn): buttons.addWidget(btn)
        root.addLayout(buttons)
        if not self.preview:
            for widget in (self.course_filter, self.section, self.add_btn, self.edit_btn, self.publish_btn,
                           self.close_btn, self.archive_btn, self.details_btn, self.attachment_btn): widget.setEnabled(False)
        self.role_changed()

    def _dashboard_tab(self):
        page = QWidget(); layout = QVBoxLayout(page); grid = QGridLayout()
        self.stats = {}
        for col, key in enumerate(("total", "published", "draft", "closed")):
            card = QWidget(); card.setObjectName("panelCard"); box = QVBoxLayout(card)
            caption = QLabel({"total":"Total assignments", "published":"Published", "draft":"Drafts", "closed":"Closed"}[key]); caption.setObjectName("cardTitle")
            value = QLabel("Unavailable" if not self.preview else "0"); value.setObjectName("cardValue")
            box.addWidget(caption); box.addWidget(value); grid.addWidget(card, 0, col); self.stats[key] = value
        layout.addLayout(grid)
        layout.addWidget(QLabel("Upcoming deadlines"))
        self.upcoming = QTableWidget(0, 4); self.upcoming.setHorizontalHeaderLabels(["Assignment", "Course", "Deadline", "Status"])
        self.upcoming.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers); self.upcoming.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.upcoming, 1)
        layout.addWidget(QLabel("Recently created"))
        self.recent = QTableWidget(0, 3); self.recent.setHorizontalHeaderLabels(["Assignment", "Course", "Created"])
        self.recent.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers); self.recent.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.recent, 1)
        self.by_course = QLabel(); self.by_course.setWordWrap(True); layout.addWidget(self.by_course)
        return page

    def role_changed(self, *_):
        self.role = self.role_picker.currentData() or self.role
        is_lecturer = self.role == "lecturer"
        self.course_filter.blockSignals(True)
        self.course_filter.clear()
        self.course_filter.addItem("All courses", None)
        permitted_codes = None
        if self.role == "student":
            permitted_codes = {e.course_code for e in self.portal.enrollments.values()
                              if e.status.casefold() in {"enrolled", "active", "completed"}}
        elif self.store:
            permitted_codes = self.store.assigned_course_codes
        for course in self.portal.courses.values():
            if permitted_codes is None or course.code in permitted_codes:
                self.course_filter.addItem(f"{course.code} · {course.title}", course.id)
        self.course_filter.blockSignals(False)
        for button in (self.add_btn, self.edit_btn, self.publish_btn, self.close_btn, self.archive_btn):
            button.setVisible(is_lecturer)
        self.refresh()

    def visible_rows(self):
        if not self.preview or not self.store: return []
        rows = list(self.store.rows.values())
        if self.role == "student":
            enrolled = {e.course_code for e in self.portal.enrollments.values()
                        if e.status.casefold() in {"enrolled", "active", "completed"}}
            rows = [row for row in rows if row["course_code"] in enrolled and row["status"] in {"Published", "Closed"}]
        return rows

    def filtered_rows(self):
        rows = self.visible_rows(); query = self.search.text().strip().casefold()
        course = self.course_filter.currentData(); section = self.section.currentData()
        today = date.today().isoformat()
        if course is not None: rows = [r for r in rows if r["course_id"] == course]
        if query: rows = [r for r in rows if query in f"{r['title']} {r['course_code']} {r['course_title']} {r['description']}".casefold()]
        if section == "upcoming": rows = [r for r in rows if r["status"] == "Published" and r["deadline"] >= today]
        elif section == "recent": rows = [r for r in rows if r["status"] == "Published" and r["issue_date"] >= (date.today()-timedelta(days=14)).isoformat()]
        elif section == "closed": rows = [r for r in rows if r["status"] == "Closed"]
        return sorted(rows, key=lambda r: (r["deadline"], r["id"]))

    def refresh(self, *_):
        if not hasattr(self, "table"): return
        previous = self.selected()
        previous_id = previous["id"] if previous else None
        rows = self.filtered_rows(); self.table.setRowCount(len(rows))
        for i, item in enumerate(rows):
            values = [item["title"], f"{item['course_code']} · {item['course_title']}", item["semester"], item["category"], item["issue_date"], item["deadline"], item["status"]]
            for c, value in enumerate(values):
                cell = QTableWidgetItem(str(value)); cell.setData(Qt.ItemDataRole.UserRole, item["id"])
                if c == 5 and item["deadline"] < date.today().isoformat() and item["status"] == "Published":
                    cell.setForeground(QColor("#A93232"))
                self.table.setItem(i, c, cell)
        if previous_id is not None:
            for i, item in enumerate(rows):
                if item["id"] == previous_id:
                    self.table.selectRow(i)
                    break
        self.empty.setVisible(not rows)
        if self.preview:
            all_rows = self.visible_rows()
            for key, status in (("total", None), ("published", "Published"), ("draft", "Draft"), ("closed", "Closed")):
                self.stats[key].setText(str(len(all_rows) if status is None else sum(r["status"] == status for r in all_rows)))
            upcoming = [r for r in all_rows if r["status"] == "Published" and r["deadline"] >= date.today().isoformat()]
            self.upcoming.setRowCount(min(5, len(upcoming)))
            for i, row in enumerate(upcoming[:5]):
                for c, val in enumerate((row["title"], row["course_code"], row["deadline"], row["status"])): self.upcoming.setItem(i, c, QTableWidgetItem(val))
            recent = sorted(all_rows, key=lambda r: (r["created_at"], r["id"]), reverse=True)[:5]
            self.recent.setRowCount(len(recent))
            for i, row in enumerate(recent):
                for c, val in enumerate((row["title"], row["course_code"], row["created_at"].replace("T", " "))):
                    self.recent.setItem(i, c, QTableWidgetItem(val))
            counts = {}
            for row in all_rows: counts[row["course_code"]] = counts.get(row["course_code"], 0) + 1
            self.by_course.setText("Preview assignments by course: " + (" · ".join(f"{k}: {v}" for k,v in counts.items()) or "None"))
        else:
            self.by_course.setText("Assignment totals are unavailable until the backend API exists.")
        selected = self.selected()
        self.details_btn.setEnabled(self.preview and bool(selected))
        self.attachment_btn.setEnabled(self.preview and bool(selected and selected["attachments"]))
        self.edit_btn.setEnabled(self.preview and self.role == "lecturer" and bool(selected) and selected["status"] in {"Draft", "Published"})
        self.publish_btn.setEnabled(self.preview and self.role == "lecturer" and bool(selected) and selected["status"] == "Draft")
        self.close_btn.setEnabled(self.preview and self.role == "lecturer" and bool(selected) and selected["status"] == "Published")
        self.archive_btn.setEnabled(self.preview and self.role == "lecturer" and bool(selected) and selected["status"] != "Archived")

    def selected(self):
        row = self.table.currentRow()
        if row < 0 or not self.store: return None
        try: return self.store.rows.get(int(self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)))
        except (TypeError, ValueError): return None

    def _form_values(self, current=None):
        form = AssignmentForm(self, self.available_courses(), self.portal.lookups.get("semesters", []), current)
        result = form.exec()
        if result not in (1, 2): return None
        values, error = form.values()
        if error:
            QMessageBox.warning(self, "Assignment details", error); return None
        if current is None and result == 1: values["status"] = "Draft"
        elif current is None and result == 2: values["status"] = "Published"
        else: values["status"] = current["status"]
        if form.paths:
            try: values["attachments"] = self.store.copy_files(form.paths)
            except OSError as error: QMessageBox.warning(self, "Attachments", f"Preview files could not be copied: {error}"); return None
        return values

    def available_courses(self):
        if self.role != "lecturer" or not self.store:
            return []
        allowed = self.store.assigned_course_ids
        return [course for course in self.portal.courses.values() if course.id in allowed]

    def create(self):
        values = self._form_values()
        if values is not None: self.store.add(values); self.refresh()

    def edit(self):
        current = self.selected()
        if current is None: return
        values = self._form_values(current)
        if values is not None: current.update(values); self.refresh()

    def publish(self):
        row = self.selected()
        if row: row["status"] = "Published"; self.refresh()

    def change_status(self, status):
        row = self.selected()
        if row: row["status"] = status; row["archived"] = status == "Archived"; self.refresh()

    def details(self, *_):
        row = self.selected()
        if row is None: QMessageBox.information(self, "Assignment", "Select an assignment first."); return
        attachment_lines = []
        for path in row["attachments"]:
            file = Path(path)
            try: size = f"{file.stat().st_size:,} bytes"
            except OSError: size = "Unavailable"
            attachment_lines.append(f"{file.name} · {file.suffix.upper().lstrip('.')} · {size}")
        attachments = "\n".join(attachment_lines) or "No attachments"
        message = (f"{row['title']} · {row['status']}\n{row['course_code']} · {row['course_title']}\n"
                   f"{row['academic_year']} · {row['semester']} · {row['category']}\n\n{row['description']}\n\n"
                   f"Instructions\n{row['instructions']}\n\nLecturer: {row['lecturer']}\nIssue date: {row['issue_date']}\n"
                   f"Deadline: {row['deadline']}\nMaximum marks: {row['max_marks']}\n"
                   f"Submission format: {row['submission_format']}\nAllowed types: {row['allowed_types']} · Max {row['max_size_mb']} MB\n"
                   f"Attachments\n{attachments}\n\nPreview assignment · not published to the university server")
        QMessageBox.information(self, "Assignment details", message)

    def open_attachment(self):
        row = self.selected()
        if row is None or not row["attachments"]: QMessageBox.information(self, "Assignment attachment", "No attachment is available."); return
        names = [Path(path).name for path in row["attachments"]]
        chosen, ok = QInputDialog.getItem(self, "Assignment attachment", "Open local preview attachment", names, 0, False)
        if ok and chosen:
            path = next(path for path in row["attachments"] if Path(path).name == chosen)
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

