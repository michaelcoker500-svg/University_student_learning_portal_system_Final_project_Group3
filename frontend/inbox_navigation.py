"""Portal inbox navigation and accessible record selection."""
import re
from PyQt6.QtCore import QObject, QEvent, Qt
from PyQt6.QtGui import QShortcut, QKeySequence
from PyQt6.QtWidgets import (QApplication, QListWidget, QTableWidget, QHeaderView,
                             QPushButton, QPlainTextEdit, QHBoxLayout, QLabel)
from .live_modules import LiveWindow, PAGES

STYLE = """
QTableWidget, QListWidget {
    outline: none;
    selection-background-color: #175A91;
    selection-color: white;
    show-decoration-selected: 1;
}
QTableWidget::item:selected, QListWidget::item:selected,
QTableWidget::item:selected:!active, QListWidget::item:selected:!active,
QTableWidget::item:selected:hover, QListWidget::item:selected:hover {
    background: #175A91;
    color: white;
    border-radius: 0px;
}
"""


class SelectionStyle(QObject):
    def eventFilter(self, obj, event):
        if isinstance(obj, (QTableWidget, QListWidget)) and event.type() == QEvent.Type.Show:
            if STYLE not in obj.styleSheet():
                if isinstance(obj, QTableWidget):
                    # A weekly timetable cell is a time slot, not an entire record.
                    if getattr(obj.window(), "weekly", None) is not obj:
                        obj.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
                obj.setStyleSheet(obj.styleSheet() + STYLE)
        return False


def enter_on(widget, callback):
    for key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
        shortcut = QShortcut(QKeySequence(key), widget)
        shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
        shortcut.activated.connect(callback)


def setup_dashboard(page):
    app = QApplication.instance()
    if not hasattr(app, "_record_selection"):
        app._record_selection = SelectionStyle(app)
        app.installEventFilter(app._record_selection)
    if page.portal.preview:
        return
    notices = page.notification_list

    def follow(item):
        # Save the ID before opening the dialog. Background polling replaces list items.
        ident = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        if ident is not None:
            page.open_notifications(focus_id=ident)

    notices.itemClicked.connect(follow)
    enter_on(notices, lambda: follow(notices.currentItem()))


ROUTES = {
    "assignment published or updated": "assignment",
    "assignment draft saved": "assignment",
    "g3 practice assignment": "assignment",
    "learning material published or updated": "material",
    "assignment submitted": "submission",
    "g3 practice submission": "submission",
    "feedback available": "submission",
    "class scheduled": "timetable",
    "class updated": "timetable",
    "class cancelled": "timetable",
    "finance update": "finance",
    "attendance update": "attendance",
    "qr attendance · present": "attendance",
    "qr attendance · late": "attendance",
    "results published": "gradebook",
    "course result released": "transcript",
    "registration approved": "my_registrations",
    "registration rejected": "my_registrations",
    "drop request approved": "my_drops",
    "drop request rejected": "my_drops",
    "class allocation": "list_classes",
    "enrolment confirmed": "enrolment",
    "enrolment withdrawn": "enrolment",
}


def match_record(kind, message, records):
    parts = message.split(" · ")
    if len(parts) < 2 or kind not in ("assignment", "submission", "material", "timetable"):
        return None
    code, title = parts[:2]
    submission = re.fullmatch(r"Submission #(\d+)", parts[-1])
    if kind == "submission" and not submission:
        return None
    if kind == "timetable":
        # Topics can repeat. Open the schedule without picking an arbitrary session.
        return None
    matches = [i for i, rec in enumerate(records)
               if rec.get("course_code") == code and rec.get("title") == title
               and (kind != "submission" or str(rec.get("id")) == submission[1])]
    return matches[0] if len(matches) == 1 else None


