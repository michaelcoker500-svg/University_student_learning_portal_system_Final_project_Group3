"""Authenticated operations for coursework, scheduled classes, fee records and account administration."""

import base64
import binascii
from decimal import Decimal, InvalidOperation
from pathlib import PureWindowsPath
from sqlalchemy import text
from .invitations import invite_account
from . import attendance
from .portal_data import ASSIGNED, PortalError, label, one, positive, rows


def capabilities(who):
    scope = who.read_scope("courses")
    actions = set()
    if any(scope[k] for k in ("staff", "lecturer", "student")):
        actions.update(("list_resources", "list_submissions", "download_coursework", "list_timetable"))
    if (
        who.staff
        and "academics.manage" in who.permissions
        or "Lecturer" in who.roles
        and "grades.assigned" in who.permissions
    ):
        actions.update(
            (
                "review_work",
                "teaching_offerings",
                "create_resource",
                "update_resource",
                "list_resources",
                "list_submissions",
                "download_coursework",
            )
        )
    if scope["student"]:
        actions.add("submit_work")
    if "finance.manage" in who.permissions:
        actions.update(
            (
                "fee_balances",
                "list_fee_structures",
                "save_fee_structure",
                "fee_options",
                "list_fees",
                "record_fee",
                "reverse_fee",
            )
        )
    if "Student" in who.roles:
        actions.update(("list_fees", "fee_balances", "list_fee_structures"))
    if who.staff and "users.manage" in who.permissions:
        actions.update(
            ("invite_account", "list_accounts", "set_account_active", "list_role_permissions")
        )
    if attendance.permitted(who, "create_class_session"):
        actions.update(("teaching_offerings", "schedule_class", "change_schedule"))
    return actions


def page(offset, limit):
    if type(offset) is not int or not 0 <= offset <= 2**31 - 1:
        raise PortalError("Invalid page offset.")
    return {"offset": offset, "limit": positive(limit, 200)}


def scope(who):
    read = who.read_scope("courses")
    return dict(
        uid=who.user_id,
        staff=read["staff"],
        lecturer=read["lecturer"],
        student=read["student"],
        manage=who.staff and "academics.manage" in who.permissions,
        teach="Lecturer" in who.roles and "grades.assigned" in who.permissions,
    )


MANAGE = f"(:manage OR (:teach AND {ASSIGNED}))"
TEAM = f"(:staff OR (:lecturer AND {ASSIGNED}))"
ENROLLED = """EXISTS(SELECT 1 FROM uslp.enrollments e JOIN uslp.student_accounts a USING(student_id)
    WHERE e.offering_id=o.offering_id AND a.user_id=:uid AND e.status='enrolled')"""
READ_ENROLLED = ENROLLED.replace("e.status='enrolled'", "e.status IN ('enrolled','completed')")
VISIBLE = f"(NOT r.archived AND (({TEAM} AND r.published) OR {MANAGE} OR (:student AND r.published AND {READ_ENROLLED})))"
SUB_VISIBLE = f"({MANAGE} OR (:student AND EXISTS(SELECT 1 FROM uslp.student_accounts a WHERE a.student_id=e.student_id AND a.user_id=:uid)))"
RESOURCE_FROM = """ FROM uslp.teaching_resources r JOIN uslp.course_offerings o USING(offering_id)
    JOIN uslp.courses c USING(course_id) """
SUB_FROM = """ FROM uslp.student_submissions sub JOIN uslp.teaching_resources r ON r.id=sub.resource_id
    JOIN uslp.course_offerings o ON o.offering_id=r.offering_id JOIN uslp.courses c USING(course_id)
    JOIN uslp.enrollments e ON e.enrollment_id=sub.enrollment_id AND e.offering_id=o.offering_id
    JOIN uslp.v_student_directory d ON d.student_id=e.student_id """


