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

except DBAPIError as error:
    print("Failed during:", stage)
    print("SQLSTATE:", getattr(error.orig, "sqlstate", None))
    print("PostgreSQL message:", error.orig.diag.message_primary)
    print("Failing SQL:")
    print(error.statement)

finally:
    engine.dispose()