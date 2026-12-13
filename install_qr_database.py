from pathlib import Path
from getpass import getpass
import psycopg
from psycopg import sql
from backend.settings import read_connection

cfg = read_connection()
runtime = cfg["user"]
print("Target:",cfg["dbname"],"on",cfg["host"])
cfg.update(user=input("Database owner [postgres]: ") or "postgres",password=getpass("Owner password: "))
with psycopg.connect(**cfg) as c:
    c.execute(Path(__file__).with_name("qr.sql").read_text())
    c.execute(sql.SQL("GRANT SELECT,INSERT,UPDATE ON uslp.qr_windows TO {}").format(sql.Identifier(runtime)))
    c.execute(sql.SQL("GRANT INSERT ON uslp.qr_checkins TO {}").format(sql.Identifier(runtime)))
print("QR metadata installed.")
