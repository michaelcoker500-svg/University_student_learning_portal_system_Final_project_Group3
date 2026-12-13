"""Live gradebook dialog. The backend controls visibility and validates every change."""
from PyQt6.QtWidgets import QHBoxLayout, QHeaderView
from PyQt6.QtCore import QDate, Qt
from PyQt6.QtWidgets import (
    QComboBox, QDateEdit, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit,
    QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
)
from .portal_client import PortalError



def style_gradebook(dialog):
    dialog.setObjectName("gradebookWindow")
    dialog.setStyleSheet("""
        QDialog#gradebookWindow { background: #F4F6FA; }
        QLabel#gradeStatus {
            background-color: #E8EFF8; color: #244C78;
            border: 1px solid #B9CCE2; border-radius: 9px;
            padding: 4px 10px; font-size: 9pt; font-weight: 600;
        }
        QLabel#gradeStatus[released="true"] {
            background-color: #E5F4EC; color: #18543B;
            border-color: #ACD3BB;
        }
        QLabel#editStatus { color: #46586D; font-size: 10pt; }
        QPushButton#releaseResults:disabled {
            background-color: #E2E7EB; color: #596673;
            border: 1px solid #C8D0D7;
        }
        QLabel#gradeHeading { color: #17365D; font-size: 23px; font-weight: 700; }
        QLabel#gradeSection { color: #17365D; font-size: 15px; font-weight: 700; }
        QLabel#gradeHint { color: #43546A; padding-bottom: 4px; }
        QComboBox, QTableWidget {
            background: white; color: #192D45;
            border: 1px solid #BCC9D8; border-radius: 5px;
        }
        QComboBox { padding: 7px; min-height: 24px; }
        QTableWidget {
            alternate-background-color: #EFF4F9;
            selection-background-color: #C9DDF4;
            selection-color: #102942;
            gridline-color: #DCE4ED;
        }
        QHeaderView::section {
            background: #E2EAF3; color: #17365D;
            font-weight: 600; padding: 8px; border: 0;
        }
        QPushButton { min-height: 24px; padding: 6px 12px; }
        QPushButton#releaseResults {
            background: #176346; color: white; font-weight: 700;
        }
        QPushButton#releaseResults:hover { background: #104D36; }
    """)


def grade_label(text, kind):
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setObjectName(kind)
    label.setWordWrap(True)
    return label


def format_grade_table(table):
    table.setAlternatingRowColors(True)
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setStretchLastSection(True)
    table.verticalHeader().setDefaultSectionSize(34)


def fixed(value):
    item = QTableWidgetItem(str(value))
    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
    return item


def open_gradebook(parent, portal):
    try:
        data = portal.request("gradebook")
    except PortalError as error:
        QMessageBox.warning(parent, "Gradebook", str(error))
        return
    dialog = QDialog(parent)
    dialog.setWindowTitle("Gradebook")
    style_gradebook(dialog)
    dialog.resize(760, 500)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(24, 20, 24, 20)
    layout.setSpacing(10)
    layout.addWidget(grade_label("Gradebook", "gradeHeading"))
    if data["offerings"]:
        offering = QComboBox()
        for row in data["offerings"]:
            offering.addItem(f"{row['course_code']} · {row['course_title']} · "
                             f"{row['semester_name']} · {row['session_name']}", row["id"])
        layout.addWidget(grade_label("1. Choose a course and term", "gradeSection"))
        layout.addWidget(offering)
        picker = QComboBox()
        open_button = QPushButton("Open mark sheet")
        def fill():
            picker.clear()
            for row in data["assessments"]:
                if row["offering_id"] == offering.currentData():
                    state = "Published" if row["published"] else "Draft"
                    picker.addItem(f"{row['title']} · {row['due_on']} · {state}", row["id"])
            available = picker.count() > 0
            if not available:
                picker.addItem("No assessments for this offering yet")
            picker.setEnabled(available)
            open_button.setEnabled(available)
        def reload_data():
            data.update(portal.request("gradebook"))
            fill()
        def create():
            form = QDialog(dialog)
            form.setWindowTitle("Create draft assessment")
            fields = QFormLayout(form)
            title = QLineEdit()
            title.setMaxLength(160)
            due = QDateEdit(QDate.currentDate())
            due.setCalendarPopup(True)
            due.setDisplayFormat("yyyy-MM-dd")
            fields.addRow("Assessment title", title)
            fields.addRow("Due date", due)
            buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
            buttons.accepted.connect(form.accept)
            buttons.rejected.connect(form.reject)
            fields.addRow(buttons)
            if form.exec():
                try:
                    result = portal.request("create_assessment", offering_id=offering.currentData(),
                                            title=title.text(), due_on=due.date().toString("yyyy-MM-dd"))
                    reload_data()
                    picker.setCurrentIndex(picker.findData(result["id"]))
                except PortalError as error:
                    QMessageBox.warning(dialog, "Gradebook", str(error))
        def edit():
            try:
                edit_sheet(dialog, portal, picker.currentData(), offering.currentText(), picker.currentText())
                reload_data()
            except PortalError as error:
                QMessageBox.warning(dialog, "Gradebook", str(error))
        create_button = QPushButton("Create draft assessment")
        create_button.clicked.connect(create)
        layout.addWidget(
            grade_label("2. Choose or create an assessment", "gradeSection")
        )
        layout.addWidget(grade_label(
            "Open an existing assessment below, or create a draft for this class.",
            "gradeHint"
        ))
        layout.addWidget(create_button)
        layout.addWidget(picker)
        layout.addWidget(open_button)
        open_button.clicked.connect(edit)
        offering.currentIndexChanged.connect(fill)
        fill()
    if data["results"]:
        layout.addWidget(QLabel("Published results"))
        columns = ["student_number", "student_name", "course_code", "title", "mark_percent"]
        table = QTableWidget(len(data["results"]), len(columns))
        format_grade_table(table)
        table.setHorizontalHeaderLabels(["Student ID", "Student", "Course", "Assessment", "Mark (%)"])
        for i, row in enumerate(data["results"]):
            for j, key in enumerate(columns):
                table.setItem(i, j, fixed(row.get(key, "—")))
        table.resizeColumnsToContents()
        layout.addWidget(table)
    elif not data["offerings"]:
        layout.addWidget(QLabel("No course offerings or published results are available to your account."))
    dialog.exec()


