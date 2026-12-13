"""Group Three QR window. Run python -m frontend.qr_portal from the project root."""
from getpass import getpass
from .portal_client import Portal, PortalError, SAVED_PROFILE, DEFAULT_PROFILE


def main():
    portal = Portal(SAVED_PROFILE if SAVED_PROFILE.is_file() else DEFAULT_PROFILE)
    portal.login(input("Portal username: ").strip(),getpass("Portal password: "))
    try:
        action = input("Choose open, refresh, scan or close: ").strip().lower()
        if action == "scan":
            token = input("Scan QR with a keyboard scanner or paste its decoded text: ").strip()
            print(portal.request("submit_qr_attendance",token=token))
            return
        sid = int(input("Class session ID from Attendance: "))
        if action == "close":
            if input("Mark all remaining eligible students absent? Type CLOSE: ") == "CLOSE":
                print(portal.request("close_qr_session",class_session_id=sid))
            return
        if action not in ("open","refresh"):
            raise ValueError("Choose a listed action.")
        import qrcode
        from PyQt6.QtGui import QImage,QPixmap
        from PyQt6.QtWidgets import QApplication,QLabel
        fields = {"class_session_id":sid,"token_minutes":int(input("Token lifetime in minutes: "))}
        if action == "open":
            fields["present_minutes"] = int(input("Present window in minutes from scheduled start: "))
        operation = "open_qr_session" if action=="open" else "refresh_qr_token"
        result = portal.request(operation,**fields)
        qr = qrcode.QRCode(box_size=8,border=4)
        qr.add_data(result["token"])
        bitmap = qr.make_image().convert("RGB")
        app = QApplication([])
        image = QImage(bitmap.tobytes(),bitmap.width,bitmap.height,bitmap.width*3,QImage.Format.Format_RGB888).copy()
        window = QLabel()
        window.setWindowTitle("Class check-in expires " + result["expires_at"])
        window.setPixmap(QPixmap.fromImage(image))
        window.show()
        app.exec()
    finally:
        portal.logout()


if __name__=="__main__":
    try:
        main()
    except (PortalError,ValueError) as error:
        raise SystemExit(str(error))
