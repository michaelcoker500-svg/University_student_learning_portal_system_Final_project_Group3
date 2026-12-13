"""Timetable management UI with fictional, process-local preview schedules."""
from datetime import date, datetime, time, timedelta

from PyQt6.QtCore import QDate, QTime, Qt
from PyQt6.QtGui import QTextDocument
from PyQt6.QtPrintSupport import QPrinter
from PyQt6.QtWidgets import (
    QComboBox, QDateEdit, QDialog, QFormLayout, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QPushButton, QTableWidget,
    QTableWidgetItem, QTimeEdit, QVBoxLayout,
)


DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday")
STATUSES = ("Scheduled", "Cancelled", "Rescheduled")
TIME_FORMAT = "HH:mm"


def as_time(value):
    return datetime.strptime(str(value), "%H:%M").time()


def overlaps(a, b):
    return a["day"] == b["day"] and as_time(a["start"]) < as_time(b["end"]) and as_time(b["start"]) < as_time(a["end"])


def validate_entry(values, rows, ignore_id=None):
    required = ("course", "course_code", "lecturer", "room", "programme", "academic_year", "semester", "day", "start", "end")
    if any(not str(values.get(key, "")).strip() for key in required):
        return "Complete all required timetable fields."
    if values["day"] not in DAYS:
        return "Choose a valid teaching day."
    try:
        start, end = as_time(values["start"]), as_time(values["end"])
    except (ValueError, TypeError):
        return "Enter valid times in 24-hour format (HH:mm)."
    if end <= start:
        return "The end time must be later than the start time."
    for row in rows:
        if row["id"] == ignore_id or row.get("status") == "Cancelled" or not overlaps(values, row):
            continue
        if row["lecturer"].casefold() == values["lecturer"].casefold():
            return f"Lecturer conflict: {row['lecturer']} already has {row['course_code']} at {row['start']}–{row['end']}."
        if row["room"].casefold() == values["room"].casefold():
            return f"Room conflict: {row['room']} is already allocated to {row['course_code']} at {row['start']}–{row['end']}."
        if row["course_code"].casefold() == values["course_code"].casefold():
            return f"Course conflict: {row['course_code']} already has a class at {row['start']}–{row['end']}."
    return ""


class PreviewTimetableStore:
    """Fictional schedules held only for the current GUI preview session."""
    def __init__(self, portal):
        self.rows = []
        self.next_id = 1
        courses = list(portal.courses.values())
        course = courses[0] if courses else None
        term = portal.lookups.get("semesters", [])
        semester = term[0].get("name", "Preview Semester") if term else "Preview Semester"
        year, _, semester_name = semester.partition(" / ")
        year = year or "Preview Academic Year"
        default = {
            "course_id": course.id if course else None,
            "course": course.title if course else "Introduction to Computing",
            "course_code": course.code if course else "DEMO101",
            "academic_year": year, "semester": semester_name or semester,
            "programme": "Practice Programme", "status": "Scheduled", "notes": "Fictional timetable preview.",
        }
        seeds = [
            ("Monday", "09:00", "10:00", "Sample Lecturer", "Room A1"),
            ("Tuesday", "10:00", "11:30", "Sample Lecturer", "Room B2"),
            ("Wednesday", "13:00", "14:00", "Practice Lecturer", "Lab 1"),
            ("Thursday", "09:00", "10:30", "Practice Lecturer", "Room A1"),
            ("Friday", "14:00", "15:00", "Sample Lecturer", "Room C3"),
        ]
        for index, (day, start, end, lecturer, room) in enumerate(seeds):
            row = dict(default)
            if index > 0:
                row.update(course_id=None, course=f"Preview Course {index + 1}", course_code=f"DEMO10{index + 1}")
            row.update(day=day, start=start, end=end, lecturer=lecturer, room=room)
            self.add(row)

    def add(self, values):
        problem = validate_entry(values, self.rows, values.get("id"))
        if problem:
            raise ValueError(problem)
        row = dict(values)
        row["id"] = self.next_id
        self.next_id += 1
        self.rows.append(row)
        return row

    def update(self, record_id, values):
        current = next((row for row in self.rows if row["id"] == record_id), None)
        if current is None:
            raise ValueError("That preview timetable entry no longer exists.")
        problem = validate_entry(values, self.rows, record_id)
        if problem:
            raise ValueError(problem)
        current.update(values)
        return current


