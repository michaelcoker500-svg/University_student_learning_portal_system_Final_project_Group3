"""Stage 7 attendance operations for the authenticated Group Three service."""

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import text

from .portal_data import ASSIGNED, PortalError, label, positive

STATUSES = ("present", "absent", "late", "excused")
DIMENSIONS = ("offering_id", "course_id", "semester_id", "academic_year_id")
SESSION_FILTERS = (*DIMENSIONS, "class_session_id", "from_date", "to_date")
MARK_FILTERS = (*SESSION_FILTERS, "student_id")

# team_access is evaluated per offering, including for accounts with several roles.
# A student can see a past class after withdrawal if it contains their own mark.
OFFERINGS = f"""
WITH offering_rights AS (
    SELECT o.offering_id, c.course_id, c.course_code, c.course_title,
           t.semester_id, t.semester_name, t.starts_on, t.ends_on,
           y.academic_session_id AS academic_year_id, y.session_name AS academic_year,
           (:staff OR (:lecturer AND {ASSIGNED})) AS team_access
    FROM uslp.course_offerings o
    JOIN uslp.courses c USING (course_id)
    JOIN uslp.semesters t USING (semester_id)
    JOIN uslp.academic_sessions y USING (academic_session_id)
), offerings AS (
    SELECT r.* FROM offering_rights r
    WHERE r.team_access OR (:student AND EXISTS (
        SELECT 1 FROM uslp.enrollments e
        JOIN uslp.student_accounts sa ON sa.student_id=e.student_id
        WHERE e.offering_id=r.offering_id AND sa.user_id=:uid
    ))
)
"""
REGISTER = OFFERINGS + """
, enrolled AS (
    SELECT e.enrollment_id, e.student_id, e.offering_id, e.status, e.enrolled_on,
           d.student_number, concat_ws(' ',d.first_name,d.last_name) AS student_name
    FROM uslp.enrollments e
    JOIN offerings o USING (offering_id)
    JOIN uslp.v_student_directory d ON d.student_id=e.student_id
    WHERE o.team_access OR (:student AND EXISTS (
        SELECT 1 FROM uslp.student_accounts sa
        WHERE sa.student_id=e.student_id AND sa.user_id=:uid
    ))
), sessions AS (
    SELECT o.*, c.class_session_id, c.starts_at, c.ends_at, c.topic
    FROM offerings o JOIN uslp.class_sessions c USING (offering_id)
    WHERE NOT coalesce((to_jsonb(c)->>'cancelled')::boolean,false) AND (o.team_access OR EXISTS (
        SELECT 1 FROM enrolled e WHERE e.offering_id=o.offering_id AND (
            (e.status='enrolled' AND e.enrolled_on <= (c.starts_at AT TIME ZONE 'UTC')::date)
            OR EXISTS (SELECT 1 FROM uslp.attendance a
                       WHERE a.enrollment_id=e.enrollment_id AND a.class_session_id=c.class_session_id)
        )
    ))
), roster AS (
    SELECT s.class_session_id, e.enrollment_id, e.student_id, e.student_number, e.student_name,
           e.enrolled_on, e.status AS enrollment_status,
           a.attendance_id, a.status, a.created_at, a.updated_at AS version
    FROM sessions s JOIN enrolled e ON e.offering_id=s.offering_id
    LEFT JOIN uslp.attendance a ON a.enrollment_id=e.enrollment_id
                               AND a.class_session_id=s.class_session_id
    WHERE a.attendance_id IS NOT NULL OR
          (e.status='enrolled' AND e.enrolled_on <= (s.starts_at AT TIME ZONE 'UTC')::date)
), facts AS (
    SELECT s.*, r.enrollment_id, r.student_id, r.student_number, r.student_name,
           r.enrolled_on, r.enrollment_status, r.attendance_id, r.status, r.created_at, r.version
    FROM sessions s LEFT JOIN roster r USING (class_session_id)
)
"""
OFFERING_COLUMNS = """offering_id,course_id,course_code,course_title,semester_id,semester_name,
                      academic_year_id,academic_year"""
SESSION_COLUMNS = OFFERING_COLUMNS + ",class_session_id,starts_at,ends_at,topic"
MARK_COLUMNS = SESSION_COLUMNS + """,enrollment_id,student_id,student_number,student_name,
                                      attendance_id,status,created_at,version"""