def edit_sheet(parent, portal, assessment_id, course_text, assessment_text):
    sheet = portal.request("assessment_sheet", assessment_id=assessment_id)
    dialog = QDialog(parent)
    dialog.setWindowTitle("Published mark sheet" if sheet["published"] else "Draft mark sheet")
    layout = QVBoxLayout(dialog)
    style_gradebook(dialog)
    dialog.resize(740, 520)
    layout.setContentsMargins(24, 20, 24, 20)
    layout.setSpacing(10)
    heading = "Published marks" if sheet["published"] else "Enter draft marks"
    header = QHBoxLayout()
    header.addWidget(grade_label(heading, "gradeHeading"))
    header.addStretch()
    badge = QLabel("Published" if sheet["published"] else "Draft")
    badge.setObjectName("gradeStatus")
    badge.setProperty("released", sheet["published"])
    header.addWidget(badge)
    layout.addLayout(header)
    layout.addWidget(grade_label(course_text, "gradeSection"))
    layout.addWidget(grade_label(assessment_text, "gradeHint"))
    table = QTableWidget(len(sheet["roster"]), 2)
    format_grade_table(table)
    table.setHorizontalHeaderLabels(["Official student ID", "Mark out of 100"])
    table.horizontalHeader().setStretchLastSection(False)
    table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
    table.setColumnWidth(1, 175)
    original = []
    for i, row in enumerate(sheet["roster"]):
        value = "" if row["mark_percent"] is None else str(row["mark_percent"])
        original.append(value)
        table.setItem(i, 0, fixed(row["student_number"]))
        table.setItem(i, 1, fixed(value) if sheet["published"] else QTableWidgetItem(value))
    table.resizeColumnsToContents()
    layout.addWidget(table)
    count_label = grade_label("", "gradeSection")
    layout.addWidget(count_label)
    def update_count():
        total = table.rowCount()
        entered = sum(bool(table.item(i, 1).text().strip()) for i in range(total))
        count_label.setText(f"Marks entered: {entered} of {total}   |   Unmarked: {total - entered}")
    table.itemChanged.connect(update_count)
    update_count()
    if sheet["published"]:
        layout.addWidget(grade_label(
            "Results have been released. This sheet is read-only.", "gradeHint"
        ))
    if not sheet["published"]:
        layout.addWidget(grade_label(
            "Double-click a mark cell and enter a percentage from 0 to 100. "
            "Leave it blank for ungraded work. Saving keeps marks private. "
            "Reopen the saved sheet to review and release results.", "gradeHint"
        ))
        def submit(publish):
            try:
                changes = []
                for i, old in enumerate(original):
                    value = table.item(i, 1).text().strip()
                    if value != old:
                        changes.append(dict(enrollment_id=sheet["roster"][i]["enrollment_id"], mark_percent=value))
                params = dict(assessment_id=assessment_id, version=sheet["version"])
                if publish:
                    if changes:
                        QMessageBox.information(dialog, "Unsaved marks", "Save the marks, then reopen the sheet to publish.")
                        return
                    answer = QMessageBox.question(dialog, "Release results", "Publish all saved marks for this assessment to their students?")
                    if answer != QMessageBox.StandardButton.Yes:
                        return
                    portal.request("publish_results", **params)
                elif changes:
                    portal.request("save_marks", marks=changes, **params)
                dialog.accept()
            except PortalError as error:
                QMessageBox.warning(dialog, "Gradebook", str(error))
        save = QPushButton("Save draft marks")
        save.clicked.connect(lambda: submit(False))
        publish_button = QPushButton("Release saved marks to students")
        publish_button.setObjectName("releaseResults")
        publish_button.clicked.connect(lambda: submit(True))
        status = grade_label("", "editStatus")
        layout.addWidget(status)

        def update_actions():
            values = [table.item(i, 1).text().strip()
                      for i in range(table.rowCount())]
            dirty = values != original
            saved_marks = any(value != "" for value in original)
            save.setEnabled(dirty)
            publish_button.setEnabled(saved_marks and not dirty)
            if dirty:
                status.setText("Unsaved changes. Save your marks before releasing results.")
            elif saved_marks:
                status.setText("Saved draft. Review the marks before releasing them to students.")
            else:
                status.setText("No marks saved yet. Double-click a mark cell to begin.")

        table.itemChanged.connect(update_actions)
        update_actions()
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(save)
        actions.addWidget(publish_button)
        layout.addLayout(actions)
    dialog.exec()