def list_resources(conn, who, kind, limit=100, offset=0):
    if kind not in ("material", "assignment"):
        raise PortalError("Choose material or assignment.")
    return {
        "items": rows(
            conn,
            """SELECT r.id,r.offering_id,c.course_code,r.title,r.instructions,
        r.due_at,r.published,r.version,f.filename,r.assessment_id,r.max_marks,r.allow_late,r.allow_resubmit,r.closed"""
            + RESOURCE_FROM
            + """
        LEFT JOIN uslp.coursework_files f ON f.resource_id=r.id
        WHERE r.kind=:kind AND """
            + VISIBLE
            + " ORDER BY r.id DESC LIMIT :limit OFFSET :offset",
            **scope(who),
            kind=kind,
            **page(offset, limit),
        )
    }


def list_submissions(conn, who, limit=100, offset=0):
    return {
        "items": rows(
            conn,
            """SELECT sub.id,r.title,c.course_code,d.student_number,d.full_name,
        sub.answer,sub.feedback,sub.submitted_at,sub.version,f.filename,sub.enrollment_id,r.id AS assignment_id,r.assessment_id,r.max_marks,sub.submitted_at>r.due_at AS late"""
            + SUB_FROM
            + """
        LEFT JOIN uslp.coursework_files f ON f.submission_id=sub.id WHERE """
            + SUB_VISIBLE
            + " ORDER BY sub.id DESC LIMIT :limit OFFSET :offset",
            **scope(who),
            **page(offset, limit),
        )
    }


def attachment(conn, column, key, file):
    if file is None:
        return
    if not isinstance(file, dict) or set(file) != {"filename", "base64"}:
        raise PortalError("A file requires filename and base64.")
    name = label(file["filename"], 180)
    if PureWindowsPath(name).name != name or name in (".", "..") or ":" in name:
        raise PortalError("Use a filename without a path.")
    try:
        contents = base64.b64decode(file["base64"], validate=True)
    except (ValueError, binascii.Error, TypeError):
        raise PortalError("Invalid file contents.") from None
    if not 1 <= len(contents) <= 5 * 1024 * 1024:
        raise PortalError("Choose a non-empty attachment up to 5 MiB.")
    from .documents import validate
    from hashlib import sha256

    validate(name, contents, column == "submission_id")
    conn.execute(
        text(f"""INSERT INTO uslp.document_history({column},filename,contents,uploaded_by,sha256)
       VALUES(:k,:n,:data,current_setting('uslp.actor_user_id')::bigint,:digest)"""),
        dict(k=key, n=name, data=contents, digest=sha256(contents).hexdigest()),
    )
    # column is one of two fixed internal constants.
    conn.execute(
        text(f"""INSERT INTO uslp.coursework_files({column},filename,contents)
        VALUES(:id,:name,:data) ON CONFLICT({column}) DO UPDATE SET
        filename=excluded.filename,contents=excluded.contents"""),
        dict(id=key, name=name, data=contents),
    )


def download_coursework(conn, who, kind, id):
    if kind == "submission":
        query = (
            SUB_FROM
            + " JOIN uslp.coursework_files f ON f.submission_id=sub.id WHERE sub.id=:id AND "
            + SUB_VISIBLE
        )
    elif kind in ("assignment", "material"):
        query = (
            RESOURCE_FROM
            + " JOIN uslp.coursework_files f ON f.resource_id=r.id WHERE r.id=:id AND r.kind=:kind AND "
            + VISIBLE
        )
    else:
        raise PortalError("Invalid attachment type.")
    result = one(conn, "SELECT f.filename,f.contents" + query, **scope(who), id=positive(id), kind=kind)
    conn.execute(
        text("INSERT INTO uslp.operation_history(actor,operation,record_key) VALUES(:u,:op,:k)"),
        dict(u=who.user_id, op="download_" + kind, k=str(id)),
    )
    return {
        "filename": result["filename"],
        "base64": base64.b64encode(result["contents"]).decode("ascii"),
    }


def resource_values(kind, title, instructions, published, due_at):
    if type(published) is not bool or kind not in ("assignment", "material"):
        raise PortalError("Choose a valid resource type and publication setting.")
    if kind == "material" and due_at is not None:
        raise PortalError("A material has no submission deadline.")
    return dict(
        kind=kind,
        title=label(title, 160),
        instructions=label(instructions, 8000),
        published=published,
        due=attendance.stamp(due_at) if kind == "assignment" else None,
    )


