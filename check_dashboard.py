from getpass import getpass

from sqlalchemy.exc import DBAPIError

from backend.portal_service import PortalService
from backend.settings import make_engine, read_connection


engine = make_engine(read_connection())
service = PortalService(engine)
stage = "Sign-in"

try:
    username = input("Portal username: ").strip()
    password = getpass("Portal password: ")
    login = service.login(username, password)
    print("Sign-in OK")

    stage = "Dashboard snapshot"
    service.request("snapshot", login["token"], {})
    print("Dashboard snapshot OK")
    stage = "Lecturer directory"
    directory = service.request("list_lecturers", login["token"], {})
    print("Lecturer totals:", directory["totals"])
    print("Lecturer rows returned:", len(directory["lecturers"]))

    if directory["lecturers"]:
        stage = "Lecturer profile"
        first = directory["lecturers"][0]
        detail = service.request("get_lecturer", login["token"], {"id": first["id"]})
        print("Profile loaded for:", detail["lecturer"]["staff_number"])
        print("Offerings returned:", len(detail["offerings"]))
except DBAPIError as error:
    print("Failed during:", stage)
    print("SQLSTATE:", getattr(error.orig, "sqlstate", None))
    print("PostgreSQL message:", error.orig.diag.message_primary)
    print("Failing SQL:")
    print(error.statement)

finally:
    engine.dispose()