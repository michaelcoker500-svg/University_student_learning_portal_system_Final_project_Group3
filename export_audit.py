import csv
from pathlib import Path
import psycopg
from backend.settings import read_connection

with psycopg.connect(**read_connection()) as conn:
    conn.execute("SET TRANSACTION READ ONLY")
    cur = conn.execute(Path(__file__).with_name("qr_schema_audit.sql").read_text())
    with open("uslp-schema-audit.csv","w",encoding="utf-8-sig",newline="") as output:
        writer = csv.writer(output)
        writer.writerow([c.name for c in cur.description])
        writer.writerows(cur)
print("Saved uslp-schema-audit.csv")
