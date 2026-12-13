import hashlib
from .phone_page import origin
import secrets
from datetime import timedelta
from sqlalchemy import text
from .attendance import OFFERINGS, write_scope
from .portal_data import PortalError, positive


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def managed(conn, who, sid):
    sid = positive(sid)
    if "attendance.record" not in who.permissions or not (who.staff or "Lecturer" in who.roles):
        raise PortalError("Attendance recording permission required.", 403)
    row = (
        conn.execute(
            text(
                OFFERINGS
                + """
        SELECT s.*,clock_timestamp() AS now FROM uslp.class_sessions s
        JOIN offerings o USING(offering_id) WHERE s.class_session_id=:sid
        AND o.team_access AND NOT coalesce((to_jsonb(s)->>'cancelled')::boolean,false)
        FOR SHARE OF s"""
            ),
            {**write_scope(who), "sid": sid},
        )
        .mappings()
        .first()
    )
    if row is None:
        raise PortalError("Session unavailable.", 404)
    return row


def open_qr_session(conn, who, class_session_id, present_minutes, token_minutes):
    session = managed(conn, who, class_session_id)
    positive(token_minutes, 1440)
    positive(present_minutes, 1440)
    now = session["now"]
    if not session["starts_at"] <= now < session["ends_at"]:
        raise PortalError("Open check-in during the scheduled class.")
    token = secrets.token_urlsafe(32)
    expires = min(session["ends_at"], now + timedelta(minutes=token_minutes))
    window = conn.execute(
        text("""INSERT INTO uslp.qr_windows
        (class_session_id,token_hash,present_until,expires_at) VALUES (:sid,:hash,:present,:expires)
        ON CONFLICT (class_session_id) DO NOTHING RETURNING class_session_id"""),
        {
            "sid": class_session_id,
            "hash": digest(token),
            "expires": expires,
            "present": min(
                session["ends_at"], session["starts_at"] + timedelta(minutes=present_minutes)
            ),
        },
    )
    if window.scalar() is None:
        closed = conn.scalar(
            text("SELECT closed_at IS NOT NULL FROM uslp.qr_windows WHERE class_session_id=:id"),
            {"id": class_session_id},
        )
        if closed:
            raise PortalError("Attendance has already been closed for this class.", 409)
        raise PortalError("A QR window already exists. Choose Refresh existing QR code.", 409)
    if origin():
        conn.execute(
            text("UPDATE uslp.qr_windows SET phone_required=true WHERE class_session_id=:i"),
            {"i": class_session_id},
        )
    return {"token": display_token(token, bool(origin())), "expires_at": expires.isoformat()}


def refresh_qr_token(conn, who, class_session_id, token_minutes):
    managed(conn, who, class_session_id)
    positive(token_minutes, 1440)
    token = secrets.token_urlsafe(32)
    expiry = conn.execute(
        text("""UPDATE uslp.qr_windows w SET token_hash=:hash,
        expires_at=least(s.ends_at,clock_timestamp()+make_interval(mins=>:minutes))
        FROM uslp.class_sessions s WHERE s.class_session_id=w.class_session_id
        AND w.class_session_id=:sid AND w.closed_at IS NULL AND s.ends_at>clock_timestamp()
        RETURNING w.expires_at"""),
        {"hash": digest(token), "minutes": token_minutes, "sid": class_session_id},
    ).scalar()
    if expiry is None:
        raise PortalError("No open QR session.", 409)
    required = conn.scalar(
        text("SELECT phone_required FROM uslp.qr_windows WHERE class_session_id=:i"),
        {"i": class_session_id},
    )
    return {"token": display_token(token, required), "expires_at": expiry.isoformat()}


def display_token(token, required):
    if required and not origin():
        raise PortalError("Restore the configured phone origin to refresh this window.", 409)
    return origin() + "/attendance/verify#" + token if required else token


def issue_code(conn, who, token):
    return _verify(conn, who, token, True)


def submit_qr_attendance(conn, who, token):
    return _verify(conn, who, token, False)