COUNTS = """
    count(DISTINCT class_session_id) AS total_sessions, count(attendance_id) AS marked,
    count(*) FILTER (WHERE status='present') AS present,
    count(*) FILTER (WHERE status='absent') AS absent,
    count(*) FILTER (WHERE status='late') AS late,
    count(*) FILTER (WHERE status='excused') AS excused,
    count(*) FILTER (WHERE enrollment_id IS NOT NULL AND attendance_id IS NULL) AS unmarked,
    round(100.0 * count(*) FILTER (WHERE status IN ('present','late')) /
          nullif(count(*) FILTER (WHERE status IN ('present','late','absent')),0),2) AS percentage
"""
GROUPS = {
    "offering": ("offering_id", "course_code", "course_title", "semester_id", "academic_year_id"),
    "course": ("course_id", "course_code", "course_title"),
    "student": ("student_id", "student_number", "student_name"),
    "semester": ("semester_id", "semester_name", "academic_year_id", "academic_year"),
    "academic_year": ("academic_year_id", "academic_year"),
}


def stamp(value):
    if not isinstance(value, str) or len(value) > 40 or "T" not in value:
        raise PortalError("Use an ISO timestamp with T and a UTC offset.")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.utcoffset() is None:
            raise ValueError
        return parsed.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        raise PortalError("Use an ISO timestamp with a valid UTC offset.") from None


def mark_status(value):
    if value not in STATUSES:
        raise PortalError("Use present, absent, late or excused.")
    return value


def output_row(row):
    def value(item):
        if isinstance(item, datetime):
            return item.astimezone(timezone.utc).isoformat()
        if isinstance(item, date):
            return item.isoformat()
        if isinstance(item, Decimal):
            return float(item)
        return item
    return {key: value(item) for key, item in row.items()}


def result_one(conn, sql, params):
    row = conn.execute(text(sql), params).mappings().first()
    if row is None:
        raise PortalError("That record is unavailable to this account.", 404)
    return output_row(row)


def page(conn, sql, params, limit, offset):
    positive(limit, 200)
    if type(offset) is not int or not 0 <= offset <= 2**63 - 1:
        raise PortalError("Offset must be a non-negative whole number.")
    query = text(sql + " LIMIT :fetch_size OFFSET :skip")
    data = conn.execute(query, {**params, "fetch_size": limit+1, "skip": offset}).mappings().all()
    return {"items": [output_row(r) for r in data[:limit]],
            "next_offset": offset + limit if len(data) > limit else None}


def where(filters, allowed):
    if filters is None:
        filters = {}
    if not isinstance(filters, dict) or set(filters).difference(allowed):
        raise PortalError("Unknown or invalid attendance filter.")
    terms, params = [], {}
    for key, value in filters.items():
        if key in ("from_date", "to_date"):
            try:
                parsed = date.fromisoformat(value)
                if parsed.isoformat() != value:
                    raise ValueError
            except (TypeError, ValueError):
                raise PortalError("Dates must use YYYY-MM-DD.") from None
            params[key] = parsed
            op = ">=" if key == "from_date" else "<="
            terms.append(f"(starts_at AT TIME ZONE 'UTC')::date {op} :{key}")
        else:
            params[key] = positive(value)
            terms.append(f"{key} = :{key}")
    if "from_date" in params and "to_date" in params and params["from_date"] > params["to_date"]:
        raise PortalError("The end date precedes the start date.")
    return " AND ".join(terms) or "true", params


def read_scope(who):
    return who.read_scope("attendance")


def write_scope(who):
    return {"uid": who.user_id, "staff": who.staff, "lecturer": "Lecturer" in who.roles, "student": False}


def attendance_offerings(conn, who, filters=None, limit=100, offset=0):
    clause, params = where(filters, DIMENSIONS)
    sql = OFFERINGS + f"SELECT {OFFERING_COLUMNS},starts_on,ends_on FROM offerings WHERE {clause} ORDER BY offering_id"
    return page(conn, sql, {**read_scope(who), **params}, limit, offset)


def attendance_sessions(conn, who, filters=None, limit=100, offset=0):
    clause, params = where(filters, SESSION_FILTERS)
    sql = REGISTER + f"SELECT {SESSION_COLUMNS} FROM sessions WHERE {clause} ORDER BY starts_at DESC,class_session_id DESC"
    return page(conn, sql, {**read_scope(who), **params}, limit, offset)


def attendance_eligible(conn, who, class_session_id, limit=100, offset=0):
    params = {**read_scope(who), "id": positive(class_session_id)}
    result_one(conn, REGISTER + "SELECT class_session_id FROM sessions WHERE class_session_id=:id", params)
    return page(conn, REGISTER + """
        SELECT enrollment_id,student_id,student_number,student_name,enrolled_on,attendance_id,status,version
        FROM facts WHERE class_session_id=:id AND enrollment_status='enrolled'
        ORDER BY student_number,enrollment_id""", params, limit, offset)


