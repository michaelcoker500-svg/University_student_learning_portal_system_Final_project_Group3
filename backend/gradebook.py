"""Course-scoped gradebook operations for the authenticated service."""
import hashlib
import json
from datetime import date
from decimal import Decimal, InvalidOperation

from sqlalchemy import text

from .portal_data import PortalError, label, one, positive, rows

TEACHER_SCOPE = """(:institution OR (:assigned AND EXISTS (
    SELECT 1 FROM uslp.teaching_assignments ta JOIN uslp.lecturers l USING (lecturer_id)
    WHERE ta.offering_id=o.offering_id AND l.user_id=:uid AND l.is_active)))"""


def scope(who):
    return dict(uid=who.user_id,
                institution=who.staff and "grades.institution" in who.permissions,
                assigned="Lecturer" in who.roles and "grades.assigned" in who.permissions,
                own="Student" in who.roles and "grades.own" in who.permissions)


def gradebook(conn, who):
    access = scope(who)
    offerings = rows(conn, f"""SELECT o.offering_id AS id, c.course_code, c.course_title,
        s.semester_name, y.session_name FROM uslp.course_offerings o
        JOIN uslp.courses c USING(course_id) JOIN uslp.semesters s USING(semester_id)
        JOIN uslp.academic_sessions y USING(academic_session_id) WHERE {TEACHER_SCOPE}
        ORDER BY y.starts_on DESC,s.starts_on DESC,c.course_code,o.offering_id""", **access)
    assessments = rows(conn, f"""SELECT a.assessment_id AS id, a.title,a.offering_id,a.due_on,a.published
        FROM uslp.assessments a JOIN uslp.course_offerings o USING(offering_id)
        WHERE {TEACHER_SCOPE} ORDER BY a.due_on DESC,a.assessment_id DESC""", **access)
    results = rows(conn, f"""SELECT c.course_code,c.course_title,a.title,g.mark_percent,
        d.student_number,d.full_name AS student_name,d.programme_name,t.semester_name,y.session_name
        FROM uslp.grades g JOIN uslp.assessments a ON a.assessment_id=g.assessment_id
        JOIN uslp.enrollments e ON e.enrollment_id=g.enrollment_id AND e.offering_id=a.offering_id
        JOIN uslp.course_offerings o ON o.offering_id=a.offering_id JOIN uslp.courses c USING(course_id)
        JOIN uslp.semesters t USING(semester_id) JOIN uslp.academic_sessions y USING(academic_session_id)
        JOIN uslp.v_student_directory d ON d.student_id=e.student_id
        WHERE a.published AND g.published AND ({TEACHER_SCOPE} OR (:own AND EXISTS
        (SELECT 1 FROM uslp.student_accounts sa WHERE sa.student_id=e.student_id AND sa.user_id=:uid)))
        ORDER BY a.due_on DESC,a.assessment_id DESC,d.student_number""", **access)
    from .records24 import TRANSCRIPT
    approved = rows(conn, "SELECT enrollment_id,grade,earned,percentage FROM (" + TRANSCRIPT + ") q", **access) if access["institution"] or access["own"] else []
    return dict(offerings=offerings, assessments=assessments, results=results, approved=approved)


def create_assessment(conn, who, offering_id, title, due_on):
    from .records24 import locked
    locked(conn)
    if conn.scalar(text("""SELECT EXISTS(SELECT 1 FROM uslp.final_results f
        JOIN uslp.enrollments e USING(enrollment_id) JOIN uslp.course_offerings o USING(offering_id)
        WHERE o.offering_id=:oid AND f.state<>'rejected' AND """ + TEACHER_SCOPE + ")"),
        dict(oid=positive(offering_id), **scope(who))):
        raise PortalError("This offering already has proposed or approved results.",409)
    try:
        due = date.fromisoformat(due_on)
    except (ValueError, TypeError):
        raise PortalError("Enter the due date as YYYY-MM-DD.") from None
    return one(conn, f"""INSERT INTO uslp.assessments(offering_id,title,due_on,published)
        SELECT o.offering_id,:title,:due,false FROM uslp.course_offerings o
        WHERE o.offering_id=:id AND {TEACHER_SCOPE} RETURNING assessment_id AS id""",
        **scope(who), id=positive(offering_id), title=label(title,160), due=due)


