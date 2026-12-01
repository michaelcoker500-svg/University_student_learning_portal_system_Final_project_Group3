from getpass import getpass
import psycopg
from backend.setup_portal import add_account, ROLES
from backend.settings import read_connection

config = read_connection()
print("Database:",config["dbname"],"on",config["host"])
config.update(user=input("Database owner [postgres]: ").strip() or "postgres", password=getpass("Owner password: "))
username = input("New portal username: ")
name = input("Display name: ")
print(", ".join(ROLES))
role = input("Type the exact role: ").strip()
profile = None
if role in ("Student","Lecturer"):
    profile = input("Official student number or lecturer staff number: ").strip()
password = getpass("New portal password (12–256 characters): ")
if password != getpass("Confirm portal password: "):
    raise SystemExit("Passwords differ.")
try:
    with psycopg.connect(**config) as conn:
        add_account(conn,username,name,role,password,profile)
except (ValueError,psycopg.Error) as exc:
    raise SystemExit(getattr(getattr(exc,"diag",None),"message_primary",None) or str(exc))
print("Portal account created.")
