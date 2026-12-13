"""Group 3 Release 26. Close the portal and server, then run this file from the project root."""
from pathlib import Path
import datetime
import os
import tempfile
import sys
import stat

MODULE = '"""Movable, screen-sized attendance tools. The dashboard remains usable."""\nfrom PyQt6.QtCore import Qt, QPoint\nfrom PyQt6.QtGui import QGuiApplication\nfrom PyQt6.QtWidgets import QLabel, QScrollArea, QFrame, QWidget, QVBoxLayout\n\n\nclass MoveHandle(QLabel):\n    def __init__(self, dialog):\n        super().__init__("⠿   Drag to move", dialog)\n        self.setToolTip("Drag this bar to move the window. Double-click to maximise or restore.")\n        self.setAccessibleName("Move " + dialog.windowTitle())\n        self.setCursor(Qt.CursorShape.SizeAllCursor)\n        self.setStyleSheet("background: #173D60; color: white; padding: 6px 12px;"\n                           "border-radius: 5px; font-weight: 600;")\n        self.offset = None\n\n    def mousePressEvent(self, event):\n        if event.button() == Qt.MouseButton.LeftButton:\n            win = self.window()\n            native = win.windowHandle()\n            if native and native.startSystemMove():\n                self.offset = None\n            elif not win.isMaximized():\n                self.offset = event.globalPosition().toPoint() - win.frameGeometry().topLeft()\n            event.accept()\n            return\n        super().mousePressEvent(event)\n\n    def mouseMoveEvent(self, event):\n        if self.offset is not None and event.buttons() & Qt.MouseButton.LeftButton:\n            win = self.window()\n            pos = event.globalPosition().toPoint()\n            area = (QGuiApplication.screenAt(pos) or win.screen()).availableGeometry()\n            dest = pos - self.offset\n            frame = win.frameGeometry()\n            x = max(area.left(), min(dest.x(), area.right() + 1 - frame.width()))\n            y = max(area.top(), min(dest.y(), area.bottom() + 1 - frame.height()))\n            win.move(QPoint(x, y))\n            event.accept()\n            return\n        super().mouseMoveEvent(event)\n\n    def mouseReleaseEvent(self, event):\n        self.offset = None\n        super().mouseReleaseEvent(event)\n\n    def mouseDoubleClickEvent(self, event):\n        if event.button() == Qt.MouseButton.LeftButton:\n            self.offset = None\n            win = self.window()\n            win.showNormal() if win.isMaximized() else win.showMaximized()\n            event.accept()\n\n\ndef frame(dialog, root, content, width, height):\n    dialog.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)\n    dialog.setWindowFlag(Qt.WindowType.WindowMinMaxButtonsHint, True)\n    dialog.setSizeGripEnabled(True)\n    root.addWidget(MoveHandle(dialog))\n    scroll = QScrollArea(dialog)\n    scroll.setFrameShape(QFrame.Shape.NoFrame)\n    scroll.setWidgetResizable(True)\n    scroll.setWidget(content)\n    root.addWidget(scroll, 1)\n    area = (dialog.parentWidget() or dialog).screen().availableGeometry()\n    dialog.resize(min(width, int(area.width() * .92)), min(height, int(area.height() * .86)))\n    dialog.move(area.center() - dialog.rect().center())\n\n\ndef qr_body(dialog, teaching):\n    body = QWidget()\n    layout = QVBoxLayout(body)\n    layout.setContentsMargins(2, 2, 2, 2)\n    frame(dialog, QVBoxLayout(dialog), body, 680 if teaching else 500, 800 if teaching else 330)\n    return layout\n\n\ndef show_tool(page, key, factory):\n    windows = page.__dict__.setdefault("_attendance_tools", {})\n    window = windows.get(key)\n    if window is None:\n        window = windows[key] = factory(page, page.portal)\n        def release(*_):\n            if windows.get(key) is window:\n                windows.pop(key)\n            window.deleteLater()\n        window.finished.connect(release)\n    if window.isMinimized():\n        window.showNormal()\n    else:\n        window.show()\n    window.raise_()\n    window.activateWindow()\n\n\ndef close_tools(page):\n    for window in tuple(getattr(page, "_attendance_tools", {}).values()):\n        window.close()\n'
EDITS = {'backend/qr_attendance.py': [('    return {"attendance_id": aid, "status": status}',
                               '    # Create one unread notice per active assigned lecturer in '
                               'this transaction.\n'
                               '    # Only the successful attendance insert gets here, including '
                               'phone redemption.\n'
                               '    conn.execute(text("""\n'
                               '        INSERT INTO uslp.notifications (recipient_user_id, title, '
                               'message)\n'
                               "        SELECT DISTINCT u.user_id, 'QR attendance · ' || "
                               'initcap(a.status),\n'
                               "               concat(d.first_name, ' ', d.last_name, ' (', "
                               'd.student_number,\n'
                               "                      ') checked in as ', a.status, ' · ', "
                               'c.course_code,\n'
                               "                      ' · ', coalesce(nullif(s.topic, ''), "
                               "'Class'), ' · Session #', s.class_session_id)\n"
                               '        FROM uslp.attendance a\n'
                               '        JOIN uslp.enrollments e ON e.enrollment_id = '
                               'a.enrollment_id\n'
                               '        JOIN uslp.v_student_directory d ON d.student_id = '
                               'e.student_id\n'
                               '        JOIN uslp.class_sessions s ON s.class_session_id = '
                               'a.class_session_id\n'
                               '        JOIN uslp.course_offerings o ON o.offering_id = '
                               's.offering_id\n'
                               '        JOIN uslp.courses c ON c.course_id = o.course_id\n'
                               '        JOIN uslp.teaching_assignments ta ON ta.offering_id = '
                               'o.offering_id\n'
                               '        JOIN uslp.lecturers l ON l.lecturer_id = ta.lecturer_id '
                               'AND l.is_active\n'
                               '        JOIN uslp.users u ON u.user_id = l.user_id AND '
                               'u.is_active\n'
                               '        WHERE a.attendance_id = :id AND u.user_id <> :student\n'
                               '    """), {"id": aid, "student": who.user_id})\n'
                               '    return {"attendance_id": aid, "status": status}')],
 'frontend/portal.py': [('            qr_button.clicked.connect(lambda: QRDialog(self, '
                         'self.portal).exec())',
                         '            from .attendance_windows import show_tool\n'
                         '            qr_button.clicked.connect(lambda: show_tool(self, "qr", '
                         'QRDialog))'),
                        ('        dialog = IntegrationHub(self, self.portal, section)',
                         '        if section == "attendance":\n'
                         '            from .attendance_windows import show_tool\n'
                         '            show_tool(self, section, lambda page, portal: '
                         'IntegrationHub(page, portal, section))\n'
                         '            return\n'
                         '        dialog = IntegrationHub(self, self.portal, section)'),
                        ('    def stop_sync(self):\n        self.sync_stopped = True',
                         '    def stop_sync(self):\n'
                         '        from .attendance_windows import close_tools\n'
                         '        close_tools(self)\n'
                         '        self.sync_stopped = True')],
 'frontend/qr_dialog.py': [('        self.layout_box = QVBoxLayout(self)',
                            '        from .attendance_windows import qr_body\n'
                            '        self.layout_box = qr_body(self, '
                            'session_controls_available(portal.actions))'),
                           ('            self.sessions = QComboBox()',
                            '            self.sessions = QComboBox()\n'
                            '            '
                            'self.sessions.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)\n'
                            '            self.sessions.setMinimumContentsLength(12)\n'
                            '            '
                            'self.sessions.currentTextChanged.connect(self.sessions.setToolTip)'),
                           ('        self.layout_box.addWidget(self.image)',
                            '        self.layout_box.insertWidget(0, self.image)\n'
                            '        self.image.hide()'),
                           ('        self.image.setPixmap(',
                            '        self.image.show()\n        self.image.setPixmap('),
                           ('        self.message.setText(\n            ("Scan on phone',
                            '        from PyQt6.QtWidgets import QScrollArea\n'
                            '        self.findChild(QScrollArea).verticalScrollBar().setValue(0)\n'
                            '        self.message.setText(\n'
                            '            ("Scan on phone')],
 'frontend/integrations.py': [('        root.addWidget(child, 1)',
                               '        if section == "attendance":\n'
                               '            from .attendance_windows import frame\n'
                               '            self.attendance_dialog = child\n'
                               '            frame(self, root, child, 1080, 680)\n'
                               '        else:\n'
                               '            root.addWidget(child, 1)'),
                              ('        self.offering = QComboBox(); self.session = QComboBox()',
                               '        self.offering = QComboBox(); self.session = QComboBox()\n'
                               '        for combo in (self.offering, self.session):\n'
                               '            '
                               'combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)\n'
                               '            combo.setMinimumContentsLength(12)\n'
                               '            combo.currentTextChanged.connect(combo.setToolTip)'),
                              ('        lay.addWidget(self.roster, 1)',
                               '        self.roster.setColumnWidth(0, 160)\n'
                               '        self.roster.setColumnWidth(1, 260)\n'
                               '        self.roster.horizontalHeader().setMinimumSectionSize(135)\n'
                               '        self.roster.verticalHeader().setDefaultSectionSize(max(44, '
                               'self.fontMetrics().height() + 24))\n'
                               '        lay.addWidget(self.roster, 1)'),
                              ('        footer.addStretch(); footer.addWidget(mark_all);',
                               '        refresh = QPushButton("Refresh marks")\n'
                               '        refresh.clicked.connect(self.refresh_marks)\n'
                               '        footer.addWidget(refresh)\n'
                               '        footer.addStretch(); footer.addWidget(mark_all);'),
                              ('            combo = QComboBox(); combo.addItems(self.STATUSES)\n'
                               '            if student.get("status") in self.STATUSES: '
                               'combo.setCurrentText(student["status"])',
                               '            combo = QComboBox(); combo.addItems(self.STATUSES)\n'
                               '            combo.setPlaceholderText("Unmarked")\n'
                               '            combo.setCurrentIndex(-1)\n'
                               '            if student.get("status") in self.STATUSES:\n'
                               '                combo.setCurrentText(student["status"])\n'
                               '            combo.setEnabled(student.get("attendance_id") is None '
                               'and "record_attendance" in self.portal.actions)'),
                              ('    def load_eligible(self, *_):',
                               '    def load_eligible(self, *_, keep_current=False):'),
                              ('        sid = self.session.currentData(); '
                               'self.roster.setRowCount(0); self.eligible = []\n'
                               '        if sid is None: return',
                               '        sid = self.session.currentData()\n'
                               '        if not keep_current or sid is None:\n'
                               '            self.roster.setRowCount(0)\n'
                               '            self.eligible = []\n'
                               '        if sid is None:\n'
                               '            return'),
                              ('        self.eligible = data.get("items", []); '
                               'self.roster.setRowCount(len(self.eligible))',
                               '        self.roster.setRowCount(0)\n'
                               '        self.eligible = data.get("items", []); '
                               'self.roster.setRowCount(len(self.eligible))'),
                              ('            label = f"{item.get(\'starts_at\')} · '
                               "{item.get('topic') or 'Class session'} · "
                               '#{item.get(\'class_session_id\')}"',
                               '            start = str(item.get("starts_at") or "").replace("T", '
                               '" ")[:16]\n'
                               '            label = f"#{item.get(\'class_session_id\')} · '
                               '{item.get(\'topic\') or \'Class session\'} · {start}"'),
                              ('    def mark_all_present(self):\n'
                               '        for r in range(self.roster.rowCount()): '
                               'self.roster.cellWidget(r, 2).setCurrentText("present")',
                               '    def refresh_marks(self):\n'
                               '        if self.session.currentData() is None:\n'
                               '            self.status.setText("Select a session first.")\n'
                               '            return\n'
                               '        pending = {s["enrollment_id"]: self.roster.cellWidget(i, '
                               '2).currentText()\n'
                               '                   for i, s in enumerate(self.eligible) if '
                               's.get("attendance_id") is None}\n'
                               '        self.load_eligible(keep_current=True)\n'
                               '        for i, student in enumerate(self.eligible):\n'
                               '            value = pending.get(student["enrollment_id"])\n'
                               '            if value in self.STATUSES and '
                               'student.get("attendance_id") is None:\n'
                               '                self.roster.cellWidget(i, '
                               '2).setCurrentText(value)\n'
                               '\n'
                               '    def mark_all_present(self):\n'
                               '        for r in range(self.roster.rowCount()):\n'
                               '            combo = self.roster.cellWidget(r, 2)\n'
                               '            if combo.isEnabled():\n'
                               '                combo.setCurrentText("present")'),
                              ('                 for r, s in enumerate(self.eligible) if '
                               's.get("attendance_id") is None]\n'
                               '        if not marks:\n'
                               '            self.status.setText("There are no unmarked students in '
                               'this session."); return',
                               '                 for r, s in enumerate(self.eligible) if '
                               's.get("attendance_id") is None\n'
                               '                 and self.roster.cellWidget(r, 2).currentText() in '
                               'self.STATUSES]\n'
                               '        if not marks:\n'
                               '            self.status.setText("No new marks selected. Choose a '
                               'status or use Mark all present."); return')],
 'frontend/inbox_navigation.py': [('    "attendance update": "attendance",',
                                   '    "attendance update": "attendance",\n'
                                   '    "qr attendance · present": "attendance",\n'
                                   '    "qr attendance · late": "attendance",'),
                                  ('        window = IntegrationHub(dialog, portal, "attendance")',
                                   '        window = IntegrationHub(dialog, portal, "attendance")\n'
                                   '        session = re.search(r" · Session #([0-9]{1,18})$", '
                                   'str(notice.get("message", "")))\n'
                                   '        if session and "attendance_register" in '
                                   'portal.actions:\n'
                                   '            child = window.attendance_dialog\n'
                                   '            child.filter_session.setText(session[1])\n'
                                   '            child.tabs.setCurrentIndex(1)\n'
                                   '            child.load_register()')]}