def attendance_register(conn, who, filters=None, status=None, limit=100, offset=0):
    clause, params = where(filters, MARK_FILTERS)
    if status is not None:
        params["status"] = mark_status(status)
        clause += " AND status=:status"
    sql = REGISTER + f"""SELECT {MARK_COLUMNS} FROM facts WHERE attendance_id IS NOT NULL AND {clause}
                          ORDER BY starts_at DESC,class_session_id DESC,attendance_id DESC"""
    return page(conn, sql, {**read_scope(who), **params}, limit, offset)


def student_attendance_history(conn, who, student_id, filters=None, limit=100, offset=0):
    where(filters, SESSION_FILTERS)
    filters = dict(filters or {}, student_id=positive(student_id))
    return {"records": attendance_register(conn, who, filters, limit=limit, offset=offset),
            "summary": summary(conn, who, filters)}


def summary(conn, who, filters=None):
    clause, params = where(filters, MARK_FILTERS)
    return result_one(conn, REGISTER + f"SELECT {COUNTS} FROM facts WHERE {clause}",
                      {**read_scope(who), **params})


def attendance_reports(conn, who, group_by="offering", filters=None, limit=100, offset=0):
    if not isinstance(group_by, str) or group_by not in GROUPS:
        raise PortalError("Group by offering, course, student, semester or academic_year.")
    clause, params = where(filters, MARK_FILTERS)
    keys = ", ".join(GROUPS[group_by])
    if group_by == "student":
        clause += " AND student_id IS NOT NULL"
    grouped = page(conn, REGISTER + f"""SELECT {keys}, {COUNTS} FROM facts WHERE {clause}
                   GROUP BY {keys} ORDER BY {GROUPS[group_by][0]}""",
                   {**read_scope(who), **params}, limit, offset)
    return {"group_by": group_by, "overall": summary(conn, who, filters), "groups": grouped}


def attendance_snapshot(conn, who, class_session_id=None, limit=50):
    filters = {} if class_session_id is None else {"class_session_id": positive(class_session_id)}
    eligible = None if not filters else attendance_eligible(conn, who, class_session_id, limit)
    return {"actions": available(who), "statuses": list(STATUSES),
            "offerings": attendance_offerings(conn, who, limit=limit),
            "sessions": attendance_sessions(conn, who, filters, limit),
            "records": attendance_register(conn, who, filters, limit=limit),
            "eligible": eligible, "summary": summary(conn, who, filters)}


def create_class_session(conn, who, offering_id, starts_at, ends_at, topic):
    start, end = stamp(starts_at), stamp(ends_at)
    if end <= start:
        raise PortalError("The session must end after it starts.")
    params = {**write_scope(who), "oid": positive(offering_id),
              "start": start, "end": end, "topic": label(topic, 180)}
    term = result_one(conn, OFFERINGS + "SELECT starts_on,ends_on FROM offerings WHERE offering_id=:oid", params)
    if start.date().isoformat() < term["starts_on"] or end.date().isoformat() > term["ends_on"]:
        raise PortalError("The session must fall within the offering's semester.")
    return result_one(conn, OFFERINGS + """
        INSERT INTO uslp.class_sessions(offering_id,starts_at,ends_at,topic)
        SELECT offering_id,:start,:end,:topic FROM offerings WHERE offering_id=:oid
        RETURNING class_session_id""", params)


def record_attendance(conn, who, class_session_id, marks):
    sid = positive(class_session_id)
    if not isinstance(marks, list) or not 1 <= len(marks) <= 200:
        raise PortalError("Submit between 1 and 200 marks in one batch.")
    wanted = {}
    for item in marks:
        if not isinstance(item, dict) or set(item) != {"enrollment_id", "status"}:
            raise PortalError("Each mark requires enrollment_id and status.")
        eid = positive(item["enrollment_id"])
        if eid in wanted:
            raise PortalError("An enrolment occurs twice in this batch.", 409)
        wanted[eid] = mark_status(item["status"])
    params = {**write_scope(who), "sid": sid, "ids": sorted(wanted)}
    result_one(conn, REGISTER + "SELECT class_session_id FROM sessions WHERE class_session_id=:sid", params)
    eligible = conn.execute(text(REGISTER + """
        SELECT enrollment_id,attendance_id FROM facts WHERE class_session_id=:sid
        AND enrollment_status='enrolled' AND enrollment_id=ANY(CAST(:ids AS bigint[]))"""), params).all()
    if len(eligible) != len(wanted):
        raise PortalError("An enrolment is unavailable or ineligible for this session.", 409)
    if any(r.attendance_id is not None for r in eligible):
        raise PortalError("An attendance mark already exists. Refresh the register.", 409)
    for eid in sorted(wanted):
        conn.execute(text("""CALL uslp.record_attendance(CAST(:eid AS bigint),CAST(:sid AS bigint),
                          CAST(:status AS text),CAST(:uid AS bigint))"""),
                     {"eid": eid, "sid": sid, "status": wanted[eid], "uid": who.user_id})
    rows = conn.execute(text("""SELECT attendance_id,enrollment_id,status,updated_at AS version
                  FROM uslp.attendance WHERE class_session_id=:sid AND enrollment_id=ANY(CAST(:ids AS bigint[]))
                  ORDER BY enrollment_id"""), params).mappings()
    return {"class_session_id": sid, "marks": [output_row(r) for r in rows]}


