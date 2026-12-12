"""Create the standalone teaching database once. Never reset an existing database."""
from pathlib import Path
from getpass import getpass
import psycopg

HERE = Path(__file__).resolve().parent
DB = "uslp_group3_exam"

def build(port, user, password):
    cfg = dict(host="127.0.0.1", port=int(port), user=user,
               password=password, autocommit=True, connect_timeout=8)
    with psycopg.connect(**cfg, dbname="postgres") as conn:
        if conn.info.server_version < 160000:
            raise ValueError("Use PostgreSQL 16 or newer for the exam build.")
        if conn.execute("SELECT 1 FROM pg_database WHERE datname=%s", (DB,)).fetchone():
            raise ValueError("uslp_group3_exam already exists. No changes made. Check the existing build in pgAdmin.")
        conn.execute((HERE / "00_database.sql").read_text(encoding="utf8"))
    with psycopg.connect(**cfg, dbname=DB) as conn:
        conn.add_notice_handler(lambda diag: print(diag.message_primary))
        for path in sorted(HERE.glob("0*.sql")):
            if path.name not in ("01_schema.sql","01b_integrity.sql","02_sample.sql",
                                  "03_queries.sql","04_transactions.sql","05_tests.sql",
                                  "06_inventory.sql","07_normalization.sql"):
                continue
            print("Running", path.name, flush=True)
            with conn.cursor() as cur:
                cur.execute(path.read_text(encoding="utf8"))
                while True:
                    if cur.description:
                        print(" | ".join(col.name for col in cur.description))
                        for row in cur.fetchall():
                            print(" | ".join(str(x) if x is not None else "NULL" for x in row))
                    if not cur.nextset():
                        break
        if conn.execute("SELECT count(*) FROM uslp.students").fetchone()[0] != 4:
            raise ValueError("Unexpected roster. Check the exam database.")
    print("Exam build complete. Use rehearse.py for the GUI.")

if __name__ == "__main__":
    try:
        build(input("Local PostgreSQL port [5432] ").strip() or 5432,
              input("Local database owner [postgres] ").strip() or "postgres",
              getpass("PostgreSQL owner password "))
    except (ValueError, psycopg.Error) as err:
        raise SystemExit(f"Stopped. {err}") from err
