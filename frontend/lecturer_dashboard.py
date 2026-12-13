"""Dedicated lecturer dashboard built from account-scoped records only.

The dashboard is embedded as the landing page of ``DashboardPage`` when the
signed-in account holds the Lecturer role. It reuses the existing modules
(attendance, assignments, submissions, gradebook, timetable, notifications,
academic progress and reports) through the dashboard's existing callbacks and
never creates duplicate workflows.

Preview mode reuses the shared session-only preview stores (timetable,
assignments, submissions) plus clearly labelled fictional lecturer records
defined in this module. Live mode shows only the records returned inside the
authenticated snapshot; anything the current API contract does not supply is
displayed as unavailable rather than estimated.
"""

from collections import Counter
from datetime import date, datetime, timedelta, timezone

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QListWidget,
    QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from .portal import BreakdownChart, PortalButton, PortalCard

UNAVAILABLE = "Not supplied by current API"

# Fictional, session-only lecturer preview records. They are never written to
# the portal snapshot, preview stores or any live API call.
PREVIEW_LECTURER_PROFILE = {
    "staff_id": "STF-PREVIEW-001",
    "department": "Practice Department",
}

PREVIEW_ATTENDANCE_SESSIONS = [
    {"course_code": "DEMO101", "day_offset": -3, "start": "09:00", "end": "10:00", "status": "Recorded"},
    {"course_code": "DEMO101", "day_offset": -1, "start": "10:00", "end": "11:30", "status": "Recorded"},
    {"course_code": "DEMO101", "day_offset": 0, "start": "09:00", "end": "10:00", "status": "Awaiting attendance"},
    {"course_code": "DEMO102", "day_offset": 0, "start": "13:00", "end": "14:00", "status": "Awaiting attendance"},
]

PREVIEW_NOTICE = "Fictional preview records held in memory; not stored in the portal database."


class LecturerStat(QFrame):
    """Clickable statistic card that opens the module behind the number."""

    def __init__(self, title, activate=None, tone=None, primary=False):
        super().__init__()
        self.setObjectName("primaryStat" if primary else "statCard")
        if tone:
            self.setProperty("statTone", tone)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Open the related module")
        box = QVBoxLayout(self)
        box.setContentsMargins(14, 12, 14, 12)
        box.setSpacing(4)
        caption = QLabel(title)
        caption.setObjectName("cardTitle")
        caption.setWordWrap(True)
        self.value = QLabel("—")
        self.value.setObjectName("cardValue")
        self.note = QLabel()
        self.note.setObjectName("panelDescription")
        self.note.setWordWrap(True)
        box.addWidget(caption)
        box.addWidget(self.value)
        box.addWidget(self.note)
        self.activated = activate

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and callable(self.activated):
            self.activated()
        super().mousePressEvent(event)