def create_resource(
    conn, who, kind, offering_id, title, instructions, published=False, due_at=None, file=None
):
    values = resource_values(kind, title, instructions, published, due_at)
    result = one(
        conn,
        """INSERT INTO uslp.teaching_resources(kind,offering_id,title,instructions,published,due_at,author_id)
        SELECT :kind,o.offering_id,:title,:instructions,:published,:due,:uid FROM uslp.course_offerings o
        WHERE o.offering_id=:oid AND """
        + MANAGE
        + " RETURNING id,version",
        **scope(who),
        oid=positive(offering_id),
        **values,
    )
    attachment(conn, "resource_id", result["id"], file)
    return result


def update_resource(
    conn, who, id, version, kind, title, instructions, published, due_at=None, file=None
):
    values = resource_values(kind, title, instructions, published, due_at)
    result = one(
        conn,
        """UPDATE uslp.teaching_resources r SET title=:title,instructions=:instructions,
        published=:published,due_at=:due,version=version+1 FROM uslp.course_offerings o
        WHERE r.offering_id=o.offering_id AND r.id=:id AND r.version=:version AND NOT r.archived AND r.kind=:kind AND (r.assessment_id IS NULL OR (r.title=:title AND r.due_at=:due)) AND """
        + MANAGE
        + " RETURNING r.id,r.version",
        **scope(who),
        id=positive(id),
        version=positive(version),
        **values,
    )
    attachment(conn, "resource_id", result["id"], file)
    return result


def submit_work(conn, who, assignment_id, answer, file=None):
    result = one(
        conn,
        """INSERT INTO uslp.student_submissions(resource_id,enrollment_id,answer)
        SELECT r.id,e.enrollment_id,:answer FROM uslp.teaching_resources r
        JOIN uslp.enrollments e USING(offering_id) JOIN uslp.student_accounts a USING(student_id)
        WHERE r.id=:id AND r.kind='assignment' AND r.published AND NOT r.closed AND (r.allow_late OR r.due_at>=clock_timestamp())
        AND e.status='enrolled' AND a.user_id=:uid FOR SHARE OF r,e RETURNING id,version""",
        id=positive(assignment_id),
        uid=who.user_id,
        answer=label(answer, 8000),
    )
    attachment(conn, "submission_id", result["id"], file)
    return result


def list_timetable(conn, who, limit=100, offset=0):
    return {
        "items": rows(
            conn,
            """SELECT s.class_session_id AS id,c.course_code,c.course_title,
        o.offering_id,t.semester_name,s.topic,s.starts_at,s.ends_at,s.room,s.cancelled,s.schedule_version AS version FROM uslp.class_sessions s
        JOIN uslp.course_offerings o USING(offering_id) JOIN uslp.courses c USING(course_id)
        JOIN uslp.semesters t USING(semester_id) WHERE """
            + TEAM
            + " OR (:student AND "
            + ENROLLED
            + ") ORDER BY s.starts_at,s.class_session_id LIMIT :limit OFFSET :offset",
            **scope(who),
            **page(offset, limit),
        )
    }


def schedule_class(conn, who, offering_id, topic, starts_at, ends_at, room):
    params = attendance.write_scope(who)
    return one(
        conn,
        attendance.OFFERINGS
        + """INSERT INTO uslp.class_sessions(offering_id,topic,starts_at,ends_at,room)
        SELECT offering_id,:topic,:start,:end,:room FROM offerings WHERE offering_id=:oid AND team_access
        RETURNING class_session_id AS id,schedule_version AS version""",
        **params,
        oid=positive(offering_id),
        topic=label(topic, 180),
        start=attendance.stamp(starts_at),
        end=attendance.stamp(ends_at),
        room=label(room, 120),
    )


