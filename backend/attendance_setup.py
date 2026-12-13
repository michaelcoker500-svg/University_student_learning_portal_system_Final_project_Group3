"""Check Stage 7 on the configured backend. --sql prints one-time owner SQL for pgAdmin."""

import argparse

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from .settings import make_engine, read_connection

READ_COLUMNS = {
    "class_sessions": "class_session_id offering_id starts_at ends_at topic",
    "attendance": "attendance_id enrollment_id class_session_id status updated_at created_at",
    "course_offerings": "offering_id course_id semester_id",
    "courses": "course_id course_code course_title",
    "semesters": "semester_id semester_name academic_session_id starts_on ends_on",
    "academic_sessions": "academic_session_id session_name",
    "enrollments": "enrollment_id student_id offering_id status enrolled_on",
    "teaching_assignments": "offering_id lecturer_id", "student_accounts": "student_id user_id",
    "lecturers": "lecturer_id user_id is_active",
    "v_student_directory": "student_id student_number first_name last_name",
    "audit_logs": "audit_id occurred_at actor_user_id database_user table_name record_key operation old_data new_data",
    "users": "user_id username",
}
WRITE_COLUMNS = {
    "class_sessions": {"INSERT": "offering_id starts_at ends_at topic"},
    "attendance": {"INSERT": "enrollment_id class_session_id status recorded_by",
                   "UPDATE": "status recorded_by correction_reason"},
    "audit_logs": {"INSERT": "actor_user_id table_name record_key operation old_data new_data"},
}
# The existing trigger functions take row locks in these tables.
ROW_LOCKS = {"semesters": "semester_name", "course_offerings": "enrollment_open",
             "enrollments": "status", "class_sessions": "topic"}
PROCS = ("uslp.record_attendance(bigint,bigint,text,bigint)",
         "uslp.correct_attendance(bigint,text,bigint,text)")
IDENTITIES = {"attendance": "attendance_id", "audit_logs": "audit_id", "class_sessions": "class_session_id"}
TRIGGERS = {"class_sessions": ("class_session_rules", "audit_class_sessions"),
            "attendance": ("attendance_rules", "attendance_updated", "audit_attendance")}
UNIQUES = {"class_sessions": ("offering_id", "starts_at"),
           "attendance": ("enrollment_id", "class_session_id")}

STUDENT_GRANT = """INSERT INTO uslp.permissions(permission_code,description)
SELECT 'attendance.view_own','View personal attendance history'
WHERE NOT EXISTS (SELECT 1 FROM uslp.permissions WHERE permission_code='attendance.view_own')
ON CONFLICT (permission_code) DO NOTHING;
INSERT INTO uslp.role_permissions(role_id,permission_id)
SELECT r.role_id,p.permission_id FROM uslp.roles r CROSS JOIN uslp.permissions p
WHERE r.role_name='Student' AND p.permission_code='attendance.view_own'
ON CONFLICT DO NOTHING;"""


def scalar(conn, sql, **params):
    return conn.execute(text(sql), params).scalar_one()


def owner_sql(conn):
    # Quote the actual PostgreSQL service login. No credentials appear in the output.
    role = scalar(conn, "SELECT quote_ident(current_user)")
    lines = ["BEGIN;", STUDENT_GRANT]
    for table, columns in READ_COLUMNS.items():
        cols = ", ".join(columns.split())
        lines.append(f"GRANT SELECT ({cols}) ON uslp.{table} TO {role};")
    for table, grants in WRITE_COLUMNS.items():
        for privilege, columns in grants.items():
            cols = ", ".join(columns.split())
            lines.append(f"GRANT {privilege} ({cols}) ON uslp.{table} TO {role};")
    for table, col in ROW_LOCKS.items():
        if not scalar(conn, "SELECT has_any_column_privilege(current_user,:rel,'UPDATE')", rel="uslp."+table):
            lines.append(f"GRANT UPDATE ({col}) ON uslp.{table} TO {role};")
    for table, col in IDENTITIES.items():
        seq = scalar(conn, "SELECT pg_get_serial_sequence(:rel,:col)", rel="uslp."+table, col=col)
        if seq:
            lines.append(f"GRANT USAGE ON SEQUENCE {seq} TO {role};")
    for proc in PROCS:
        lines.append(f"GRANT EXECUTE ON PROCEDURE {proc} TO {role};")
    lines.append("COMMIT;")
    return "\n".join(lines)