class TimetableEntryDialog(QDialog):
    def __init__(self, parent, courses, semesters, programmes, current=None):
        super().__init__(parent)
        self.setWindowTitle("Edit preview class" if current else "Add preview class")
        self.current = current or {}
        form = QFormLayout(self)
        self.course = QComboBox()
        for course in courses:
            self.course.addItem(f"{course.code} · {course.title}", (course.id, course.code, course.title))
        if current and self.course.findData((current.get("course_id"), current.get("course_code"), current.get("course"))) < 0:
            self.course.addItem(f"{current.get('course_code')} · {current.get('course')} (preview)",
                                (current.get("course_id"), current.get("course_code"), current.get("course")))
        self.lecturer = QLineEdit(self.current.get("lecturer", ""))
        self.room = QLineEdit(self.current.get("room", ""))
        self.programme = QComboBox()
        self.programme.addItems(programmes or ["Practice Programme"])
        self.year = QLineEdit(self.current.get("academic_year", "Preview Academic Year"))
        self.semester = QComboBox()
        self.semester.addItems(semesters or ["Preview Semester"])
        self.day = QComboBox(); self.day.addItems(DAYS)
        self.start = QTimeEdit(); self.start.setDisplayFormat(TIME_FORMAT); self.start.setTime(QTime.fromString(self.current.get("start", "09:00"), TIME_FORMAT))
        self.end = QTimeEdit(); self.end.setDisplayFormat(TIME_FORMAT); self.end.setTime(QTime.fromString(self.current.get("end", "10:00"), TIME_FORMAT))
        self.status = QComboBox(); self.status.addItems(STATUSES)
        self.notes = QLineEdit(self.current.get("notes", ""))
        if self.current:
            wanted = (self.current.get("course_id"), self.current.get("course_code"), self.current.get("course"))
            idx = self.course.findData(wanted)
            if idx >= 0: self.course.setCurrentIndex(idx)
            self.day.setCurrentText(self.current.get("day", DAYS[0]))
            self.programme.setCurrentText(self.current.get("programme", self.programme.currentText()))
            self.semester.setCurrentText(self.current.get("semester", self.semester.currentText()))
            self.status.setCurrentText(self.current.get("status", "Scheduled"))
        for label, widget in (("Course", self.course), ("Lecturer", self.lecturer), ("Classroom / venue", self.room),
                              ("Programme", self.programme), ("Academic year", self.year), ("Semester", self.semester),
                              ("Teaching day", self.day), ("Start time", self.start), ("End time", self.end),
                              ("Class status", self.status), ("Notes", self.notes)):
            form.addRow(label, widget)
        hint = QLabel("Preview only · changes remain in this local session and are not sent to the university database.")
        hint.setWordWrap(True); hint.setObjectName("panelDescription"); form.addRow(hint)
        actions = QHBoxLayout()
        save = QPushButton("Save preview entry"); save.clicked.connect(self.accept)
        cancel = QPushButton("Cancel"); cancel.clicked.connect(self.reject)
        actions.addWidget(save); actions.addWidget(cancel); form.addRow(actions)

    def values(self):
        course = self.course.currentData()
        if course:
            course_id, course_code, course_title = course
        else:
            course_id, course_code, course_title = None, "DEMO101", "Introduction to Computing"
        return {"course_id": course_id, "course_code": course_code, "course": course_title,
                "lecturer": self.lecturer.text().strip(), "room": self.room.text().strip(),
                "programme": self.programme.currentText().strip(), "academic_year": self.year.text().strip(),
                "semester": self.semester.currentText().strip(), "day": self.day.currentText(),
                "start": self.start.time().toString(TIME_FORMAT), "end": self.end.time().toString(TIME_FORMAT),
                "status": self.status.currentText(), "notes": self.notes.text().strip()}