def change_schedule(
    conn, who, id, version, topic=None, starts_at=None, ends_at=None, room=None, cancelled=False
):
    if topic is None and starts_at is None and ends_at is None and cancelled is False:
        return one(
            conn,
            attendance.OFFERINGS
            + """
            UPDATE uslp.class_sessions s SET room=:room FROM offerings o
            WHERE o.offering_id=s.offering_id AND o.team_access AND NOT s.cancelled
              AND s.class_session_id=:id AND s.schedule_version=:version
              AND s.room IS DISTINCT FROM :room
            RETURNING s.class_session_id AS id,s.schedule_version AS version""",
            **attendance.write_scope(who),
            id=positive(id),
            version=positive(version),
            room=label(room, 120),
        )
    if type(cancelled) is not bool:
        raise PortalError("Choose a valid cancellation status.")
    return one(
        conn,
        attendance.OFFERINGS
        + """UPDATE uslp.class_sessions s SET topic=:topic,starts_at=:start,
        ends_at=:end,room=:room,cancelled=:cancelled FROM offerings o WHERE o.offering_id=s.offering_id
        AND o.team_access AND s.class_session_id=:id AND s.schedule_version=:version AND NOT s.cancelled
        RETURNING s.class_session_id AS id,s.schedule_version AS version""",
        **attendance.write_scope(who),
        id=positive(id),
        version=positive(version),
        topic=label(topic, 180),
        start=attendance.stamp(starts_at),
        end=attendance.stamp(ends_at),
        room=label(room, 120) if room else None,
        cancelled=cancelled,
    )


def list_accounts(conn, who, limit=100, offset=0):
    return {
        "items": rows(
            conn,
            """SELECT u.user_id AS id,u.username,u.display_name,u.is_active,
        coalesce(s.student_number,l.staff_number) AS profile_id,coalesce(s.email,l.email) AS email,
        coalesce(s.programme_name,d.department_name) AS affiliation,u.created_at,u.updated_at::text AS version,
        u.last_login_at, (SELECT string_agg(r.role_name,', ' ORDER BY r.role_name) FROM uslp.user_roles ur
        JOIN uslp.roles r USING(role_id) WHERE ur.user_id=u.user_id) AS roles FROM uslp.users u
        LEFT JOIN uslp.student_accounts a USING(user_id)
        LEFT JOIN uslp.v_student_directory s ON s.student_id=a.student_id
        LEFT JOIN uslp.lecturers l ON l.user_id=u.user_id
        LEFT JOIN uslp.departments d ON d.department_id=l.department_id
        ORDER BY u.username LIMIT :limit OFFSET :offset""",
            **page(offset, limit),
        )
    }


def list_role_permissions(conn, who, limit=100, offset=0):
    return {
        "items": rows(
            conn,
            """SELECT r.role_name,p.permission_code,p.description FROM uslp.roles r
        JOIN uslp.role_permissions USING(role_id) JOIN uslp.permissions p USING(permission_id)
        ORDER BY r.role_name,p.permission_code LIMIT :limit OFFSET :offset""",
            **page(offset, limit),
        )
    }


def set_account_active(conn, who, id, version, active):
    if type(active) is not bool or id == who.user_id:
        raise PortalError("Select a student or lecturer account and an active setting.")
    return one(
        conn,
        """UPDATE uslp.users u SET is_active=:active WHERE user_id=:id AND updated_at::text=:version
        AND (NOT :active OR password_hash IS NOT NULL) AND EXISTS(SELECT 1 FROM uslp.user_roles WHERE user_id=u.user_id)
        AND NOT EXISTS(SELECT 1 FROM uslp.user_roles ur JOIN uslp.roles r USING(role_id) WHERE ur.user_id=u.user_id
        AND (r.role_name NOT IN ('Student','Lecturer') OR (:active AND (r.role_name='Student' AND NOT EXISTS
        (SELECT 1 FROM uslp.student_accounts a JOIN uslp_portal.students s USING(student_id) WHERE a.user_id=u.user_id AND s.status='active')
        OR r.role_name='Lecturer' AND NOT EXISTS(SELECT 1 FROM uslp.lecturers l WHERE l.user_id=u.user_id AND l.is_active)))))
        RETURNING user_id AS id,is_active""",
        id=positive(id),
        version=label(version, 80),
        active=active,
    )