def check(conn):
    problems = []
    def need(ok, message):
        if not ok:
            problems.append(message)

    required = set(READ_COLUMNS) | {"v_attendance_summary", "roles", "permissions", "role_permissions"}
    missing = [t for t in sorted(required) if not scalar(conn, "SELECT to_regclass(:rel) IS NOT NULL", rel="uslp."+t)]
    missing.extend(p for p in PROCS if not scalar(conn, "SELECT to_regprocedure(:proc) IS NOT NULL", proc=p))
    if missing:
        return ["Missing database object: " + value for value in missing]
    for table, names in TRIGGERS.items():
        for name in names:
            need(scalar(conn, """SELECT EXISTS(SELECT 1 FROM pg_trigger WHERE tgrelid=to_regclass(:rel)
                        AND tgname=:name AND tgenabled IN ('O','A'))""", rel="uslp."+table, name=name),
                 f"Check trigger uslp.{table}.{name}")
    for table, names in UNIQUES.items():
        need(scalar(conn, """SELECT EXISTS(SELECT 1 FROM pg_constraint c
             WHERE c.conrelid=to_regclass(:rel) AND c.contype IN ('u','p') AND
             (SELECT array_agg(a.attname::text ORDER BY a.attname) FROM unnest(c.conkey) AS k(n)
              JOIN pg_attribute a ON a.attrelid=c.conrelid AND a.attnum=k.n)=CAST(:cols AS text[]))""",
             rel="uslp."+table, cols=sorted(names)), "Check unique constraint on " + table + str(names))
    for table, columns in READ_COLUMNS.items():
        for col in columns.split():
            need(scalar(conn, "SELECT has_column_privilege(current_user,:rel,:col,'SELECT')",
                        rel="uslp."+table, col=col), f"Missing SELECT on {table}.{col}")
    for table, grants in WRITE_COLUMNS.items():
        for privilege, cols in grants.items():
            for col in cols.split():
                need(scalar(conn, "SELECT has_column_privilege(current_user,:rel,:col,:priv)",
                            rel="uslp."+table, col=col, priv=privilege), f"Missing {privilege} on {table}.{col}")
    for table in ROW_LOCKS:
        need(scalar(conn, "SELECT has_any_column_privilege(current_user,:rel,'UPDATE')", rel="uslp."+table),
             f"Missing row-lock permission on uslp.{table}")
    for table, col in IDENTITIES.items():
        need(scalar(conn, """SELECT has_sequence_privilege(current_user,
                        pg_get_serial_sequence(:rel,:col),'USAGE')""", rel="uslp."+table, col=col),
             f"Missing identity sequence access for uslp.{table}")
    for proc in PROCS:
        need(scalar(conn, "SELECT has_function_privilege(current_user,:proc,'EXECUTE')", proc=proc),
             "Missing EXECUTE on " + proc)
    need(scalar(conn, """SELECT EXISTS(SELECT 1 FROM uslp.roles r JOIN uslp.role_permissions rp USING(role_id)
                        JOIN uslp.permissions p USING(permission_id) WHERE r.role_name='Student'
                        AND p.permission_code='attendance.view_own')"""), "Missing Student attendance.view_own grant")
    if not problems:
        # Execute the real attendance joins without fetching student rows.
        from .attendance import REGISTER, MARK_COLUMNS
        conn.execute(text(REGISTER + "SELECT " + MARK_COLUMNS + " FROM facts LIMIT 0"),
                     {"staff": True, "lecturer": False, "student": False, "uid": 0})
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sql", action="store_true", help="print owner SQL to paste in pgAdmin")
    args = parser.parse_args()
    engine = None
    try:
        engine = make_engine(read_connection())
        with engine.connect() as conn:
            if args.sql:
                print(owner_sql(conn))
                return 0
            issues = check(conn)
            if issues:
                for issue in issues:
                    print("CHECK:", issue)
                print("For missing grants, run python -m backend.attendance_setup --sql.")
                return 1
            print("Stage 7 database checks passed.")
            return 0
    except (ValueError, OSError, SQLAlchemyError) as exc:
        print("Could not verify the configured portal database:", type(exc).__name__)
        return 1
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