def sheet(conn, who, assessment_id, lock=False):
    lock_clause = " FOR UPDATE OF a" if lock else ""
    assessment = one(conn, f"""SELECT a.assessment_id AS id,a.offering_id,a.published
        FROM uslp.assessments a JOIN uslp.course_offerings o USING(offering_id)
        WHERE a.assessment_id=:id AND {TEACHER_SCOPE}{lock_clause}""",
        **scope(who), id=positive(assessment_id))
    roster = rows(conn, """SELECT e.enrollment_id,s.student_number,g.mark_percent,g.graded_at,
        g.published FROM uslp.enrollments e JOIN uslp_portal.students s ON s.student_id=e.student_id
        LEFT JOIN uslp.grades g ON g.enrollment_id=e.enrollment_id AND g.assessment_id=:id
        WHERE e.offering_id=:offering AND (e.status IN ('enrolled','completed') OR g.grade_id IS NOT NULL)
        ORDER BY e.enrollment_id""", id=assessment_id, offering=assessment["offering_id"])
    version = hashlib.sha256(json.dumps([assessment,roster],default=str).encode()).hexdigest()
    return dict(**assessment, roster=roster, version=version)


def assessment_sheet(conn, who, assessment_id):
    return sheet(conn, who, assessment_id)


def current_draft(conn, who, assessment_id, version):
    current = sheet(conn, who, assessment_id, lock=True)
    if current["published"] or current["version"] != version:
        raise PortalError("This assessment was published or changed. Reopen the gradebook.", 409)
    return current


def save_marks(conn, who, assessment_id, version, marks):
    current = current_draft(conn, who, assessment_id, version)
    if not isinstance(marks, list) or not marks:
        raise PortalError("Enter at least one mark.")
    eligible = {r["enrollment_id"] for r in current["roster"]}
    for row in marks:
        if not isinstance(row, dict) or set(row) != {"enrollment_id", "mark_percent"}:
            raise PortalError("Each mark needs an enrolment ID and a percentage.")
        eid = positive(row["enrollment_id"])
        if eid not in eligible:
            raise PortalError("An enrolment is missing, repeated or outside this offering.")
        eligible.remove(eid)
        try:
            mark = Decimal(str(row["mark_percent"]))
            if not mark.is_finite() or not 0 <= mark <= 100 or mark != mark.quantize(Decimal(".01")):
                raise ValueError
        except (InvalidOperation, ValueError):
            raise PortalError("Use a mark from 0 to 100 with at most two decimal places.") from None
        conn.execute(text("""INSERT INTO uslp.grades
            (assessment_id,offering_id,enrollment_id,mark_percent,graded_by,published)
            VALUES (:id,:offering,:eid,:mark,:uid,false)
            ON CONFLICT (assessment_id,enrollment_id) DO UPDATE SET
            mark_percent=excluded.mark_percent, graded_by=excluded.graded_by,
            graded_at=clock_timestamp(), published=false"""),
            dict(id=assessment_id,offering=current["offering_id"],eid=eid,mark=mark,uid=who.user_id))
    return {"id":assessment_id, "saved":len(marks)}


def publish_results(conn, who, assessment_id, version):
    current = current_draft(conn, who, assessment_id, version)
    if not any(r["mark_percent"] is not None for r in current["roster"]):
        raise PortalError("Save at least one mark before publishing results.")
    params = {"id": assessment_id}
    conn.execute(text("UPDATE uslp.grades SET published=true WHERE assessment_id=:id"), params)
    conn.execute(text("UPDATE uslp.assessments SET published=true WHERE assessment_id=:id"), params)
    return params


READS = {f.__name__: f for f in (gradebook, assessment_sheet)}
WRITES = {f.__name__: f for f in (create_assessment, save_marks, publish_results)}