class LecturerDashboard:
    """Builds and refreshes the dedicated lecturer landing page."""

    DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday")

    def __init__(self, page):
        self.page = page
        self.portal = page.portal
        self.preview = self.portal.preview
        self.today = date.today()
        self.widget = self._build()
        page.dashboard_scroll = self.widget
        page.lecturer_dashboard = self

    # ------------------------------------------------------------------ data
    def _preview_store(self, attribute, factory):
        store = getattr(self.portal, attribute, None)
        if store is None:
            store = factory(self.portal)
            setattr(self.portal, attribute, store)
        return store

    def _term_name(self):
        semesters = self.portal.lookups.get("semesters") or []
        if semesters:
            return semesters[0].get("name", UNAVAILABLE)
        return UNAVAILABLE

    def _timetable_rows(self):
        """Assigned classes for this week, or the existing preview rows."""
        if not self.preview:
            self.today = datetime.now(timezone.utc).date()
            return self.portal.lookups.get("lecturer_summary", {}).get("week", [])
        from .timetable import PreviewTimetableStore
        store = self._preview_store("preview_timetable", PreviewTimetableStore)
        name = str(self.page.user.get("name", "")).casefold()
        rows = [row for row in store.rows
                if str(row.get("lecturer", "")).casefold() == name]
        self.timetable_scope_note = (
            "Fictional preview timetable rows assigned to the signed-in preview lecturer."
            if rows else
            "No fictional preview timetable rows are assigned to this lecturer name; "
            "open the Timetable module to add preview classes.")
        return rows

    def _assignments_and_submissions(self):
        if not self.preview:
            return [], None
        from .assignments import PreviewAssignments
        from .submissions import PreviewSubmissionStore
        assignments = self._preview_store("preview_assignments", PreviewAssignments)
        submissions = self._preview_store(
            "preview_submissions", lambda portal: PreviewSubmissionStore(portal, assignments))
        return list(assignments.rows.values()), submissions

    # ------------------------------------------------------------------ build
    def _build(self):
        page = QFrame()
        page.setObjectName("dashboardPage")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(2, 16, 2, 18)
        lay.setSpacing(15)

        self.mode_label = QLabel(
            "PREVIEW MODE · fictional lecturer records · unofficial" if self.preview else
            "Live view · limited to records available to your lecturer account")
        self.mode_label.setObjectName("noticeSummary")
        self.mode_label.setWordWrap(True)
        lay.addWidget(self.mode_label)

        lay.addWidget(self._build_welcome())
        lay.addWidget(self._build_stats())
        lay.addWidget(self._build_teaching_overview())
        self.courses_card, self.course_grid = self._build_courses()
        lay.addWidget(self.courses_card)
        self.today_card = self._build_today()
        lay.addWidget(self.today_card)
        self.week_card = self._build_week()
        lay.addWidget(self.week_card)
        lay.addWidget(self._build_attendance())
        self.assignments_card = self._build_assignments()
        lay.addWidget(self.assignments_card)
        self.grading_card = self._build_grading()
        lay.addWidget(self.grading_card)
        lay.addWidget(self._build_notifications())
        lay.addWidget(self._build_activity())
        lay.addWidget(self._build_quick_access())
        lay.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        return scroll

    def _build_welcome(self):
        card = PortalCard("panelCard")
        row = QHBoxLayout()
        row.setSpacing(16)
        name = str(self.page.user.get("name", "Lecturer"))
        initials = "".join(part[0] for part in name.split() if part)[:2].upper() or "L"
        self.lecturer_avatar = QLabel(initials)
        self.lecturer_avatar.setObjectName("lecturerAvatar")
        self.lecturer_avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lecturer_avatar.setFixedSize(56, 56)
        row.addWidget(self.lecturer_avatar, 0, Qt.AlignmentFlag.AlignVCenter)

        copy = QVBoxLayout()
        self.lecturer_identity_name = QLabel(name)
        self.lecturer_identity_name.setObjectName("welcomeHeading")
        self.lecturer_identity_name.setWordWrap(True)
        copy.addWidget(self.lecturer_identity_name)
        self.lecturer_identity_meta = QLabel()
        self.lecturer_identity_meta.setObjectName("panelDescription")
        self.lecturer_identity_meta.setWordWrap(True)
        copy.addWidget(self.lecturer_identity_meta)
        self.lecturer_identity_term = QLabel()
        self.lecturer_identity_term.setObjectName("panelDescription")
        self.lecturer_identity_term.setWordWrap(True)
        copy.addWidget(self.lecturer_identity_term)
        row.addLayout(copy, 1)
        card.content_layout.addLayout(row)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        for label, callback in (
            ("View My Courses", lambda: self.page.open_page(2)),
            ("Take Attendance", lambda: self.page.open_integrations("attendance")),
            ("Open Gradebook", lambda: self.page.open_gradebook()),
            ("Manage Assignments", lambda: self.page.open_assignments()),
            ("View Timetable", lambda: self.page.open_timetable()),
            ("View Student Performance", lambda: self.page.open_academic_progress()),
        ):
            button = PortalButton(label, "secondary")
            button.clicked.connect(callback)
            actions.addWidget(button)
        actions.addStretch()
        card.content_layout.addLayout(actions)
        return card

    def _build_stats(self):
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        definitions = (
            ("assigned_courses", "Assigned courses", lambda: self.page.open_page(2), "teal"),
            ("students", "Students in my courses", lambda: self.page.open_page(1), "gold"),
            ("classes_today", "Classes scheduled today", lambda: self.page.open_timetable(), "violet"),
            ("classes_upcoming", "Upcoming classes", lambda: self.page.open_timetable(), "teal"),
            ("attendance_pending", "Attendance sessions awaiting", lambda: self.page.open_integrations("attendance"), "gold"),
            ("to_mark", "Submissions requiring marking", lambda: self.page.open_submissions(), "violet"),
            ("unpublished", "Unpublished results", lambda: self.page.open_gradebook(), "teal"),
            ("recent_submissions", "Recent student submissions", lambda: self.page.open_submissions(), "gold"),
        )
        self.stat_cards = {}
        for index, (key, title, activate, tone) in enumerate(definitions):
            card = LecturerStat(title, activate, tone, primary=index == 0)
            grid.addWidget(card, index // 4, index % 4)
            self.stat_cards[key] = card
        note = QLabel("Counts use records available to your account. Unavailable data is shown as “—”; nothing is estimated.")
        note.setObjectName("panelDescription")
        note.setWordWrap(True)
        grid.addWidget(note, 2, 0, 1, 4)
        holder = QFrame()
        holder.setObjectName("panelCard")
        holder_layout = QVBoxLayout(holder)
        holder_layout.setContentsMargins(12, 10, 12, 10)
        holder_layout.addLayout(grid)
        return holder

    def _build_teaching_overview(self):
        card = PortalCard("panelCard")
        top = QHBoxLayout()
        title = QLabel("Teaching overview")
        title.setObjectName("panelHeading")
        top.addWidget(title)
        top.addStretch()
        scope = QLabel("Assigned records available to your account")
        scope.setObjectName("panelDescription")
        top.addWidget(scope)
        card.content_layout.addLayout(top)
        self.teaching_summary = QLabel()
        self.teaching_summary.setObjectName("panelDescription")
        self.teaching_summary.setWordWrap(True)
        card.content_layout.addWidget(self.teaching_summary)
        self.enrolment_status_chart = BreakdownChart()
        chart_title = QLabel("Enrolment status in my courses")
        chart_title.setObjectName("panelHeading")
        card.content_layout.addWidget(chart_title)
        card.content_layout.addWidget(self.enrolment_status_chart)
        shortcuts = QGridLayout()
        for position, (label, callback) in enumerate((
            ("My courses", lambda: self.page.open_page(2)),
            ("Attendance", lambda: self.page.open_integrations("attendance")),
            ("Assignments", lambda: self.page.open_assignments()),
            ("Submissions", lambda: self.page.open_submissions()),
            ("Gradebook", lambda: self.page.open_gradebook()),
            ("Timetable", lambda: self.page.open_timetable()),
            ("Academic progress", lambda: self.page.open_academic_progress()),
            ("Reports & analytics", lambda: self.page.open_reports_analytics()),
            ("Notifications", lambda: self.page.open_notifications()),
        )):
            button = PortalButton(label, "secondary")
            button.clicked.connect(callback)
            shortcuts.addWidget(button, position // 3, position % 3)
        card.content_layout.addLayout(shortcuts)
        return card

    def _course_actions(self):
        actions = QHBoxLayout()
        actions.setSpacing(6)
        for label, callback in (
            ("Open course", lambda: self.page.open_page(2)),
            ("View students", lambda: self.page.open_page(1)),
            ("Take attendance", lambda: self.page.open_integrations("attendance")),
            ("View gradebook", lambda: self.page.open_gradebook()),
            ("Manage assignments", lambda: self.page.open_assignments()),
        ):
            button = PortalButton(label, "secondary")
            button.clicked.connect(callback)
            actions.addWidget(button)
        actions.addStretch()
        return actions

    def _build_courses(self):
        card = PortalCard("panelCard")
        title = QLabel("My courses")
        title.setObjectName("panelHeading")
        card.content_layout.addWidget(title)
        self.courses_note = QLabel()
        self.courses_note.setObjectName("panelDescription")
        self.courses_note.setWordWrap(True)
        card.content_layout.addWidget(self.courses_note)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        card.content_layout.addLayout(grid)
        return card, grid

    def _class_table(self, headers):
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.horizontalHeader().setStretchLastSection(True)
        table.setAlternatingRowColors(True)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.verticalHeader().setVisible(False)
        return table

    def _build_today(self):
        card = PortalCard("panelCard")
        title = QLabel("Today's classes")
        title.setObjectName("panelHeading")
        card.content_layout.addWidget(title)
        self.today_note = QLabel()
        self.today_note.setObjectName("panelDescription")
        self.today_note.setWordWrap(True)
        card.content_layout.addWidget(self.today_note)
        self.today_table = self._class_table(
            ["Course code", "Course", "Start", "End", "Room", "Programme", "Status"])
        card.content_layout.addWidget(self.today_table)
        row = QHBoxLayout()
        attendance_shortcut = PortalButton("Open attendance session", "secondary")
        attendance_shortcut.clicked.connect(lambda: self.page.open_integrations("attendance"))
        row.addWidget(attendance_shortcut)
        row.addStretch()
        card.content_layout.addLayout(row)
        return card

    def _build_week(self):
        card = PortalCard("panelCard")
        title = QLabel("Weekly teaching timetable")
        title.setObjectName("panelHeading")
        card.content_layout.addWidget(title)
        self.week_note = QLabel()
        self.week_note.setObjectName("panelDescription")
        self.week_note.setWordWrap(True)
        card.content_layout.addWidget(self.week_note)
        self.week_table = self._class_table(
            ["Day", "Start", "End", "Course code", "Course", "Programme", "Room", "Status"])
        card.content_layout.addWidget(self.week_table)
        row = QHBoxLayout()
        open_full = PortalButton("Open the full timetable module", "secondary")
        open_full.clicked.connect(lambda: self.page.open_timetable())
        row.addWidget(open_full)
        row.addStretch()
        card.content_layout.addLayout(row)
        return card

    def _build_attendance(self):
        card = PortalCard("panelCard")
        title = QLabel("Attendance overview")
        title.setObjectName("panelHeading")
        card.content_layout.addWidget(title)
        self.attendance_note = QLabel()
        self.attendance_note.setObjectName("panelDescription")
        self.attendance_note.setWordWrap(True)
        card.content_layout.addWidget(self.attendance_note)
        self.attendance_summary = QLabel()
        self.attendance_summary.setObjectName("panelDescription")
        self.attendance_summary.setWordWrap(True)
        card.content_layout.addWidget(self.attendance_summary)
        row = QHBoxLayout()
        for label in ("Take Attendance", "View Attendance History", "View Attendance Reports"):
            button = PortalButton(label, "secondary")
            button.clicked.connect(lambda checked=False, section="attendance": self.page.open_integrations(section))
            row.addWidget(button)
        row.addStretch()
        card.content_layout.addLayout(row)
        return card

    def _build_assignments(self):
        card = PortalCard("panelCard")
        title = QLabel("Assignments and submissions")
        title.setObjectName("panelHeading")
        card.content_layout.addWidget(title)
        self.assignments_note = QLabel()
        self.assignments_note.setObjectName("panelDescription")
        self.assignments_note.setWordWrap(True)
        card.content_layout.addWidget(self.assignments_note)
        self.assignments_summary = QLabel()
        self.assignments_summary.setObjectName("panelDescription")
        self.assignments_summary.setWordWrap(True)
        card.content_layout.addWidget(self.assignments_summary)
        row = QHBoxLayout()
        for label, callback in (
            ("Create Assignment", lambda: self.page.open_assignments()),
            ("View Assignments", lambda: self.page.open_assignments()),
            ("Review Submissions", lambda: self.page.open_submissions()),
            ("Open Grading and Feedback", lambda: self.page.open_submissions()),
        ):
            button = PortalButton(label, "secondary")
            button.clicked.connect(callback)
            row.addWidget(button)
        row.addStretch()
        card.content_layout.addLayout(row)
        return card

    def _build_grading(self):
        card = PortalCard("panelCard")
        title = QLabel("Grading and gradebook overview")
        title.setObjectName("panelHeading")
        card.content_layout.addWidget(title)
        self.grading_note = QLabel()
        self.grading_note.setObjectName("panelDescription")
        self.grading_note.setWordWrap(True)
        card.content_layout.addWidget(self.grading_note)
        self.grading_summary = QLabel()
        self.grading_summary.setObjectName("panelDescription")
        self.grading_summary.setWordWrap(True)
        card.content_layout.addWidget(self.grading_summary)
        row = QHBoxLayout()
        for label, callback in (
            ("Grading and Feedback", lambda: self.page.open_submissions()),
            ("Gradebook", lambda: self.page.open_gradebook()),
            ("Student Performance", lambda: self.page.open_academic_progress()),
        ):
            button = PortalButton(label, "secondary")
            button.clicked.connect(callback)
            row.addWidget(button)
        row.addStretch()
        card.content_layout.addLayout(row)
        return card

    def _build_notifications(self):
        card = PortalCard("panelCard")
        self.page.notifications_card = card
        title = QLabel("Notifications")
        title.setObjectName("panelHeading")
        card.content_layout.addWidget(title)
        self.page.notice_summary = QLabel()
        self.page.notice_summary.setObjectName("panelDescription")
        self.page.notice_summary.setWordWrap(True)
        card.content_layout.addWidget(self.page.notice_summary)
        self.page.notification_list = QListWidget()
        self.page.notification_list.setObjectName("activityList")
        card.content_layout.addWidget(self.page.notification_list)
        row = QHBoxLayout()
        button = PortalButton("Open notifications", "secondary")
        button.clicked.connect(lambda: self.page.open_notifications())
        row.addWidget(button)
        row.addStretch()
        card.content_layout.addLayout(row)
        return card

    def _build_activity(self):
        card = PortalCard("panelCard")
        self.page.activity_heading = QLabel("Recent activity")
        self.page.activity_heading.setObjectName("panelHeading")
        card.content_layout.addWidget(self.page.activity_heading)
        note = QLabel("Newest first · this session's records in preview mode")
        note.setObjectName("panelDescription")
        note.setWordWrap(True)
        card.content_layout.addWidget(note)
        self.page.activity_list = QListWidget()
        self.page.activity_list.setObjectName("activityList")
        card.content_layout.addWidget(self.page.activity_list)
        return card

    def _build_quick_access(self):
        card = PortalCard("panelCard")
        title = QLabel("Quick access")
        title.setObjectName("panelHeading")
        card.content_layout.addWidget(title)
        grid = QGridLayout()
        grid.setSpacing(8)
        targets = (
            ("My Courses", lambda: self.page.open_page(2), "my_courses"),
            ("Student Lists", lambda: self.page.open_page(1), "student_lists"),
            ("Attendance Management", lambda: self.page.open_integrations("attendance"), "attendance"),
            ("Assignment Management", lambda: self.page.open_assignments(), "assignments"),
            ("Student Submissions", lambda: self.page.open_submissions(), "submissions"),
            ("Grading and Feedback", lambda: self.page.open_submissions(), "grading_feedback"),
            ("Gradebook", lambda: self.page.open_gradebook(), "gradebook"),
            ("Timetable", lambda: self.page.open_timetable(), "timetable"),
            ("Notifications", lambda: self.page.open_notifications(), "notifications"),
            ("Academic Records", lambda: self.page.open_academic_progress(), "academic_records"),
        )
        for position, (label, callback, key) in enumerate(targets):
            button = PortalButton(label, "secondary")
            button.clicked.connect(callback)
            grid.addWidget(button, position // 2, position % 2)
            self.page.quick_buttons[f"lecturer_{key}"] = button
        card.content_layout.addLayout(grid)
        return card

    # ---------------------------------------------------------------- refresh
    def refresh(self, students, courses, enrollments):
        self._refresh_identity()
        timetable = self._timetable_rows()
        assignments, submissions = self._assignments_and_submissions()
        counts, distinct_students = self._course_enrolment_counts(enrollments, courses)
        self._refresh_stats(courses, distinct_students, timetable, assignments, submissions)
        self._refresh_teaching(enrollments, counts)
        self._refresh_courses(courses, enrollments, timetable)
        self._refresh_today(timetable)
        self._refresh_week(timetable)
        self._refresh_attendance()
        self._refresh_assignments(assignments, submissions)
        self._refresh_grading(assignments, submissions)
        self._refresh_notifications(students, courses, enrollments)

    def _course_enrolment_counts(self, enrollments, courses):
        codes = {course.code for course in courses}
        counts = Counter(e.course_code for e in enrollments
                         if e.course_code in codes and e.status.casefold() != "withdrawn")
        students = {e.student_number for e in enrollments if e.course_code in codes}
        return counts, students

    def _refresh_identity(self):
        user = self.page.user
        profile = PREVIEW_LECTURER_PROFILE if self.preview else self.page.portal.lookups.get("lecturer_summary", {})
        staff_id = profile.get("staff_id", UNAVAILABLE)
        department = profile.get("department", UNAVAILABLE)
        self.lecturer_identity_meta.setText(
            f"Staff ID: {staff_id} · Department: {department}"
            + ("" if self.preview else " · Fields are shown only when supplied for your account"))
        self.lecturer_identity_term.setText(
            f"Academic year / semester: {self._term_name()} · "
            f"Today: {self.today.strftime('%A, %d %B %Y')}")

    def _class_status(self, row):
        if not self.preview and "status" in row:
            return row["status"]
        now = datetime.now()
        try:
            start = datetime.combine(self.today, datetime.strptime(row["start"], "%H:%M").time())
            end = datetime.combine(self.today, datetime.strptime(row["end"], "%H:%M").time())
        except (KeyError, ValueError):
            return str(row.get("status", UNAVAILABLE))
        if now < start:
            return "Upcoming"
        if now <= end:
            return "In progress"
        return "Completed"

    def _refresh_stats(self, courses, distinct_students, timetable, assignments, submissions):
        today_name = self.today.strftime("%A")
        todays = [row for row in timetable if row.get("day") == today_name]
        day_number = self.today.weekday()
        upcoming = [row for row in timetable
                    if row.get("day") in self.DAYS and self.DAYS.index(row.get("day", "")) > day_number]
        awaiting = [session for session in PREVIEW_ATTENDANCE_SESSIONS
                    if session["status"] == "Awaiting attendance"]
        pending_marking = recent = 0
        if self.preview and submissions is not None:
            cutoff = (datetime.now().astimezone() - timedelta(days=7)).isoformat(timespec="seconds")
            for attempts in submissions.rows.values():
                latest = attempts[-1] if attempts else None
                if latest and latest["status"] in {"Submitted", "Submitted Late", "Resubmitted"}:
                    pending_marking += 1
                if latest and latest["submitted_at"] >= cutoff:
                    recent += 1
        no_timetable = "No timetable contract in the current snapshot"
        values = {
            "assigned_courses": (len(courses), "Courses in your account scope"),
            "students": (len(distinct_students), "Distinct students in your visible enrolments"),
            "classes_today": (len(todays) if self.preview else "—",
                              "Fictional preview timetable" if self.preview else no_timetable),
            "classes_upcoming": (len(upcoming) if self.preview else "—",
                                 "Fictional preview timetable" if self.preview else no_timetable),
            "attendance_pending": (len(awaiting) if self.preview else "—",
                                   "Fictional preview attendance sessions" if self.preview else
                                   "No attendance summary contract in the current snapshot"),
            "to_mark": (pending_marking if self.preview else "—",
                        "Fictional preview submissions" if self.preview else
                        "No submission summary contract in the current snapshot"),
            "unpublished": ("—",
                            "Unpublished results are not supplied by preview stores" if self.preview else
                            "Not supplied by the current API contract"),
            "recent_submissions": (recent if self.preview else "—",
                                   "Fictional preview submissions (last 7 days)" if self.preview else
                                   "No submission summary contract in the current snapshot"),
        }
        summary = {} if self.preview else self.page.portal.lookups.get("lecturer_summary", {})
        for key,note in {"attendance_pending":"Started classes with missing marks","classes_today":"Scheduled today (UTC)","classes_upcoming":"Future scheduled classes",
                         "to_mark":"Submissions awaiting feedback","recent_submissions":"Received in the last seven days",
                         "unpublished":"Unpublished assessments"}.items():
            if key in summary:
                values[key]=(summary[key],note)
        for key, (value, note) in values.items():
            card = self.stat_cards[key]
            card.value.setText(str(value))
            card.note.setText(note)

    def _refresh_teaching(self, enrollments, counts):
        self.teaching_summary.setText(
            f"{len(counts)} course(s) visible to your account · "
            f"{len(enrollments)} enrolment record(s) in your scope")
        self.enrolment_status_chart.set_data(
            Counter(e.status.title() or "Unspecified" for e in enrollments))

    def _clear_grid(self, grid):
        while grid.count():
            item = grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _refresh_courses(self, courses, enrollments, timetable):
        self._clear_grid(self.course_grid)
        self.page.lecturer_course_cards = []
        schedule_by_code = {}
        for row in timetable:
            schedule_by_code.setdefault(row.get("course_code", ""), []).append(
                f"{row.get('day', '')} {row.get('start', '')}–{row.get('end', '')} · {row.get('room', '')}")
        enrolled = Counter(e.course_code for e in enrollments
                           if e.status.casefold() != "withdrawn")
        term = self._term_name()
        year, _, semester = str(term).partition(" / ")
        for index, course in enumerate(courses):
            schedule = "; ".join(schedule_by_code.get(course.code, []))
            if not self.preview and not schedule and "week" in self.portal.lookups.get("lecturer_summary", {}):
                schedule = "No classes this week"
            card = PortalCard("panelCard")
            heading = QLabel(f"{course.code} · {course.title}")
            heading.setObjectName("panelHeading")
            heading.setWordWrap(True)
            card.content_layout.addWidget(heading)
            for line in (
                f"Programme: {self._course_programme(course, timetable)}",
                f"Academic year: {year or UNAVAILABLE} · Semester: {semester or UNAVAILABLE}",
                f"Enrolled students: {enrolled.get(course.code, 0)}",
                f"Class schedule: {schedule if schedule else UNAVAILABLE}",
                f"Course status: {self._course_status(course, timetable)}",
            ):
                label = QLabel(line)
                label.setObjectName("panelDescription")
                label.setWordWrap(True)
                card.content_layout.addWidget(label)
            card.content_layout.addLayout(self._course_actions())
            self.course_grid.addWidget(card, index // 2, index % 2)
            self.page.lecturer_course_cards.append((card, course.code))
        self.courses_note.setText(
            "Only courses returned within your lecturer account scope are listed."
            if not self.preview else
            "Preview scope: fictional details reuse the existing session-only preview stores.")

    def _course_programme(self, course, timetable):
        if self.preview:
            for row in timetable:
                if row.get("course_code") == course.code:
                    return f"{row.get('programme', UNAVAILABLE)} (fictional)"
            return "Practice Programme (fictional)"
        names = {r["programme"] for r in timetable if r.get("course_code")==course.code and r.get("programme")}
        return " · ".join(sorted(names)) or UNAVAILABLE

    def _course_status(self, course, timetable):
        if self.preview:
            for row in timetable:
                if row.get("course_code") == course.code:
                    return f"{row.get('status', 'Scheduled')} (fictional)"
            return "Scheduled (fictional)"
        if getattr(course,"is_active",None) is not None:
            return "Active" if course.is_active else "Inactive"
        return UNAVAILABLE

    def _fill_table(self, table, rows, columns):
        table.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            for column, value in enumerate(columns(row)):
                item = QTableWidgetItem(str(value))
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                table.setItem(row_index, column, item)

    def _refresh_today(self, timetable):
        today_name = self.today.strftime("%A")
        todays = [row for row in timetable if row.get("day") == today_name]
        self._fill_table(self.today_table, todays, lambda row: (
            row.get("course_code", ""), row.get("course", ""), row.get("start", ""),
            row.get("end", ""), row.get("room", ""), row.get("programme") or "—",
            self._class_status(row)))
        if not self.preview and "week" in self.portal.lookups.get("lecturer_summary", {}):
            self.today_note.setText("Scheduled classes in UTC" if todays else "No classes scheduled for this period.")
        elif not self.preview:
            self.today_note.setText(
                "Class times are not provided by the current snapshot; open the Timetable module.")
        elif not todays:
            self.today_note.setText(
                f"No fictional preview classes are scheduled on {today_name}. {self.timetable_scope_note}")
        else:
            self.today_note.setText("Preview classes only · " + self.timetable_scope_note)

    def _refresh_week(self, timetable):
        ordered = sorted(timetable, key=lambda row: (
            self.DAYS.index(row.get("day", "")) if row.get("day") in self.DAYS else len(self.DAYS),
            str(row.get("start", ""))))
        self._fill_table(self.week_table, ordered, lambda row: (
            row.get("day", ""), row.get("start", ""), row.get("end", ""),
            row.get("course_code", ""), row.get("course", ""), row.get("programme") or "—",
            row.get("room", ""), row.get("status", "")))
        if not self.preview and "week" in self.portal.lookups.get("lecturer_summary", {}):
            self.week_note.setText("Scheduled classes in UTC" if ordered else "No classes scheduled for this period.")
        elif not self.preview:
            self.week_note.setText(
                "Live teaching timetables are not exposed by the current snapshot; "
                "open the Timetable module for confirmed schedules.")
        elif not ordered:
            self.week_note.setText(
                "No fictional preview timetable rows match this lecturer. " + self.timetable_scope_note)
        else:
            self.week_note.setText("Preview rows only · " + self.timetable_scope_note)

    def _refresh_attendance(self):
        if not self.preview:
            info = self.portal.lookups.get("lecturer_summary", {})
            if "attendance_pending" in info:
                self.attendance_note.setText("Assigned classes that have started")
                self.attendance_summary.setText(f'{info["sessions_started"]} sessions · {info["marks_recorded"]} marks · {info["attendance_pending"]} sessions with missing marks')
                return
            self.attendance_note.setText(
                "No attendance summary contract is available in the current snapshot. "
                "Open Attendance for records your account is permitted to see.")
            self.attendance_summary.setText(
                "Totals: not available without an authorized attendance source.")
            return
        sessions = PREVIEW_ATTENDANCE_SESSIONS
        recorded = sum(session["status"] == "Recorded" for session in sessions)
        awaiting = len(sessions) - recorded
        self.attendance_note.setText(
            PREVIEW_NOTICE + " · no real attendance data is shown or changed.")
        self.attendance_summary.setText(
            f"Total sessions: {len(sessions)} · Completed (recorded): {recorded} · "
            f"Awaiting attendance recording: {awaiting} · "
            "Correction requests: not part of the fictional preview.")

    def _refresh_assignments(self, assignments, submissions):
        if not self.preview:
            info = self.portal.lookups.get("lecturer_summary", {})
            if "published_assignments" in info:
                self.assignments_note.setText("Assignments across your course offerings")
                self.assignments_summary.setText(f'{info["published_assignments"]} published · {info["due_soon"]} due within 7 days · {info["recent_submissions"]} submissions in the past 7 days')
                return
            self.assignments_note.setText(
                "No assignment or submission summary contract is available in the current snapshot. "
                "Open the Assignments and Submissions modules for permitted records.")
            self.assignments_summary.setText(
                "Totals: not available without an authorized assignment source.")
            return
        today_iso = self.today.isoformat()
        week_ahead = (self.today + timedelta(days=7)).isoformat()
        active = [row for row in assignments if row.get("status") == "Published"]
        upcoming = [row for row in active if today_iso <= str(row.get("deadline", "")) <= week_ahead]
        awaiting = sum(attempts and attempts[-1]["status"] in {"Submitted", "Submitted Late", "Resubmitted"}
                       for attempts in submissions.rows.values())
        recent = sum(attempts and attempts[-1]["submitted_at"] >=
                     (datetime.now().astimezone() - timedelta(days=7)).isoformat(timespec="seconds")
                     for attempts in submissions.rows.values())
        returned = sum(attempts and attempts[-1]["status"] == "Returned"
                       for attempts in submissions.rows.values())
        self.assignments_note.setText(
            "Fictional preview assignments and submissions from the existing session-only preview stores.")
        self.assignments_summary.setText(
            f"Active assignments: {len(active)} · Deadlines within 7 days: {len(upcoming)} · "
            f"Submissions awaiting marking: {awaiting} · Submitted in the last 7 days: {recent} · "
            f"Returned to students: {returned}")

    def _refresh_grading(self, assignments, submissions):
        if not self.preview:
            info = self.portal.lookups.get("lecturer_summary", {})
            if "unpublished" in info:
                self.grading_note.setText("Feedback and publication across your course offerings")
                self.grading_summary.setText(f'{info["to_mark"]} submissions awaiting feedback · {info["unpublished"]} unpublished assessments')
                return
            self.grading_note.setText(
                "Grading summaries require an authorized gradebook source. "
                "Open the Gradebook to load published results for your courses.")
            self.grading_summary.setText(
                "Marking totals: not available without an authorized grading source.")
            return
        awaiting = sum(attempts and attempts[-1]["status"] in {"Submitted", "Submitted Late", "Resubmitted"}
                       for attempts in submissions.rows.values())
        marked = sum(attempts and attempts[-1]["status"] == "Returned"
                     for attempts in submissions.rows.values())
        self.grading_note.setText(
            "Preview counts come from the fictional submission store. Grades saved as drafts and "
            "results awaiting publication are not part of any preview store and are shown as unavailable; "
            "no GPA, grade scale or classification is calculated here.")
        self.grading_summary.setText(
            f"Submissions awaiting marking: {awaiting} · Submissions marked and returned: {marked} · "
            f"Grades saved as drafts: not available · Results awaiting publication: not available · "
            "Recently returned grades: see the Submissions module.")

    def _refresh_notifications(self, students, courses, enrollments):
        checks = []
        inactive = sum(s.status.casefold() != "active" for s in students)
        withdrawn = sum(e.status.casefold() == "withdrawn" for e in enrollments)
        missing_lessons = sum(c.total_lessons is None for c in courses)
        if inactive:
            checks.append(f"{inactive} student record(s) in your scope are not active")
        if withdrawn:
            checks.append(f"{withdrawn} enrolment record(s) in your scope are withdrawn")
        if missing_lessons:
            checks.append(f"{missing_lessons} course(s) visible to you have no lesson total")
        self.page.notice_summary.setText(
            "Record checks from this snapshot. New submissions, class reminders and academic "
            "announcements arrive through the existing notifications module.")
        self.page.notification_list.clear()
        self.page.notification_list.addItems(
            checks or ["No items need attention in the records visible to you."])


def build_lecturer_dashboard(page):
    """Attach the dedicated lecturer dashboard to a DashboardPage instance."""
    return LecturerDashboard(page)