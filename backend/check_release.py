"""Read-only service account checks. Does not print database credentials or student records."""

from .settings import read_connection
from .academic_ops import OPERATIONS
import psycopg


def main():
    with psycopg.connect(**read_connection(), connect_timeout=6) as c:
        c.execute("SET TRANSACTION READ ONLY")
        print("Checking", c.info.dbname)
        for table in (
            "drop_requests",
            "assessment_weights",
            "final_results",
            "prerequisites",
            "exam_clearance",
            "payment_allocations",
            "installments",
            "teaching_reviews",
            "registration_windows",
            "registration_requests",
            "calendar_entries",
            "teaching_log",
            "phone_codes",
            "reminder_jobs",
            "advising_notes",
            "surveys",
            "survey_participation",
            "survey_responses",
            "previous_attempts",
            "deadline_deliveries",
            "import_previews",
        ):
            if not c.execute(
                "SELECT has_table_privilege(current_user,%s,'SELECT') AND has_table_privilege(current_user,%s,'INSERT')",
                ("uslp." + table,) * 2,
            ).fetchone()[0]:
                raise SystemExit("Check runtime permissions for " + table)
        for table in ("operation_history", "document_history"):
            if not c.execute(
                "SELECT has_table_privilege(current_user,%s,'INSERT')",
                ("uslp." + table,),
            ).fetchone()[0]:
                raise SystemExit("Missing grant on " + table)
        c.execute("SELECT login_epoch FROM uslp.users LIMIT 0")
        c.execute("SELECT phone_required FROM uslp.qr_windows LIMIT 0")
        c.execute(
            "SELECT archived,assessment_id,max_marks,closed,allow_late,allow_resubmit FROM uslp.teaching_resources LIMIT 0"
        )
        print(
            "Student directory records:",
            c.execute("SELECT count(*) FROM uslp.v_student_directory").fetchone()[0],
        )
        print(
            "Release 24 database checks passed.",
            len(OPERATIONS) + 1,
            "academic and account actions in local code. Start or restart the host.",
        )


if __name__ == "__main__":
    main()
