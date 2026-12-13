from datetime import datetime, timedelta, timezone
from getpass import getpass

from frontend.portal_client import DEFAULT_PROFILE, SAVED_PROFILE, Portal, PortalError


def main():
    profile = SAVED_PROFILE if SAVED_PROFILE.is_file() else DEFAULT_PROFILE
    portal = Portal(profile)
    portal.login("umar.kanu", getpass("Mr Kanu's portal password: "))

    try:
        if "create_class_session" not in portal.actions:
            print("Signed in, but the service did not offer Create Class Session.")
            print("Attendance actions available to Mr Kanu:")
            print(sorted(a for a in portal.actions if "attendance" in a or "session" in a))
            return

        offering = int(input("Numeric offering ID assigned to Mr Kanu: "))
        now = datetime.now(timezone.utc)
        result = portal.request(
            "create_class_session",
            offering_id=offering,
            starts_at=(now - timedelta(minutes=1)).isoformat(),
            ends_at=(now + timedelta(minutes=30)).isoformat(),
            topic="QR attendance test",
        )
        print("Your CLASS SESSION ID is:", result["class_session_id"])
    finally:
        portal.logout()


if __name__ == "__main__":
    try:
        main()
    except (PortalError, ValueError) as error:
        print("Could not start the test session:", error)