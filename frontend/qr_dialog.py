from datetime import datetime, timedelta, timezone
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)
from .portal_client import PortalError


def minutes(value):
    box = QSpinBox()
    box.setRange(1, 1440)
    box.setValue(value)
    return box


def session_controls_available(actions):
    return "attendance_sessions" in actions and bool(
        {"create_class_session", "attendance_offerings"} <= actions
        or actions.intersection({
            "open_qr_session", "refresh_qr_token", "close_qr_session",
            "lecturer_check_in", "lecturer_check_out",
        })
    )


class QRDialog(QDialog):
    def __init__(self, parent, portal):
        super().__init__(parent)
        self.portal = portal
        self.setWindowTitle("QR attendance")
        from .attendance_windows import qr_body
        self.layout_box = qr_body(self, session_controls_available(portal.actions))
        self.form = QFormLayout()
        self.layout_box.addLayout(self.form)
        self.image = QLabel()
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.layout_box.insertWidget(0, self.image)
        self.image.hide()
        self.message = QLabel()
        self.message.setTextFormat(Qt.TextFormat.PlainText)
        self.message.setWordWrap(True)
        self.layout_box.addWidget(self.message)
        if session_controls_available(portal.actions):
            self.sessions = QComboBox()
            self.sessions.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            self.sessions.setMinimumContentsLength(12)
            self.sessions.currentTextChanged.connect(self.sessions.setToolTip)
            self.form.addRow("Class session", self.sessions)
            self.present = minutes(5)
            self.lifetime = minutes(10)
            self.form.addRow("Present window from class start (minutes)", self.present)
            self.form.addRow("Code lifetime (minutes)", self.lifetime)
            self.rotation = QTimer(self)
            self.rotation.setTimerType(Qt.TimerType.PreciseTimer)
            self.rotation.setSingleShot(True)
            self.rotation.timeout.connect(self.expire_code)
            self.finished.connect(lambda *_: self.rotation.stop())
            self.sessions.currentIndexChanged.connect(lambda *_: self.rotation.stop())
            if "lecturer_check_in" in portal.actions:
                self.button("Lecturer check-in", lambda: self.teaching("lecturer_check_in"))
            if "lecturer_check_out" in portal.actions:
                self.button("Lecturer check-out", lambda: self.teaching("lecturer_check_out"))
            if "open_qr_session" in portal.actions:
                self.button("Open new QR window", lambda: self.display(False))
            if "refresh_qr_token" in portal.actions:
                self.button("Refresh existing QR code", lambda: self.display(True))
            if {"create_class_session", "attendance_offerings"} <= portal.actions:
                self.button("Create class session…", self.create)
            if "close_qr_session" in portal.actions:
                self.button("Close attendance…", self.close_session)
            self.sessions.currentIndexChanged.connect(self.image.clear)
            self.sessions.currentIndexChanged.connect(self.message.clear)
            self.button("Reload class list", self.load_sessions)
            self.run(self.load_sessions)
        if "submit_qr_attendance" in portal.actions:
            self.token = QLineEdit()
            self.token.setPlaceholderText("Enter phone code or scan a desktop QR")
            self.form.addRow("Class QR code", self.token)
            self.button("Check in", self.submit)
            self.token.returnPressed.connect(lambda: self.run(self.submit))
            self.button("Scan with camera…", self.camera)
        self.button("Done", self.accept)

    def button(self, title, callback):
        b = QPushButton(title)
        b.setAutoDefault(False)
        b.clicked.connect(lambda: self.run(callback))
        self.layout_box.addWidget(b)

    def run(self, callback):
        try:
            callback()
        except (PortalError, ImportError, ValueError) as exc:
            self.message.setText(str(exc))

    def items(self, operation):
        offset = 0
        while offset is not None:
            page = self.portal.request(operation, limit=200, offset=offset)
            yield from page["items"]
            offset = page["next_offset"]

    def load_sessions(self):
        previous = self.sessions.currentData()
        now = datetime.now(timezone.utc)
        self.sessions.clear()
        current_index = -1
        for row in self.items("attendance_sessions"):
            sid = row["class_session_id"]
            if current_index < 0 and datetime.fromisoformat(
                row["starts_at"]
            ) <= now < datetime.fromisoformat(row["ends_at"]):
                current_index = self.sessions.count()
            self.sessions.addItem(
                f"{sid} · {row['course_code']} · {row['topic']} · {row['starts_at']}", sid
            )
        previous_index = self.sessions.findData(previous)
        if previous_index >= 0:
            self.sessions.setCurrentIndex(previous_index)
        elif current_index >= 0:
            self.sessions.setCurrentIndex(current_index)
        if not self.sessions.count():
            self.message.setText("Create a class session for an assigned offering.")

    def create(self):
        box = QDialog(self)
        box.setWindowTitle("Start a class session now")
        form = QFormLayout(box)
        offers = QComboBox()
        today = datetime.now(timezone.utc).date().isoformat()
        for row in self.items("attendance_offerings"):
            if row["starts_on"] <= today <= row["ends_on"]:
                offers.addItem(
                    f"#{row['offering_id']} · {row['course_code']} · {row['course_title']} · {row['semester_name']}",
                    row["offering_id"],
                )
        if not offers.count():
            raise ValueError("No current course offering is available to this account.")
        topic, duration = QLineEdit(), minutes(30)
        form.addRow("Offering", offers)
        form.addRow("Class topic", topic)
        form.addRow("Duration (minutes)", duration)
        save = QPushButton("Create session")
        form.addRow(save)
        save.clicked.connect(box.accept)
        if box.exec() != QDialog.DialogCode.Accepted:
            return
        now = datetime.now(timezone.utc)
        r = self.portal.request(
            "create_class_session",
            offering_id=offers.currentData(),
            topic=topic.text().strip(),
            starts_at=now.isoformat(),
            ends_at=(now + timedelta(minutes=duration.value())).isoformat(),
        )
        self.load_sessions()
        self.sessions.setCurrentIndex(self.sessions.findData(r["class_session_id"]))
        self.message.setText("Class session created. Choose Open new QR window.")

    def teaching(self, action):
        sid = self.sessions.currentData()
        if sid is None:
            raise ValueError("Select your class session.")
        self.portal.request(action, class_session_id=sid)
        self.message.setText(
            "Lecturer check-in saved." if action == "lecturer_check_in" else "Lecturer check-out saved."
        )

    def display(self, refresh):
        import qrcode

        sid = self.sessions.currentData()
        if sid is None:
            raise ValueError("Choose a class session.")
        fields = dict(class_session_id=sid, token_minutes=self.lifetime.value())
        if not refresh:
            fields["present_minutes"] = self.present.value()
        r = self.portal.request("refresh_qr_token" if refresh else "open_qr_session", **fields)
        self.rotation.stop()
        self.rotate_mobile = r["token"].startswith("https:") and "refresh_qr_token" in self.portal.actions
        expiry = datetime.fromisoformat(r["expires_at"])
        remaining = (expiry - datetime.now(timezone.utc)).total_seconds()
        if remaining <= 0:
            self.image.clear()
            raise ValueError("The returned QR code has expired. Check the class time and device clock.")
        self.rotation.start(max(1, int(remaining * 1000)))
        bitmap = qrcode.make(r["token"]).convert("RGB")
        image = QImage(
            bitmap.tobytes(), bitmap.width, bitmap.height, bitmap.width * 3, QImage.Format.Format_RGB888
        ).copy()
        self.image.show()
        self.image.setPixmap(
            QPixmap.fromImage(image).scaled(350, 350, Qt.AspectRatioMode.KeepAspectRatio)
        )
        from PyQt6.QtWidgets import QScrollArea
        self.findChild(QScrollArea).verticalScrollBar().setValue(0)
        self.message.setText(
            ("Scan on phone · " if r["token"].startswith("https:") else "")
            + f"Session {sid} · code expires {r['expires_at']}"
        )

    def expire_code(self):
        self.image.clear()
        self.message.setText("QR code expired.")
        if self.isVisible() and self.rotate_mobile:
            self.run(lambda: self.display(True))

    def close_session(self):
        sid = self.sessions.currentData()
        if sid is None:
            return
        if (
            QMessageBox.question(
                self,
                "Close attendance",
                f"Mark remaining eligible students absent for session {sid}?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            == QMessageBox.StandardButton.Yes
        ):
            r = self.portal.request("close_qr_session", class_session_id=sid)
            self.rotation.stop()
            self.image.clear()
            self.message.setText(f"Closed. Absences recorded: {r['absent_added']}")

    def submit(self):
        r = self.portal.request("submit_qr_attendance", token=self.token.text().strip())
        self.token.clear()
        self.message.setText(f"Checked in: {r['status']} · Attendance ID {r['attendance_id']}")

    def camera(self):
        try:
            import cv2
        except ImportError:
            raise ValueError("Install opencv-python for camera scanning, or use the QR text field.")
        cam = cv2.VideoCapture(0)
        try:
            if not cam.isOpened():
                raise ValueError("Camera unavailable. Check camera access or use the QR text field.")
            box = QDialog(self)
            box.setWindowTitle("Scan the lecturer’s QR code")
            layout = QVBoxLayout(box)
            view = QLabel("Point the camera at the QR code.")
            layout.addWidget(view)
            detector = cv2.QRCodeDetector()
            timer = QTimer(box)

            def frame():
                ok, picture = cam.read()
                if not ok:
                    view.setText("Camera frame unavailable. Close this window to use the text field.")
                    return
                rgb = cv2.cvtColor(picture, cv2.COLOR_BGR2RGB)
                h, w, _ = rgb.shape
                img = QImage(rgb.data, w, h, rgb.strides[0], QImage.Format.Format_RGB888).copy()
                view.setPixmap(QPixmap.fromImage(img).scaledToWidth(480))
                token, _, _ = detector.detectAndDecode(picture)
                if token:
                    self.token.setText(token)
                    box.accept()

            def safe_frame():
                try:
                    frame()
                except (cv2.error, UnicodeError):
                    timer.stop()
                    view.setText(
                        "Unable to read this image. Close this dialog and retry or paste the code."
                    )

            timer.timeout.connect(safe_frame)
            timer.start(100)
            box.exec()
            timer.stop()
        finally:
            cam.release()
        if self.token.text():
            self.message.setText("Press Check in to submit the displayed code.")