def list_fees(conn, who, limit=100, offset=0):
    return {
        "items": rows(
            conn,
            """SELECT f.id,d.student_number,d.full_name,t.semester_name,f.kind,f.amount,
        f.currency,f.reference,f.description,f.reverses_id,f.recorded_at FROM uslp.fee_entries f
        JOIN uslp.v_student_directory d USING(student_id) JOIN uslp.semesters t USING(semester_id)
        WHERE :manage OR EXISTS(SELECT 1 FROM uslp.student_accounts a WHERE a.student_id=f.student_id AND a.user_id=:uid)
        ORDER BY f.id DESC LIMIT :limit OFFSET :offset""",
            manage="finance.manage" in who.permissions,
            uid=who.user_id,
            **page(offset, limit),
        )
    }


def money(amount, currency):
    try:
        value = Decimal(str(amount))
        if not value.is_finite() or not 0 < value < 10**12 or value != value.quantize(Decimal(".01")):
            raise ValueError
    except (ValueError, InvalidOperation):
        raise PortalError("Enter a positive amount with up to two decimal places.") from None
    currency = label(currency, 3).upper()
    if len(currency) != 3 or not currency.isascii() or not currency.isalpha():
        raise PortalError("Enter the three-letter currency code.")
    return {"amount": value, "currency": currency}


def record_fee(conn, who, student_id, semester_id, kind, amount, currency, reference, description):
    if kind not in ("charge", "payment"):
        raise PortalError("Choose a charge or payment.")
    values = money(amount, currency)
    return one(
        conn,
        """INSERT INTO uslp.fee_entries(student_id,semester_id,kind,amount,currency,reference,description,entered_by)
        VALUES(:sid,:term,:kind,:amount,:currency,:ref,:description,:uid) RETURNING id""",
        sid=positive(student_id),
        term=positive(semester_id),
        kind=kind,
        **values,
        ref=label(reference, 100),
        description=label(description, 500),
        uid=who.user_id,
    )


def reverse_fee(conn, who, id, reference, reason):
    from .records24 import locked
    locked(conn)
    return one(
        conn,
        """INSERT INTO uslp.fee_entries(student_id,semester_id,kind,amount,currency,reference,description,entered_by,reverses_id)
        SELECT student_id,semester_id,'reversal',amount,currency,:ref,:reason,:uid,id
        FROM uslp.fee_entries WHERE id=:id AND kind IN ('charge','payment') RETURNING id""",
        id=positive(id),
        ref=label(reference, 100),
        reason=label(reason, 500),
        uid=who.user_id,
    )


def review_work(conn, who, id, version, feedback):
    return one(
        conn,
        """UPDATE uslp.student_submissions sub SET feedback=:feedback,version=sub.version+1
        FROM uslp.teaching_resources r JOIN uslp.course_offerings o USING(offering_id)
        WHERE sub.id=:id AND sub.resource_id=r.id AND sub.version=:version AND """
        + MANAGE
        + " RETURNING sub.id,sub.version",
        **scope(who),
        id=positive(id),
        version=positive(version),
        feedback=label(feedback, 8000),
    )


def teaching_offerings(conn, who):
    params = scope(who)
    if attendance.permitted(who, "create_class_session"):
        params.update(manage=who.staff, teach="Lecturer" in who.roles)
    return {
        "items": rows(
            conn,
            """SELECT o.offering_id AS id,concat(c.course_code,' · ',c.course_title,' · ',
        t.semester_name,' / ',y.session_name) AS label FROM uslp.course_offerings o JOIN uslp.courses c USING(course_id)
        JOIN uslp.semesters t USING(semester_id) JOIN uslp.academic_sessions y USING(academic_session_id)
        WHERE """
            + MANAGE
            + " ORDER BY y.starts_on DESC,c.course_code",
            **params,
        )
    }