def _verify(conn, who, token, issue):
    if "Student" not in who.roles or not who.read_scope("attendance")["student"]:
        raise PortalError("Student attendance access required.", 403)
    if not isinstance(token, str) or not token.isascii():
        raise PortalError("Invalid code.")
    redeem = not issue and len(token) == 12
    if not redeem and len(token) != 43:
        raise PortalError("Invalid QR token.", 400)
    params = {"hash": digest(token.upper() if redeem else token), "uid": who.user_id}
    if redeem:
        params["hash"] = conn.scalar(
            text("SELECT token_hash FROM uslp.phone_codes WHERE code_hash=:hash AND user_id=:uid"),
            params,
        )
        if not params["hash"]:
            raise PortalError("Invalid verification code.", 409)
    window = (
        conn.execute(
            text("""SELECT w.*, s.offering_id, (s.starts_at AT TIME ZONE 'UTC')::date AS day
        FROM uslp.qr_windows w JOIN uslp.class_sessions s USING(class_session_id)
        WHERE token_hash=:hash AND NOT s.cancelled AND s.starts_at<=clock_timestamp() AND s.ends_at>clock_timestamp() FOR UPDATE OF w"""),
            params,
        )
        .mappings()
        .first()
    )
    now = conn.scalar(text("SELECT clock_timestamp()"))
    if window is None or window["closed_at"] or now >= window["expires_at"]:
        raise PortalError(
            "This QR code expired, was refreshed, or was closed. Scan the displayed code again.", 409
        )
    if window["phone_required"] != (issue or redeem):
        raise PortalError("Scan on your phone and enter the personal verification code.", 403)
    eid = conn.scalar(
        text("""SELECT e.enrollment_id FROM uslp.enrollments e
        JOIN uslp.student_accounts a USING(student_id) WHERE a.user_id=:uid
        AND e.offering_id=:offering AND e.status='enrolled' AND e.enrolled_on<=:day FOR SHARE OF e"""),
        {"uid": who.user_id, "offering": window["offering_id"], "day": window["day"]},
    )
    if eid is None:
        raise PortalError(
            "Your linked student profile needs an active enrolment in this offering on the class date.",
            403,
        )
    if issue:
        code = secrets.token_hex(6).upper()
        expires = min(window["expires_at"], now + timedelta(minutes=2))
        conn.execute(
            text("""INSERT INTO uslp.phone_codes(user_id,class_session_id,token_hash,code_hash,expires_at)
         VALUES(:uid,:sid,:hash,:code,:expires) ON CONFLICT(user_id,class_session_id)
         DO UPDATE SET token_hash=excluded.token_hash,code_hash=excluded.code_hash,expires_at=excluded.expires_at,used_at=NULL"""),
            dict(**params, sid=window["class_session_id"], code=digest(code), expires=expires),
        )
        return {"code": code, "expires_at": expires.isoformat()}
    if redeem and not conn.scalar(
        text("""UPDATE uslp.phone_codes SET used_at=clock_timestamp()
        WHERE user_id=:uid AND class_session_id=:sid AND code_hash=:code AND token_hash=:hash
        AND used_at IS NULL AND expires_at>clock_timestamp() RETURNING true"""),
        dict(**params, sid=window["class_session_id"], code=digest(token.upper())),
    ):
        raise PortalError("Expired or previously used verification code.", 409)
    status = "present" if now <= window["present_until"] else "late"
    aid = conn.execute(
        text("""INSERT INTO uslp.attendance
        (enrollment_id,class_session_id,status,recorded_by) VALUES (:eid,:sid,:status,:uid)
        ON CONFLICT DO NOTHING RETURNING attendance_id"""),
        {"eid": eid, "sid": window["class_session_id"], "uid": who.user_id, "status": status},
    ).scalar()
    if aid is None:
        raise PortalError("Attendance already recorded. Check your history.", 409)
    conn.execute(text("INSERT INTO uslp.qr_checkins(attendance_id) VALUES (:id)"), {"id": aid})
    # Create one unread notice per active assigned lecturer in this transaction.
    # Only the successful attendance insert gets here, including phone redemption.
    conn.execute(text("""
        INSERT INTO uslp.notifications (recipient_user_id, title, message)
        SELECT DISTINCT u.user_id, 'QR attendance · ' || initcap(a.status),
               concat(d.first_name, ' ', d.last_name, ' (', d.student_number,
                      ') checked in as ', a.status, ' · ', c.course_code,
                      ' · ', coalesce(nullif(s.topic, ''), 'Class'), ' · Session #', s.class_session_id)
        FROM uslp.attendance a
        JOIN uslp.enrollments e ON e.enrollment_id = a.enrollment_id
        JOIN uslp.v_student_directory d ON d.student_id = e.student_id
        JOIN uslp.class_sessions s ON s.class_session_id = a.class_session_id
        JOIN uslp.course_offerings o ON o.offering_id = s.offering_id
        JOIN uslp.courses c ON c.course_id = o.course_id
        JOIN uslp.teaching_assignments ta ON ta.offering_id = o.offering_id
        JOIN uslp.lecturers l ON l.lecturer_id = ta.lecturer_id AND l.is_active
        JOIN uslp.users u ON u.user_id = l.user_id AND u.is_active
        WHERE a.attendance_id = :id AND u.user_id <> :student
    """), {"id": aid, "student": who.user_id})
    return {"attendance_id": aid, "status": status}


def close_qr_session(conn, who, class_session_id):
    managed(conn, who, class_session_id)
    closed = conn.execute(
        text("""UPDATE uslp.qr_windows SET closed_at=clock_timestamp()
        WHERE class_session_id=:sid AND closed_at IS NULL RETURNING closed_at"""),
        {"sid": class_session_id},
    ).scalar()
    if closed is None:
        raise PortalError("No open QR session.", 409)
    result = conn.execute(
        text("""INSERT INTO uslp.attendance(enrollment_id,class_session_id,status,recorded_by)
        SELECT e.enrollment_id,s.class_session_id,'absent',:uid FROM uslp.class_sessions s
        JOIN uslp.enrollments e USING(offering_id) WHERE s.class_session_id=:sid AND e.status='enrolled'
        AND e.enrolled_on <= (s.starts_at AT TIME ZONE 'UTC')::date ON CONFLICT DO NOTHING"""),
        {"sid": class_session_id, "uid": who.user_id},
    )
    return {"absent_added": result.rowcount}


OPERATIONS = {
    f.__name__: f for f in (open_qr_session, refresh_qr_token, submit_qr_attendance, close_qr_session)
}