def correct_attendance(conn, who, attendance_id, status, reason, version):
    status, reason, expected = mark_status(status), label(reason, 2000), stamp(version)
    params = {**write_scope(who), "aid": positive(attendance_id)}
    before = result_one(conn, OFFERINGS + """
        SELECT a.status,a.updated_at AS version FROM uslp.attendance a
        JOIN uslp.class_sessions cs USING(class_session_id)
        JOIN offerings o ON o.offering_id=cs.offering_id
        WHERE a.attendance_id=:aid FOR UPDATE OF a""", params)
    if stamp(before["version"]) != expected:
        raise PortalError("The mark has changed. Refresh before correcting it.", 409)
    if before["status"] == status:
        raise PortalError("Choose a different status for the correction.")
    conn.execute(text("""CALL uslp.correct_attendance(CAST(:aid AS bigint),CAST(:status AS text),
                      CAST(:uid AS bigint),CAST(:reason AS text))"""),
                 {**params, "status": status, "reason": reason})
    return result_one(conn, """SELECT attendance_id,status,updated_at AS version
                         FROM uslp.attendance WHERE attendance_id=:aid""", params)


def attendance_changes(conn, who, attendance_id, limit=100, offset=0):
    params = {**read_scope(who), "student": False, "aid": positive(attendance_id)}
    result_one(conn, REGISTER + "SELECT attendance_id FROM facts WHERE attendance_id=:aid", params)
    return page(conn, """SELECT h.audit_id,h.occurred_at,h.actor_user_id,
                    coalesce(u.username,h.database_user) AS actor,h.operation,
                    h.old_data->>'status' AS old_status,h.new_data->>'status' AS new_status,
                    h.new_data->>'correction_reason' AS reason
                FROM uslp.audit_logs h LEFT JOIN uslp.users u ON u.user_id=h.actor_user_id
                WHERE h.table_name='attendance' AND h.record_key=jsonb_build_object('attendance_id',CAST(:aid AS bigint))
                ORDER BY h.occurred_at DESC,h.audit_id DESC""", params, limit, offset)


READS = {f.__name__: f for f in (attendance_offerings, attendance_sessions, attendance_eligible,
        attendance_register, student_attendance_history, attendance_reports, attendance_snapshot, attendance_changes)}
WRITES = {"create_class_session": ("attendance.record", create_class_session),
          "record_attendance": ("attendance.record", record_attendance),
          "correct_attendance": ("attendance.correct", correct_attendance)}
OPERATIONS = set(READS) | set(WRITES)


def permitted(who, action):
    if action in WRITES:
        permission, _ = WRITES[action]
        return permission in who.permissions and (who.staff or "Lecturer" in who.roles)
    scope = read_scope(who)
    if action == "attendance_changes":
        return "audit.view" in who.permissions and (scope["staff"] or scope["lecturer"])
    return scope["staff"] or scope["lecturer"] or scope["student"]


def available(who):
    return sorted(a for a in OPERATIONS if permitted(who, a))


def advertise(snapshot_data, who):
    snapshot_data["actions"].extend(available(who))
    return snapshot_data


def dispatch(conn, who, operation, fields, require_fields):
    if not permitted(who, operation):
        raise PortalError("This account lacks the required attendance permission.", 403)
    if operation in WRITES:
        _, operation_fn = WRITES[operation]
        conn.execute(text("SELECT set_config('uslp.actor_user_id',:actor,true)"), {"actor": str(who.user_id)})
    else:
        operation_fn = READS[operation]
    require_fields(operation_fn, (conn, who), fields)
    return operation_fn(conn, who, **fields)