class TimetableDetailsDialog(QDialog):
    def __init__(self, parent, entry):
        super().__init__(parent)
        self.setWindowTitle("Timetable class details")
        layout = QVBoxLayout(self)
        title = QLabel(f"{entry['course']} · {entry['course_code']}"); title.setObjectName("pageHeading")
        layout.addWidget(title)
        for label, key in (("Lecturer", "lecturer"), ("Venue", "room"), ("Day", "day"),
                           ("Time", "start"), ("End", "end"), ("Programme", "programme"),
                           ("Academic year", "academic_year"), ("Semester", "semester"),
                           ("Status", "status"), ("Notes", "notes")):
            value = entry.get(key) or "Not provided"
            text = f"{value}–{entry.get('end')}" if key == "start" else str(value)
            line = QLabel(f"{label}: {text}"); line.setWordWrap(True); layout.addWidget(line)
        note = QLabel("Unofficial preview schedule."); note.setObjectName("panelDescription"); layout.addWidget(note)
        close = QPushButton("Close"); close.clicked.connect(self.accept); layout.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)


class TimetableWindow(QDialog):
    def __init__(self, parent, portal):
        super().__init__(parent)
        self.portal = portal
        self.preview = bool(portal.preview)
        self.user = dict(portal.user)
        self.roles = set(self.user.get("roles", []))
        self.staff = bool(self.user.get("staff"))
        self.can_manage = self.preview and self.staff and (
            bool(self.roles.intersection({"Administrator", "Academic Staff"}))
            or "manage_timetable" in portal.actions
        )
        self.store = None
        if self.preview:
            self.store = getattr(portal, "preview_timetable", None)
            if self.store is None:
                self.store = PreviewTimetableStore(portal)
                portal.preview_timetable = self.store
        self.setWindowTitle("Timetable Management")
        self.resize(1120, 780)
        root = QVBoxLayout(self); root.setSpacing(12)
        top = QHBoxLayout()
        heading = QLabel("Timetable Management"); heading.setObjectName("pageHeading"); top.addWidget(heading)
        top.addStretch()
        self.mode = QLabel("PREVIEW MODE · fictional schedules · changes are session-only" if self.preview else "TIMETABLE DATA UNAVAILABLE · backend integration pending")
        self.mode.setObjectName("panelDescription"); top.addWidget(self.mode)
        root.addLayout(top)
        self.role_note = QLabel(self._role_description()); self.role_note.setObjectName("panelDescription"); root.addWidget(self.role_note)

        stats = QGridLayout(); self.stat_labels = {}
        for i, (key, label) in enumerate((("classes", "Scheduled classes"), ("today", "Classes today"),
                                           ("upcoming", "Upcoming classes"), ("lecturers", "Lecturers assigned"),
                                           ("rooms", "Rooms in use"), ("changed", "Cancelled / rescheduled"))):
            card = QVBoxLayout(); value = QLabel("0" if self.preview else "Unavailable"); value.setObjectName("welcomeHeading")
            name = QLabel(label); name.setObjectName("cardTitle"); card.addWidget(value); card.addWidget(name)
            stats.addLayout(card, i // 3, i % 3); self.stat_labels[key] = value
        root.addLayout(stats)

        controls = QHBoxLayout()
        self.search = QLineEdit(); self.search.setPlaceholderText("Search course, lecturer, room or programme")
        self.course_filter = QComboBox(); self.course_filter.addItem("All courses", "")
        self.lecturer_filter = QComboBox(); self.lecturer_filter.addItem("All lecturers", "")
        self.room_filter = QComboBox(); self.room_filter.addItem("All rooms", "")
        self.programme_filter = QComboBox(); self.programme_filter.addItem("All programmes", "")
        self.year_filter = QComboBox(); self.year_filter.addItem("All years", "")
        self.day_filter = QComboBox(); self.day_filter.addItems(["All days", *DAYS])
        self.semester_filter = QComboBox(); self.semester_filter.addItem("All semesters", "")
        for widget in (self.search, self.course_filter, self.lecturer_filter, self.room_filter,
                       self.programme_filter, self.year_filter, self.day_filter, self.semester_filter): controls.addWidget(widget)
        root.addLayout(controls)
        controls2 = QHBoxLayout()
        self.date_picker = QDateEdit(QDate.currentDate()); self.date_picker.setCalendarPopup(True); self.date_picker.setDisplayFormat("ddd, dd MMM yyyy")
        self.selected_date_label = QLabel(); self.selected_date_label.setObjectName("panelDescription")
        self.previous = QPushButton("Previous week"); self.current = QPushButton("This week"); self.next = QPushButton("Next week")
        self.add_button = QPushButton("Add class"); self.edit_button = QPushButton("Edit selected"); self.details_button = QPushButton("View details")
        self.pdf_button = QPushButton("Export PDF"); self.reset_button = QPushButton("Reset filters")
        self.details_button.setProperty("variant", "secondary"); self.pdf_button.setProperty("variant", "secondary")
        self.reset_button.setProperty("variant", "secondary")
        for widget in (self.date_picker, self.selected_date_label, self.previous, self.current, self.next,
                       self.add_button, self.edit_button, self.details_button, self.pdf_button, self.reset_button): controls2.addWidget(widget)
        root.addLayout(controls2)

        self.tabs = QComboBox(); self.tabs.addItems(["Weekly view", "Daily view", "Schedule register"]); root.addWidget(self.tabs)
        self.weekly = QTableWidget(11, 6); self.weekly.setHorizontalHeaderLabels(["Time", *DAYS[:5]])
        self.weekly.verticalHeader().hide(); self.weekly.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.weekly.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectItems)
        self.weekly.setWordWrap(True); self.weekly.setMinimumHeight(300)
        self.daily = QTableWidget(0, 6); self.daily.setHorizontalHeaderLabels(["Time", "Course", "Lecturer", "Venue", "Status", "Indicator"])
        self.register = QTableWidget(0, 8); self.register.setHorizontalHeaderLabels(["Day", "Time", "Course", "Lecturer", "Venue", "Programme", "Semester", "Status"])
        self.tables = (self.weekly, self.daily, self.register)
        for table in self.tables:
            table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            table.setAlternatingRowColors(True)
        self.weekly.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectItems)
        root.addWidget(self.weekly)
        self.empty = QLabel(""); self.empty.setObjectName("panelDescription"); self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter); root.addWidget(self.empty)

        self.previous.clicked.connect(lambda: self._move_week(-7)); self.next.clicked.connect(lambda: self._move_week(7))
        self.current.clicked.connect(lambda: self.date_picker.setDate(QDate.currentDate()))
        self.date_picker.dateChanged.connect(self.refresh)
        self.tabs.currentIndexChanged.connect(self._show_view)
        self.search.textChanged.connect(self.refresh)
        for combo in (self.course_filter, self.lecturer_filter, self.room_filter, self.programme_filter,
                      self.year_filter, self.day_filter, self.semester_filter): combo.currentIndexChanged.connect(self.refresh)
        self.add_button.clicked.connect(self.add_entry); self.edit_button.clicked.connect(self.edit_selected)
        self.details_button.clicked.connect(self.view_selected); self.pdf_button.clicked.connect(self.export_pdf)
        self.reset_button.clicked.connect(self.reset_filters)
        for table in self.tables:
            table.cellDoubleClicked.connect(lambda *_args: self.view_selected())
        self._set_controls()
        self.refresh()

    def _role_description(self):
        if "Student" in self.roles:
            return "Student view · showing classes for your enrolled courses where the preview profile has an enrolment."
        if "Lecturer" in self.roles:
            return "Lecturer view · showing classes assigned to your lecturer profile."
        return "Academic overview · administrators and authorised academic staff can manage preview schedules."

    def _set_controls(self):
        self.add_button.setEnabled(self.can_manage)
        self.edit_button.setEnabled(self.can_manage)
        if not self.preview:
            self.add_button.setToolTip("Requires timetable API integration; nothing is saved from this screen.")
            self.edit_button.setToolTip("Requires timetable API integration; nothing is saved from this screen.")
            self.pdf_button.setEnabled(False)

    def _move_week(self, delta):
        self.date_picker.setDate(self.date_picker.date().addDays(delta))

    def _visible_rows(self):
        if not self.store:
            return []
        rows = list(self.store.rows)
        if "Student" in self.roles:
            student_number = self.user.get("student_number") or self.user.get("username")
            enrolled = {e.course_code for e in self.portal.enrollments.values()
                        if student_number and e.student_number == student_number}
            rows = [r for r in rows if r["course_code"] in enrolled]
        elif "Lecturer" in self.roles:
            name = self.user.get("name", "").casefold()
            rows = [r for r in rows if r["lecturer"].casefold() == name]
        query = self.search.text().strip().casefold()
        course = self.course_filter.currentData() or ""
        lecturer = self.lecturer_filter.currentData() or ""
        room = self.room_filter.currentData() or ""
        programme = self.programme_filter.currentData() or ""
        year = self.year_filter.currentData() or ""
        day = self.day_filter.currentText()
        semester = self.semester_filter.currentData() or ""
        return [r for r in rows if (not query or any(query in str(r.get(k, "")).casefold() for k in ("course", "course_code", "lecturer", "room", "programme")))
                and (not course or r["course_code"] == course) and (not lecturer or r["lecturer"] == lecturer)
                and (not room or r["room"] == room) and (not programme or r["programme"] == programme)
                and (not year or r["academic_year"] == year) and (day == "All days" or r["day"] == day)
                and (not semester or r["semester"] == semester)]

    def _refresh_filters(self):
        rows = self.store.rows if self.store else []
        for combo, values, default, display in (
            (self.course_filter, sorted({r["course_code"] for r in rows}), "All courses", str),
            (self.lecturer_filter, sorted({r["lecturer"] for r in rows}), "All lecturers", str),
            (self.room_filter, sorted({r["room"] for r in rows}), "All rooms", str),
            (self.programme_filter, sorted({r["programme"] for r in rows}), "All programmes", str),
            (self.year_filter, sorted({r["academic_year"] for r in rows}), "All years", str),
            (self.semester_filter, sorted({r["semester"] for r in rows}), "All semesters", str)):
            chosen = combo.currentData()
            combo.blockSignals(True); combo.clear(); combo.addItem(default, "")
            for value in values: combo.addItem(display(value), value)
            index = combo.findData(chosen)
            if index >= 0: combo.setCurrentIndex(index)
            combo.blockSignals(False)

    def refresh(self, *_):
        self._refresh_filters()
        rows = self._visible_rows()
        self._render_week(rows)
        self._render_day(rows)
        self._render_register(rows)
        self._update_stats(rows)
        self.empty.setText("No timetable records are available from the connected API. Timetable backend integration is pending." if not self.preview else ("No classes match these filters." if not rows else ""))
        self.empty.setVisible(not rows)

    def _update_stats(self, rows):
        if not self.preview:
            return
        day = datetime.now().strftime("%A")
        today = date.today()
        now = datetime.now().time()
        upcoming = sum(
            ((DAYS.index(r["day"]) - today.weekday()) % 7) > 0
            or (((DAYS.index(r["day"]) - today.weekday()) % 7) == 0 and as_time(r["start"]) > now)
            for r in rows if r["status"] != "Cancelled" and r["day"] in DAYS
        )
        active = [r for r in rows if r["status"] != "Cancelled"]
        values = {"classes": len(active), "today": sum(r["day"] == day for r in active),
                  "upcoming": upcoming,
                  "lecturers": len({r["lecturer"] for r in active}), "rooms": len({r["room"] for r in active}),
                  "changed": sum(r["status"] in {"Cancelled", "Rescheduled"} for r in rows)}
        for key, value in values.items(): self.stat_labels[key].setText(str(value))

    def _render_week(self, rows):
        monday = self.date_picker.date().toPyDate() - timedelta(days=self.date_picker.date().toPyDate().weekday())
        self.weekly.clearContents()
        self.weekly.setHorizontalHeaderLabels(["Time", *[f"{day}\n{(monday + timedelta(days=index)).strftime('%d %b')}" for index, day in enumerate(DAYS[:5])]])
        starts = [int(r["start"].split(":")[0]) for r in rows]
        ends = [int(r["end"].split(":")[0]) + bool(int(r["end"].split(":")[1])) for r in rows]
        first_hour = min([8, *starts])
        last_hour = max([19, *ends])
        self.weekly.setRowCount(max(1, last_hour - first_hour))
        for row, hour in enumerate(range(first_hour, last_hour)):
            self.weekly.setItem(row, 0, QTableWidgetItem(f"{hour:02d}:00"))
            self.weekly.setRowHeight(row, 58)
            for col, day in enumerate(DAYS[:5], start=1):
                matches = [r for r in rows if r["day"] == day and int(r["start"].split(":")[0]) == hour]
                if matches:
                    text = "\n\n".join(f"{r['course']}\n{r['course_code']} · {r['start']}–{r['end']}\n{r['lecturer']} · {r['room']}\n{r['status']}" for r in matches)
                    item = QTableWidgetItem(text); item.setData(Qt.ItemDataRole.UserRole, matches[0]["id"])
                    self.weekly.setItem(row, col, item)
                else: self.weekly.setItem(row, col, QTableWidgetItem(""))
        self.weekly.setToolTip(f"Week of {monday.strftime('%d %b %Y')} · recurring preview weekdays")
        self.weekly.resizeColumnsToContents()

    def _render_day(self, rows):
        date_value = self.date_picker.date().toPyDate()
        self.selected_date_label.setText(date_value.strftime("%A, %d %B %Y"))
        matches = sorted((r for r in rows if r["day"] == date_value.strftime("%A")), key=lambda r: r["start"])
        self.daily.setRowCount(len(matches))
        for i, r in enumerate(matches):
            indicator = ""
            if date_value == date.today() and r["status"] not in {"Cancelled", "Rescheduled"}:
                now = datetime.now().time()
                if as_time(r["start"]) <= now < as_time(r["end"]): indicator = "Current"
                elif as_time(r["start"]) > now: indicator = "Upcoming"
                else: indicator = "Completed"
            values = (f"{r['start']}–{r['end']}", f"{r['course_code']} · {r['course']}", r["lecturer"], r["room"], r["status"], indicator)
            for col, value in enumerate(values):
                item = QTableWidgetItem(value); item.setData(Qt.ItemDataRole.UserRole, r["id"]); self.daily.setItem(i, col, item)
        self.daily.setToolTip(date_value.strftime("%A, %d %B %Y"))

    def _render_register(self, rows):
        ordered = sorted(rows, key=lambda r: (DAYS.index(r["day"]), r["start"]))
        self.register.setRowCount(len(ordered))
        for i, r in enumerate(ordered):
            values = (r["day"], f"{r['start']}–{r['end']}", f"{r['course_code']} · {r['course']}", r["lecturer"], r["room"], r["programme"], f"{r['academic_year']} / {r['semester']}", r["status"])
            for col, value in enumerate(values):
                item = QTableWidgetItem(str(value)); item.setData(Qt.ItemDataRole.UserRole, r["id"]); self.register.setItem(i, col, item)
        self.register.resizeColumnsToContents()

    def _show_view(self, index):
        for i, table in enumerate(self.tables): table.setVisible(i == index)
        self.refresh()

    def reset_filters(self):
        self.search.clear()
        for combo in (self.course_filter, self.lecturer_filter, self.room_filter, self.programme_filter,
                      self.year_filter, self.semester_filter):
            combo.setCurrentIndex(0)
        self.day_filter.setCurrentIndex(0)
        self.date_picker.setDate(QDate.currentDate())

    def _selected_entry(self):
        table = self.tables[self.tabs.currentIndex()]
        selected = table.selectedItems()
        if not selected: return None
        record_id = selected[0].data(Qt.ItemDataRole.UserRole)
        if record_id is None: return None
        return next((r for r in self.store.rows if r["id"] == record_id), None) if self.store else None

    def view_selected(self):
        row = self._selected_entry()
        if row: TimetableDetailsDialog(self, row).exec()
        else: QMessageBox.information(self, "Select a class", "Select a timetable class first.")

    def add_entry(self):
        if not self.can_manage:
            QMessageBox.information(self, "Backend integration pending", "Timetable entries cannot be saved until the backend timetable API is available.")
            return
        self._entry_dialog()

    def edit_selected(self):
        if not self.can_manage:
            QMessageBox.information(self, "Backend integration pending", "Timetable entries cannot be changed until the backend timetable API is available.")
            return
        row = self._selected_entry()
        if not row:
            QMessageBox.information(self, "Select a class", "Select a timetable class first."); return
        self._entry_dialog(row)

    def _entry_dialog(self, current=None):
        semesters = [r.get("name", "Preview Semester") for r in self.portal.lookups.get("semesters", [])]
        programmes = [r.get("name", "") for r in self.portal.lookups.get("programmes", [])]
        dialog = TimetableEntryDialog(self, list(self.portal.courses.values()), semesters, programmes, current)
        if not dialog.exec(): return
        values = dialog.values()
        problem = validate_entry(values, self.store.rows, current["id"] if current else None)
        if problem:
            QMessageBox.warning(self, "Timetable validation", problem); return
        if current: self.store.update(current["id"], values)
        else: self.store.add(values)
        self.refresh()
        QMessageBox.information(self, "Preview schedule updated", "This change exists only in the current preview session; it was not sent to the university database.")

    def export_pdf(self):
        from PyQt6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(self, "Export timetable PDF", "uslp-timetable-preview.pdf", "PDF files (*.pdf)")
        if not path: return
        table = self.tables[self.tabs.currentIndex()]
        headers = [table.horizontalHeaderItem(i).text() for i in range(table.columnCount())]
        html = ["<h1>USLP Timetable</h1><p><b>UNOFFICIAL PREVIEW</b> · Fictional/session-only data</p><table border='1' cellspacing='0' cellpadding='6'><tr>"]
        html.extend(f"<th>{h}</th>" for h in headers); html.append("</tr>")
        for row in range(table.rowCount()):
            cells = [table.item(row, col).text() if table.item(row, col) else "" for col in range(table.columnCount())]
            if any(cells): html.append("<tr>" + "".join(f"<td>{v.replace('&','&amp;').replace('<','&lt;').replace('>','&gt;').replace(chr(10),'<br>')}</td>" for v in cells) + "</tr>")
        html.append("</table>")
        printer = QPrinter(QPrinter.PrinterMode.HighResolution); printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat); printer.setOutputFileName(path)
        doc = QTextDocument(); doc.setHtml("".join(html)); doc.print(printer)
        QMessageBox.information(self, "PDF prepared", f"Unofficial timetable PDF exported to:\n{path}")