def lecturer_summary(conn, who):
    lecturer = one(
        conn,
        """SELECT staff_number AS staff_id,d.department_name AS department
        FROM uslp.lecturers l LEFT JOIN uslp.departments d USING(department_id)
        WHERE l.user_id=:uid AND l.is_active""",
        uid=who.user_id,
    )
    counts = one(
        conn,
        """WITH assigned AS (SELECT ta.offering_id FROM uslp.teaching_assignments ta
        JOIN uslp.lecturers l USING(lecturer_id) WHERE l.user_id=:uid AND l.is_active),
        sessions AS (SELECT s.* FROM uslp.class_sessions s JOIN assigned USING(offering_id) WHERE NOT cancelled),
        submissions AS (SELECT sub.* FROM uslp.student_submissions sub JOIN uslp.teaching_resources r ON r.id=sub.resource_id
        JOIN assigned USING(offering_id))
        SELECT (SELECT count(*) FROM sessions WHERE (starts_at AT TIME ZONE 'UTC')::date=(now() AT TIME ZONE 'UTC')::date) AS classes_today,
          (SELECT count(*) FROM sessions WHERE starts_at>now()) AS classes_upcoming,
          (SELECT count(*) FROM submissions WHERE feedback IS NULL) AS to_mark,
          (SELECT count(*) FROM submissions WHERE submitted_at>=now()-interval '7 days') AS recent_submissions,
          (SELECT count(*) FROM uslp.assessments JOIN assigned USING(offering_id) WHERE NOT published) AS unpublished""",
        uid=who.user_id,
    )
    week = rows(
        conn,
        """SELECT c.course_code,c.course_title AS course,coalesce(s.room,'Room pending') AS room,
        to_char(s.starts_at AT TIME ZONE 'UTC','FMDay') AS day,
        to_char(s.starts_at AT TIME ZONE 'UTC','HH24:MI') AS start,
        to_char(s.ends_at AT TIME ZONE 'UTC','HH24:MI') AS "end",
        CASE WHEN s.ends_at <= now() THEN 'Completed' WHEN s.starts_at>now() THEN 'Upcoming' ELSE 'In progress' END AS status,
        (SELECT string_agg(DISTINCT p.programme_name,', ' ORDER BY p.programme_name)
         FROM uslp.enrollments e JOIN uslp_portal.students st ON st.student_id=e.student_id JOIN uslp.programmes p USING(programme_id)
         WHERE e.offering_id=o.offering_id AND e.status='enrolled') AS programme
        FROM uslp.class_sessions s JOIN uslp.course_offerings o USING(offering_id)
        JOIN uslp.courses c USING(course_id) WHERE NOT s.cancelled AND
        date_trunc('week',s.starts_at AT TIME ZONE 'UTC')=date_trunc('week',now() AT TIME ZONE 'UTC')
        AND """
        + ASSIGNED
        + " ORDER BY s.starts_at,s.class_session_id",
        uid=who.user_id,
    )
    work = one(
        conn,
        """SELECT count(*) AS published_assignments,
        count(*) FILTER(WHERE r.due_at BETWEEN now() AND now()+interval '7 days') AS due_soon
        FROM uslp.teaching_resources r JOIN uslp.course_offerings o USING(offering_id)
        WHERE r.kind='assignment' AND r.published AND """
        + ASSIGNED,
        uid=who.user_id,
    )
    if who.read_scope("attendance")["lecturer"]:
        counts.update(
            one(
                conn,
                attendance.REGISTER
                + """SELECT count(DISTINCT class_session_id)
            FILTER(WHERE enrollment_id IS NOT NULL AND attendance_id IS NULL) AS attendance_pending,
            count(DISTINCT class_session_id) AS sessions_started,count(attendance_id) AS marks_recorded
            FROM facts WHERE starts_at<=now()""",
                uid=who.user_id,
                staff=False,
                lecturer=True,
                student=False,
            )
        )
    return {**lecturer, **counts, **work, "week": week}


