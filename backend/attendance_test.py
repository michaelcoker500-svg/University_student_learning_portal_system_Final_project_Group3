"""Exercise the real service dispatcher and PostgreSQL in a newly created disposable database."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from getpass import getpass
from pathlib import Path
import secrets
from threading import Barrier
from uuid import uuid4

import psycopg
from psycopg import sql
from sqlalchemy import URL, create_engine
from sqlalchemy.exc import DBAPIError

from .attendance_setup import STUDENT_GRANT, check, owner_sql
from .portal_data import PortalError
from .portal_service import PortalService, database_error

SCHEMA = Path(__file__).resolve().parent / "database"


def seed(raw, password_hash):
    # A clean database starts at scripts 01 and 02. Add the account links used
    # by the later roster migrations for this disposable fixture only.
    raw.execute("""ALTER TABLE uslp.users ADD COLUMN IF NOT EXISTS display_name text;
        CREATE SCHEMA IF NOT EXISTS uslp_portal;
        CREATE TABLE IF NOT EXISTS uslp.student_accounts(student_id bigint PRIMARY KEY,user_id bigint UNIQUE);
        CREATE OR REPLACE VIEW uslp_portal.students AS SELECT s.*,
        concat_ws(' ',first_name,last_name) AS full_name FROM uslp.students s;""")
    for role in ("Administrator", "Lecturer", "Student", "Registrar"):
        raw.execute("INSERT INTO uslp.roles(role_name,description) VALUES(%s,'Fixture')", (role,))
    for key, roles in {"attendance.view": ["Administrator","Registrar","Lecturer"],
                       "attendance.record": ["Administrator","Lecturer"],
                       "attendance.correct": ["Administrator"],
                       "audit.view": ["Administrator"]}.items():
        perm = raw.execute("""INSERT INTO uslp.permissions(permission_code,description)
                        VALUES(%s,'Fixture') RETURNING permission_id""", (key,)).fetchone()[0]
        raw.execute("""INSERT INTO uslp.role_permissions SELECT role_id,%s FROM uslp.roles
                       WHERE role_name=ANY(%s)""", (perm,roles))
    raw.execute(STUDENT_GRANT)
    accounts = {}
    for username, role in (("admin","Administrator"),("lect","Lecturer"),("peer","Lecturer"),
                           ("alice","Student"),("bob","Student"),("clerk","Registrar")):
        uid = raw.execute("""INSERT INTO uslp.users(username,password_hash,is_active,display_name)
                    VALUES(%s,%s,true,%s) RETURNING user_id""", (username,password_hash,username)).fetchone()[0]
        raw.execute("""INSERT INTO uslp.user_roles SELECT %s,role_id FROM uslp.roles WHERE role_name=%s""",
                    (uid,role))
        accounts[username] = uid
    raw.execute("""INSERT INTO uslp.departments(department_code,department_name) VALUES('QA','Fixture');
        INSERT INTO uslp.programmes(department_id,programme_code,programme_name,duration_years)
        VALUES(1,'QA','Fixture',2);
        INSERT INTO uslp.courses(department_id,course_code,course_title,credits)
        VALUES(1,'QA1','Course One',3),(1,'QA2','Course Two',3);
        INSERT INTO uslp.academic_sessions(session_name,starts_on,ends_on) VALUES('QA Year','2026-01-01','2026-12-31');
        INSERT INTO uslp.semesters(academic_session_id,semester_name,starts_on,ends_on)
        VALUES(1,'QA Term','2026-01-01','2026-06-30');
        INSERT INTO uslp.course_offerings(course_id,semester_id) VALUES(1,1),(2,1);""")
    for n, username in enumerate(("lect","peer"),1):
        raw.execute("""INSERT INTO uslp.lecturers(staff_number,user_id,department_id,first_name,last_name)
                    VALUES(%s,%s,1,'QA','Lecturer')""", (f"QAL{n}",accounts[username]))
        raw.execute("INSERT INTO uslp.teaching_assignments VALUES(%s,%s)", (n,n))
    for n, username in enumerate(("alice","bob"),1):
        raw.execute("""INSERT INTO uslp.students(student_number,programme_id,first_name,last_name,study_level)
                    VALUES(%s,1,%s,'Fixture',1)""", (f"QAS{n}",username))
        raw.execute("INSERT INTO uslp.student_accounts VALUES(%s,%s)", (n,accounts[username]))
    raw.execute("""INSERT INTO uslp.enrollments(student_id,offering_id,enrolled_on)
                   VALUES(1,1,'2026-01-01'),(2,1,'2026-01-01'),(2,2,'2026-01-01');
        INSERT INTO uslp.students(student_number,programme_id,first_name,last_name,study_level)
        VALUES('QAS3',1,'Later','Fixture',1),('QAS4',1,'Withdrawn','Fixture',1);
        INSERT INTO uslp.enrollments(student_id,offering_id,enrolled_on,status)
        VALUES(3,1,'2026-05-01','enrolled'),(4,1,'2026-01-01','withdrawn');""")


def exercise(service, password):
    users = ("admin","lect","peer","alice","bob","clerk")
    tokens = {u: service.request("login", None, {"username": u, "password": password})["token"] for u in users}

    def call(user, action, **body):
        try:
            return service.request(action, tokens.get(user), body)
        except DBAPIError as error:
            raise database_error(error) from error

    def expect(status, fn):
        try:
            fn()
        except PortalError as exc:
            assert exc.status == status, (exc.status, status, str(exc))
        else:
            raise AssertionError(f"Expected HTTP {status}")

    def create(user, offering=1, day="2026-02-01"):
        return call(user, "create_class_session", offering_id=offering, starts_at=day+"T09:00:00Z",
                    ends_at=day+"T10:00:00Z", topic="Test session")["class_session_id"]

    def record(user, sid, *pairs):
        return call(user, "record_attendance", class_session_id=sid,
                    marks=[{"enrollment_id": eid,"status": status} for eid,status in pairs])

    expect(401, lambda: call(None,"attendance_snapshot"))
    assert "record_attendance" in call("lect","attendance_snapshot")["actions"]
    assert "correct_attendance" not in call("lect","attendance_snapshot")["actions"]
    assert "attendance_snapshot" in call("admin","snapshot")["actions"]
    expect(403, lambda: create("clerk"))
    expect(403, lambda: create("alice"))
    expect(404, lambda: create("peer"))
    expect(400, lambda: create("lect",day="2026-10-01"))
    sid = create("lect")
    other = create("peer",2)
    expect(409, lambda: create("lect"))
    expect(400, lambda: call("lect","create_class_session",offering_id=1,topic="Invalid",
                            starts_at="2026-02-01T09:00:00",ends_at="2026-02-01T10:00:00Z"))
    assert [r["offering_id"] for r in call("lect","attendance_offerings")["items"]] == [1]
    assert [r["class_session_id"] for r in call("alice","attendance_sessions")["items"]] == [sid]
    own = call("alice","attendance_eligible",class_session_id=sid)["items"]
    assert [r["enrollment_id"] for r in own] == [1]
    assert call("lect","attendance_snapshot",class_session_id=sid)["summary"]["percentage"] is None
    expect(404, lambda: call("lect","attendance_eligible",class_session_id=other))
    expect(404, lambda: record("peer",sid,(1,"present")))
    expect(403, lambda: record("clerk",sid,(1,"present")))
    expect(400, lambda: record("lect",sid,(1,"unknown")))
    expect(400, lambda: call("lect","attendance_sessions",recorded_by=1))
    for bad in (3,4,5):
        expect(409, lambda: record("lect",sid,(1,"present"),(bad,"absent")))
    expect(409, lambda: record("lect",sid,(1,"present"),(1,"absent")))
    assert call("admin","attendance_register")["items"] == []
    first, second = record("lect",sid,(1,"present"),(2,"absent"))["marks"]
    expect(409, lambda: record("lect",sid,(2,"present")))
    assert len(call("lect","attendance_eligible",class_session_id=sid)["items"]) == 2
    assert call("lect","attendance_snapshot")["summary"]["percentage"] == 50.0
    assert len(call("alice","attendance_register")["items"]) == 1
    assert call("alice","student_attendance_history",student_id=2)["records"]["items"] == []
    assert call("peer","attendance_register",filters={"offering_id":1})["items"] == []

    def correct(user, reason, version, status="late"):
        return call(user,"correct_attendance",attendance_id=second["attendance_id"],
                    status=status,reason=reason,version=version)

    expect(403, lambda: correct("lect","Checked register",second["version"]))
    expect(400, lambda: correct("admin","   ",second["version"]))
    corrected = correct("admin","Checked register",second["version"])
    assert corrected["status"] == "late"
    expect(409, lambda: correct("admin","Old screen",second["version"],"absent"))
    audit = call("admin","attendance_changes",attendance_id=second["attendance_id"])["items"]
    assert [(a["operation"],a["old_status"],a["new_status"],a["actor"]) for a in audit] == [
        ("UPDATE","absent","late","admin"),("INSERT",None,"absent","lect")]
    assert audit[0]["reason"] == "Checked register" and audit[0]["occurred_at"]
    expect(403, lambda: call("alice","attendance_changes",attendance_id=first["attendance_id"]))
    expect(403, lambda: call("clerk","audit_log"))
    record("peer",other,(3,"excused"))
    assert call("peer","attendance_reports")["overall"]["percentage"] is None
    for group in ("offering","course","student","semester","academic_year"):
        report = call("admin","attendance_reports",group_by=group)
        assert report["overall"] == {"total_sessions":2,"marked":3,"present":1,"absent":0,
                                     "late":1,"excused":1,"unmarked":0,"percentage":100.0}
        assert report["groups"]["items"]
    page1 = call("admin","attendance_register",limit=1)
    page2 = call("admin","attendance_register",limit=1,offset=page1["next_offset"])
    assert page1["items"][0]["attendance_id"] != page2["items"][0]["attendance_id"]
    assert call("bob","student_attendance_history",student_id=2)["summary"]["excused"] == 1
    assert call("lect","attendance_register",filters={"from_date":"2026-02-02"})["items"] == []
    assert call("admin","attendance_register",status="excused")["items"][0]["class_session_id"] == other
    later = create("lect",day="2026-02-03")
    barrier = Barrier(2)
    def simultaneous(_):
        barrier.wait(timeout=10)
        try:
            record("lect",later,(1,"present"))
            return 200
        except PortalError as error:
            return error.status
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(simultaneous,range(2))) == [200,409]
    assert len(call("lect","attendance_register",filters={"class_session_id":later})["items"]) == 1
    print("PASS: authentication, roles, offerings, dates, eligibility, atomic batches, conflicts,")
    print("      correction history, personal history, pagination, reports and concurrent recording.")


def verify_database_changes(service, owner, password):
    def login(name):
        return service.request("login", None, {"username":name,"password":password})["token"]
    lecturer, student, peer = login("lect"), login("bob"), login("peer")
    rec = service.request("attendance_register", lecturer, {"filters":{"student_id":2}})["items"][0]
    owner.execute("CALL uslp.correct_attendance(%s::bigint,'excused'::text,"
                  "(%s)::bigint,'Verified by department'::text)", (rec["attendance_id"],1))
    owner.execute("UPDATE uslp.enrollments SET status='withdrawn' WHERE enrollment_id=2")
    body = {"student_id":2,"filters":{"offering_id":1}}
    hist = service.request("student_attendance_history", student, body)
    assert hist["records"]["items"][0]["status"] == "excused" and hist["summary"]["percentage"] is None
    roster = service.request("attendance_eligible", lecturer, {"class_session_id":rec["class_session_id"]})["items"]
    assert all(r["enrollment_id"] != 2 for r in roster)
    owner.execute("""INSERT INTO uslp.role_permissions SELECT r.role_id,p.permission_id
                  FROM uslp.roles r CROSS JOIN uslp.permissions p
                  WHERE r.role_name='Lecturer' AND p.permission_code='attendance.correct'""")
    current = hist["records"]["items"][0]
    edit = {"attendance_id":current["attendance_id"],"status":"late",
            "version":current["version"],"reason":"Confirmed in the signed register."}
    try:
        service.request("correct_attendance", peer, edit)
    except PortalError as exc:
        assert exc.status == 404
    else:
        raise AssertionError("An unassigned lecturer corrected another offering.")
    assert service.request("correct_attendance", lecturer, edit)["status"] == "late"
    owner.execute("UPDATE uslp.lecturers SET is_active=false WHERE lecturer_id=1")
    assert not service.request("attendance_sessions", lecturer, {})["items"]
    print("PASS: direct database changes, withdrawn-student history and live assignment checks.")


def main():
    from argon2 import PasswordHasher
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5432)
    parser.add_argument("--user", default="postgres")
    args = parser.parse_args()
    password = getpass(f"PostgreSQL password for {args.user} on {args.host}: ")
    credentials = {"host": args.host, "port": args.port, "user": args.user, "password": password}
    name = "uslp_s7_check_" + uuid4().hex
    runtime = name + "_app"
    runtime_password = secrets.token_urlsafe(32)
    with psycopg.connect(**credentials, dbname="postgres", autocommit=True) as maintenance:
        maintenance.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(name)))
        engine = None
        made_role = False
        try:
            maintenance.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                sql.Identifier(runtime),sql.Literal(runtime_password)))
            made_role = True
            url = URL.create("postgresql+psycopg", username=runtime, password=runtime_password,
                             host=args.host, port=args.port, database=name)
            with psycopg.connect(**credentials, dbname=name, autocommit=True) as raw:
                for file in ("01_schema.sql","02_features.sql"):
                    raw.execute((SCHEMA/file).read_text(encoding="utf-8-sig"), prepare=False)
                trial_password = secrets.token_urlsafe(24)
                with raw.transaction():
                    seed(raw, PasswordHasher().hash(trial_password))
                    # Base portal login privileges for this temporary service account.
                    for grant in (
                        "GRANT CONNECT ON DATABASE " + name,
                        "GRANT USAGE ON SCHEMA uslp,uslp_portal",
                        "GRANT SELECT ON uslp.users,uslp.roles,uslp.permissions,uslp.user_roles,"
                        "uslp.role_permissions,uslp.v_user_permissions,uslp_portal.students,"
                        "uslp.student_accounts,uslp.lecturers",
                        "GRANT UPDATE (failed_login_attempts,locked_until,last_login_at) ON uslp.users",
                    ):
                        raw.execute(sql.SQL(grant + " TO {}").format(sql.Identifier(runtime)))
                engine = create_engine(url)
                with engine.connect() as conn:
                    grants = owner_sql(conn)
                raw.execute(grants, prepare=False)
            with engine.connect() as conn:
                assert check(conn) == [], "Stage 7 service-account preflight failed."
                assert not conn.exec_driver_sql("SELECT has_table_privilege(current_user, "
                         "'uslp.audit_logs', 'UPDATE')").scalar_one()
            service = PortalService(engine)
            exercise(service,trial_password)
            with psycopg.connect(**credentials, dbname=name, autocommit=True) as owner:
                verify_database_changes(service, owner, trial_password)
        finally:
            if engine is not None:
                engine.dispose()
            maintenance.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))
            if made_role:
                maintenance.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(runtime)))


if __name__ == "__main__":
    main()
