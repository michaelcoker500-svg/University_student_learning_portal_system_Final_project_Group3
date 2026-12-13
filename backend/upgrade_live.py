"""Install the live modules into the configured portal database as its owner."""

from getpass import getpass
from pathlib import Path
import psycopg
from psycopg import sql
from .settings import read_connection


def apply(conn, runtime):
    conn.execute("SELECT pg_advisory_xact_lock(hashtext('uslp_live_modules'))")
    if not conn.execute("""SELECT EXISTS(SELECT 1 FROM information_schema.columns
        WHERE table_schema='uslp' AND table_name='students' AND column_name='student_number'
        AND data_type='bigint')""").fetchone()[0]:
        raise ValueError("This update requires the numbered roster in the supplied database backup.")
    conn.execute((Path(__file__).parent / "database/20_live_modules.sql").read_text(encoding="utf-8"))
    from .setup_portal import grant_runtime

    grant_runtime(conn, {"user": runtime, "dbname": conn.info.dbname}, False)
    role = sql.Identifier(runtime)
    conn.execute(
        (Path(__file__).parent / "database/23_academic_operations.sql").read_text(encoding="utf8")
    )
    conn.execute((Path(__file__).parent / "database/24_records.sql").read_text(encoding="utf8"))
    for tab in (
        "drop_requests",
        "final_results",
        "prerequisites",
        "exam_clearance",
        "payment_allocations",
        "installments",
        "teaching_reviews",
    ):
        conn.execute(sql.SQL("GRANT SELECT,INSERT ON uslp.{} TO {}").format(sql.Identifier(tab), role))
        conn.execute(
            sql.SQL("GRANT USAGE ON SEQUENCE uslp.{} TO {}").format(sql.Identifier(tab + "_id_seq"), role)
        )
    for grant in (
        "SELECT,INSERT,UPDATE,DELETE ON uslp.assessment_weights",
        "UPDATE ON uslp.drop_requests,uslp.final_results,uslp.exam_clearance,uslp.teaching_reviews",
        "DELETE ON uslp.prerequisites",
        "SELECT(login_epoch) ON uslp.users",
        "SELECT,INSERT,DELETE ON uslp.import_previews",
        "SELECT,INSERT ON uslp.advising_notes,uslp.surveys,uslp.survey_participation,uslp.survey_responses",
        "USAGE ON SEQUENCE uslp.advising_notes_id_seq,uslp.surveys_id_seq",
        "INSERT,SELECT ON uslp.previous_attempts,uslp.deadline_deliveries",
        "SELECT,DELETE ON uslp.coursework_files",
        "SELECT,INSERT,UPDATE ON uslp.registration_windows,uslp.registration_requests,uslp.calendar_entries,uslp.teaching_log,uslp.phone_codes,uslp.reminder_jobs",
        "INSERT ON uslp.document_history,uslp.operation_history",
        "USAGE ON SEQUENCE uslp.registration_requests_id_seq,uslp.calendar_entries_id_seq,uslp.reminder_jobs_id_seq,uslp.document_history_id_seq,uslp.operation_history_id_seq",
        "SELECT,INSERT,UPDATE,DELETE ON uslp.account_invitations",
        "SELECT,INSERT,UPDATE ON uslp.fee_structures,uslp.assessments,uslp.grades",
        "INSERT,UPDATE(staff_number,first_name,last_name,department_id,email,phone_number,gender,is_active,updated_at,user_id) ON uslp.lecturers",
        "SELECT,INSERT ON uslp.notifications,uslp.notification_reads",
        "INSERT(user_id,student_id) ON uslp.student_accounts",
        "INSERT(user_id,role_id) ON uslp.user_roles",
        "INSERT(username,display_name,is_active),UPDATE(password_hash,display_name) ON uslp.users",
        "INSERT(offering_id,starts_at,ends_at,topic) ON uslp.class_sessions",
        "INSERT(enrollment_id,class_session_id,status,recorded_by),UPDATE(status,recorded_by,correction_reason) ON uslp.attendance",
        "EXECUTE ON PROCEDURE uslp.correct_attendance(bigint,text,bigint,text)",
        "USAGE ON SEQUENCE uslp.fee_structures_id_seq",
        "SELECT,INSERT,UPDATE ON uslp.teaching_resources,uslp.student_submissions,uslp.coursework_files",
        "SELECT,INSERT ON uslp.fee_entries",
        "UPDATE(is_active) ON uslp.users",
        "SELECT ON uslp.class_sessions",
        "INSERT(room),UPDATE(starts_at,ends_at,room,topic,cancelled) ON uslp.class_sessions",
        "USAGE ON SEQUENCE uslp.teaching_resources_id_seq,uslp.student_submissions_id_seq,uslp.fee_entries_id_seq",
        "SELECT,INSERT,UPDATE ON uslp.qr_windows",
        "SELECT,INSERT ON uslp.qr_checkins",
    ):
        conn.execute(sql.SQL("GRANT " + grant + " TO {}").format(role))


def main():
    cfg = read_connection()
    print(f"Updating {cfg['dbname']} on {cfg['host']}:{cfg['port']}")
    owner = input("Database owner [postgres]: ").strip() or "postgres"
    with psycopg.connect(**{**cfg, "user": owner, "password": getpass("Owner password: ")}) as conn:
        apply(conn, cfg["user"])
    with psycopg.connect(**cfg, connect_timeout=5) as check:
        check.execute("SELECT 1 FROM uslp.teaching_resources LIMIT 1")
    print("Live modules ready. Restart the team API.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, psycopg.Error) as exc:
        raise SystemExit(f"Upgrade check failed. {exc}") from None