def fee_options(conn, who):
    return {
        "programme_id": rows(
            conn,
            "SELECT programme_id AS id,programme_name AS label FROM uslp.programmes WHERE is_active ORDER BY programme_name",
        ),
        "student_id": rows(
            conn,
            "SELECT student_id AS id,concat(student_number,' · ',full_name) AS label FROM uslp.v_student_directory ORDER BY student_id",
        ),
        "semester_id": rows(
            conn,
            "SELECT semester_id AS id,concat(semester_name,' / ',session_name) AS label FROM uslp.semesters JOIN uslp.academic_sessions USING(academic_session_id) ORDER BY semesters.starts_on DESC",
        ),
    }


OPERATIONS = {
    f.__name__: f
    for f in (
        invite_account,
        schedule_class,
        change_schedule,
        teaching_offerings,
        fee_options,
        review_work,
        list_resources,
        list_submissions,
        create_resource,
        update_resource,
        submit_work,
        download_coursework,
        list_timetable,
        list_fees,
        record_fee,
        reverse_fee,
        list_accounts,
        list_role_permissions,
        set_account_active,
    )
}


def fee_balances(conn, who, limit=100, offset=0):
    return {
        "items": rows(
            conn,
            """WITH totals AS (
        SELECT f.student_id,f.semester_id,f.currency,
        sum(CASE WHEN f.kind='charge' THEN f.amount WHEN b.kind='charge' THEN -f.amount ELSE 0 END) AS charged,
        sum(CASE WHEN f.kind='payment' THEN f.amount WHEN b.kind='payment' THEN -f.amount ELSE 0 END) AS paid
        FROM uslp.fee_entries f LEFT JOIN uslp.fee_entries b ON f.reverses_id=b.id
        WHERE :manage OR EXISTS(SELECT 1 FROM uslp.student_accounts a WHERE a.student_id=f.student_id AND a.user_id=:uid)
        GROUP BY f.student_id,f.semester_id,f.currency)
        SELECT d.student_number,d.full_name,t.semester_name,y.session_name,currency,charged,paid,charged-paid AS balance
        FROM totals JOIN uslp.v_student_directory d USING(student_id) JOIN uslp.semesters t USING(semester_id)
        JOIN uslp.academic_sessions y USING(academic_session_id)
        ORDER BY student_id,semester_id,currency LIMIT :limit OFFSET :offset""",
            uid=who.user_id,
            manage="finance.manage" in who.permissions,
            **page(offset, limit),
        )
    }


def list_fee_structures(conn, who, limit=100, offset=0):
    return {
        "items": rows(
            conn,
            """SELECT f.id,p.programme_name,y.session_name,t.semester_name,f.category,f.amount,
        f.currency,f.version FROM uslp.fee_structures f JOIN uslp.programmes p USING(programme_id)
        JOIN uslp.semesters t USING(semester_id) JOIN uslp.academic_sessions y USING(academic_session_id)
        WHERE :manage OR EXISTS(SELECT 1 FROM uslp.student_accounts a JOIN uslp_portal.students s USING(student_id)
        WHERE a.user_id=:uid AND s.programme_id=f.programme_id)
        ORDER BY f.id LIMIT :limit OFFSET :offset""",
            uid=who.user_id,
            manage="finance.manage" in who.permissions,
            **page(offset, limit),
        )
    }


def save_fee_structure(
    conn, who, category, amount, currency, programme_id=None, semester_id=None, id=None, version=None
):
    params = money(amount, currency)
    params["category"] = label(category, 120)
    if id is None:
        return one(
            conn,
            """INSERT INTO uslp.fee_structures(programme_id,semester_id,category,amount,currency)
            VALUES(:prog,:sem,:category,:amount,:currency) RETURNING id,version""",
            prog=positive(programme_id),
            sem=positive(semester_id),
            **params,
        )
    return one(
        conn,
        """UPDATE uslp.fee_structures SET category=:category,amount=:amount,currency=:currency,
        version=version+1 WHERE id=:id AND version=:version RETURNING id,version""",
        id=positive(id),
        version=positive(version),
        **params,
    )


OPERATIONS.update({f.__name__: f for f in (fee_balances, list_fee_structures, save_fee_structure)})