def write(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(data)
    try:
        if path.exists():
            tmp.chmod(stat.S_IMODE(path.stat().st_mode))
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def main():
    here = Path.cwd()
    if not (here/'main.py').is_file():
        here = Path(__file__).resolve().parent
    if not (here/'main.py').is_file():
        raise ValueError("Run from the project folder containing main.py, frontend and backend.")
    sources = {}
    updates = {}
    module = here/'frontend/attendance_windows.py'
    if module.is_symlink():
        raise ValueError("Unexpected link for attendance_windows.py.")
    if module.exists() and module.read_text(encoding="utf-8-sig") != MODULE:
        raise ValueError("A different attendance_windows.py already exists.")
    if not module.exists():
        sources[module] = None
        updates[module] = MODULE.encode("utf-8")
    for name, changes in EDITS.items():
        path = here/name
        if not path.is_file() or path.is_symlink():
            raise ValueError("Missing or unsupported file: " + name)
        raw = path.read_bytes()
        original = raw.decode("utf-8").replace("\r\n", "\n")
        text = original
        for old, new in changes:
            if text.count(new) == 1:
                continue
            if text.count(old) != 1:
                raise ValueError("Different portal code in " + name + " near " + old.strip()[:62])
            text = text.replace(old, new)
        if text != original:
            sources[path] = raw
            if b"\r\n" in raw:
                text = text.replace("\n", "\r\n")
            updates[path] = text.encode("utf-8")
    if not updates:
        print("Both attendance fixes are already installed.")
        return
    for path, data in updates.items():
        compile(data, str(path), "exec")
    if "--check" in sys.argv:
        print("Compatible. No changes made.")
        return
    backup = Path.home()/"USLP-Backups"/datetime.datetime.now().strftime("Attendance-%Y%m%d-%H%M%S-%f")
    backup.mkdir(parents=True)
    print("Originals saved in", backup)
    for path, raw in sources.items():
        if raw is not None:
            dest = backup/path.relative_to(here)
            dest.parent.mkdir(exist_ok=True)
            dest.write_bytes(raw)
    done = []
    try:
        for path, data in updates.items():
            if (path.read_bytes() if path.exists() else None) != sources[path]:
                raise ValueError("File changed during installation: " + path.name)
            write(path, data)
            done.append(path)
            if path.read_bytes() != data:
                raise ValueError("Could not verify " + path.name)
    except BaseException:
        for path in reversed(done):
            if sources[path] is None:
                path.unlink(missing_ok=True)
            else:
                write(path, sources[path])
        raise
    print("Updated:", ", ".join(str(p.relative_to(here)) for p in done))
    print("Restart the backend and reopen the lecturer portal. No database migration needed.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, SyntaxError) as exc:
        raise SystemExit("Installation stopped. " + str(exc))
