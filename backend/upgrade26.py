"""Apply once from the existing R24 or R25 host."""

from pathlib import Path
from getpass import getpass
import psycopg
from psycopg import sql
from .settings import read_connection


def apply(c, runtime):
    with c.transaction():
        c.execute("SET LOCAL lock_timeout='5s'")
        c.execute("SELECT pg_advisory_xact_lock(hashtext('uslp_live_modules'))")
        c.execute(
            "SELECT 1 FROM uslp.final_results, uslp.previous_attempts, uslp.qr_windows LIMIT 0"
        )
        c.execute(
            (Path(__file__).parent / "database/26_team.sql").read_text(encoding="utf8")
        )
        for grant in (
            "SELECT, INSERT, UPDATE ON uslp.academic_classes",
            "SELECT, INSERT, UPDATE(left_at,left_by,reason) ON uslp.class_memberships",
            "SELECT,INSERT ON uslp.team_events",
            "SELECT ON uslp.operation_history,uslp.document_history",
            "USAGE ON SEQUENCE uslp.academic_classes_id_seq,uslp.class_memberships_id_seq,uslp.team_events_id_seq",
            "EXECUTE ON FUNCTION uslp.change_access26(bigint,text,text,boolean)",
        ):
            c.execute(
                sql.SQL("GRANT " + grant + " TO {}").format(sql.Identifier(runtime))
            )


if __name__ == "__main__":
    cfg = read_connection()
    print("Target", cfg["dbname"], cfg["host"], cfg["port"])
    if input("Type the exact database name to continue: ") != cfg["dbname"]:
        raise SystemExit("Cancelled")
    with psycopg.connect(
        **{
            **cfg,
            "user": input("Owner [postgres]: ").strip() or "postgres",
            "password": getpass("Owner password: "),
        }
    ) as c:
        apply(c, cfg["user"])
    print("Database update committed. Restart the host.")