def show_section(page, dialog, box, notice):
    kind = ROUTES.get(str(notice.get("title")).strip().casefold())
    portal = box.portal
    if not kind:
        box.status.setText("Full message below. This notice has no linked section.")
        return
    if kind == "enrolment":
        dialog.accept()
        page.open_page(3)
        return
    required = {"attendance": "attendance_snapshot", "gradebook": "gradebook"}
    permission = PAGES[kind][1] if kind in PAGES else required.get(kind, kind)
    if permission not in portal.actions:
        box.status.setText("This section is unavailable for this account. Full message below.")
        return
    if kind in ("transcript", "my_registrations", "my_drops"):
        from .academic_services import launch
        launch(box, kind)
        return
    if kind == "gradebook":
        from .gradebook import open_gradebook
        open_gradebook(dialog, portal)
        return
    if kind == "list_classes":
        from .classes26 import Classes
        window = Classes(dialog, portal)
    elif kind == "attendance":
        from .integrations import IntegrationHub
        window = IntegrationHub(dialog, portal, "attendance")
        session = re.search(r" · Session #([0-9]{1,18})$", str(notice.get("message", "")))
        if session and "attendance_register" in portal.actions:
            child = window.attendance_dialog
            child.filter_session.setText(session[1])
            child.tabs.setCurrentIndex(1)
            child.load_register()
    else:
        window = LiveWindow(dialog, portal, kind)
        if not window.stale:
            index = match_record(kind, str(notice.get("message")), window.records)
            if index is not None:
                window.table.selectRow(index)
                window.table.scrollToItem(window.table.item(index, 0))
            elif kind in ("assignment", "submission", "material"):
                box.status.setText("No unique match on the first page. Use the section to browse records.")
    back = QPushButton("Back to notifications")
    back.setAutoDefault(False)
    back.clicked.connect(window.reject)
    window.layout().insertWidget(0, back, 0, Qt.AlignmentFlag.AlignLeft)
    try:
        window.exec()
    finally:
        window.deleteLater()


def wire_inbox(page, dialog, focus_id=None):
    box = dialog.notification_dialog
    area = dialog.screen().availableGeometry()
    dialog.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
    dialog.setSizeGripEnabled(True)
    dialog.resize(min(1100, int(area.width() * .94)), min(630, int(area.height() * .88)))
    if box.portal.preview:
        return
    table = box.table
    table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
    table.setHorizontalScrollMode(QTableWidget.ScrollMode.ScrollPerPixel)
    table.verticalHeader().setDefaultSectionSize(max(41, table.fontMetrics().height() + 20))
    header = table.horizontalHeader()
    header.setStretchLastSection(False)
    header.setMinimumSectionSize(68)
    compact = dialog.width() < 960
    sizes = (68, 193, 200, 155, 92) if compact else (70, 254, 332, 225, 104)
    for col, size in enumerate(sizes):
        table.setColumnWidth(col, size)
    header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
    table.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
    detail = QPlainTextEdit()
    detail.setObjectName("notificationDetail")
    detail.setReadOnly(True)
    detail.setAccessibleName("Full notification")
    detail.setPlaceholderText("Click a notification to read it and open its section.")
    detail.setFixedHeight(max(92, detail.fontMetrics().height() * 5 + 12))
    controls = QHBoxLayout()
    controls.addWidget(QLabel("Click a row or press Enter to open its section."), 1)
    button = QPushButton("Open selected")
    button.setAutoDefault(False)
    controls.addWidget(button)
    box.layout.insertWidget(2, detail)
    box.layout.insertLayout(3, controls)

    def selected():
        row = table.currentRow()
        cell = table.item(row, 0) if row >= 0 else None
        if cell and cell.isSelected() and cell.text().isascii() and cell.text().isdigit():
            return getattr(box, "items", {}).get(int(cell.text()))
        return None

    def preview():
        notice = selected()
        table.setProperty("inbox_id", str(notice.get("id")) if notice else "")
        button.setEnabled(bool(notice))
        text = "" if not notice else "{}   •   {}\n{}".format(
            notice.get("title", ""), notice.get("created_at", ""), notice.get("message", ""))
        if text != detail.toPlainText():
            detail.setPlainText(text)

    def follow():
        notice = selected()
        if not notice or getattr(box, "_opening", False):
            return
        box._opening = True
        try:
            preview()
            box.status.clear()
            if not notice.get("read_at"):
                result = box.call("mark_notifications_read", id=notice["id"])
                if result is not None:
                    box.load()
                    locate(notice["id"])
                else:
                    return
            show_section(page, dialog, box, notice)
        finally:
            box._opening = False

    def locate(ident):
        for row in range(table.rowCount()):
            item = table.item(row, 0)
            if item and item.text() == str(ident):
                table.selectRow(row)
                table.scrollToItem(item)
                preview()
                return True
        return False

    # Keep refresh and pagination from silently selecting another message at the same index.
    def validate_selection(cell):
        if cell.column() == 0:
            if cell.row() == table.currentRow() and cell.text() != table.property("inbox_id"):
                table.clearSelection()
                table.setCurrentCell(-1, -1)
            preview()

    table.itemSelectionChanged.connect(preview)
    table.itemChanged.connect(validate_selection)
    table.cellClicked.connect(lambda row, column: follow())
    enter_on(table, follow)
    button.clicked.connect(follow)
    preview()
    if focus_id is not None and not locate(focus_id) and not box.status.text():
        box.status.setText("That notification is no longer on this page. Try Older.")
