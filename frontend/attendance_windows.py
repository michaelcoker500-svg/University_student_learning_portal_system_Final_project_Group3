"""Movable, screen-sized attendance tools. The dashboard remains usable."""
from PyQt6.QtCore import Qt, QPoint
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QLabel, QScrollArea, QFrame, QWidget, QVBoxLayout


class MoveHandle(QLabel):
    def __init__(self, dialog):
        super().__init__("⠿   Drag to move", dialog)
        self.setToolTip("Drag this bar to move the window. Double-click to maximise or restore.")
        self.setAccessibleName("Move " + dialog.windowTitle())
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.setStyleSheet("background: #173D60; color: white; padding: 6px 12px;"
                           "border-radius: 5px; font-weight: 600;")
        self.offset = None

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            win = self.window()
            native = win.windowHandle()
            if native and native.startSystemMove():
                self.offset = None
            elif not win.isMaximized():
                self.offset = event.globalPosition().toPoint() - win.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            win = self.window()
            pos = event.globalPosition().toPoint()
            area = (QGuiApplication.screenAt(pos) or win.screen()).availableGeometry()
            dest = pos - self.offset
            frame = win.frameGeometry()
            x = max(area.left(), min(dest.x(), area.right() + 1 - frame.width()))
            y = max(area.top(), min(dest.y(), area.bottom() + 1 - frame.height()))
            win.move(QPoint(x, y))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self.offset = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.offset = None
            win = self.window()
            win.showNormal() if win.isMaximized() else win.showMaximized()
            event.accept()


def frame(dialog, root, content, width, height):
    dialog.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
    dialog.setWindowFlag(Qt.WindowType.WindowMinMaxButtonsHint, True)
    dialog.setSizeGripEnabled(True)
    root.addWidget(MoveHandle(dialog))
    scroll = QScrollArea(dialog)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setWidgetResizable(True)
    scroll.setWidget(content)
    root.addWidget(scroll, 1)
    area = (dialog.parentWidget() or dialog).screen().availableGeometry()
    dialog.resize(min(width, int(area.width() * .92)), min(height, int(area.height() * .86)))
    dialog.move(area.center() - dialog.rect().center())


def qr_body(dialog, teaching):
    body = QWidget()
    layout = QVBoxLayout(body)
    layout.setContentsMargins(2, 2, 2, 2)
    frame(dialog, QVBoxLayout(dialog), body, 680 if teaching else 500, 800 if teaching else 330)
    return layout


def show_tool(page, key, factory):
    windows = page.__dict__.setdefault("_attendance_tools", {})
    window = windows.get(key)
    if window is None:
        window = windows[key] = factory(page, page.portal)
        def release(*_):
            if windows.get(key) is window:
                windows.pop(key)
            window.deleteLater()
        window.finished.connect(release)
    if window.isMinimized():
        window.showNormal()
    else:
        window.show()
    window.raise_()
    window.activateWindow()


def close_tools(page):
    for window in tuple(getattr(page, "_attendance_tools", {}).values()):
        window.close()
