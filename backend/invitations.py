"""Single-use activation for new student and lecturer accounts on verified team HTTPS."""

import hashlib
import secrets
from sqlalchemy import text
from .portal_data import PortalError, label, one


def invite_account(conn, who, role, profile_id, username):
    if role not in ("Student", "Lecturer"):
        raise PortalError("Choose a student or lecturer profile.")
    username = label(username, 80).lower()
    profile_id = label(profile_id, 40)
    if role == "Student":
        profile = one(
            conn,
            """SELECT s.student_id AS id,s.full_name AS name,a.user_id
            FROM uslp_portal.students s LEFT JOIN uslp.student_accounts a USING(student_id)
            WHERE s.student_number=:code AND s.status='active' FOR UPDATE OF s""",
            code=profile_id,
        )
    else:
        profile = one(
            conn,
            """SELECT lecturer_id AS id,concat_ws(' ',first_name,last_name) AS name,user_id
            FROM uslp.lecturers WHERE staff_number=:code AND is_active FOR UPDATE""",
            code=profile_id,
        )
    uid = profile["user_id"]
    if uid is None:
        uid = one(
            conn,
            """INSERT INTO uslp.users(username,display_name,is_active)
            VALUES(:username,:name,false) RETURNING user_id AS id""",
            username=username,
            name=profile["name"],
        )["id"]
        conn.execute(
            text(
                "INSERT INTO uslp.user_roles SELECT :uid,role_id FROM uslp.roles WHERE role_name=:role"
            ),
            dict(uid=uid, role=role),
        )
        if role == "Student":
            conn.execute(
                text("INSERT INTO uslp.student_accounts(student_id,user_id) VALUES(:id,:uid)"),
                dict(id=profile["id"], uid=uid),
            )
        else:
            conn.execute(
                text("UPDATE uslp.lecturers SET user_id=:uid WHERE lecturer_id=:id"),
                dict(id=profile["id"], uid=uid),
            )
    else:
        one(
            conn,
            """SELECT user_id FROM uslp.users u WHERE user_id=:uid AND username=:username
            AND NOT is_active AND password_hash IS NULL AND
            ARRAY(SELECT r.role_name::text FROM uslp.user_roles ur JOIN uslp.roles r USING(role_id)
                  WHERE ur.user_id=u.user_id)=ARRAY[CAST(:role AS text)] FOR UPDATE""",
            uid=uid,
            username=username,
            role=role,
        )
    code = secrets.token_urlsafe(32)
    digest = hashlib.sha256(code.encode()).hexdigest()
    conn.execute(
        text("""INSERT INTO uslp.account_invitations(user_id,token_digest,expires_at,issued_by)
        VALUES(:uid,:digest,now()+interval '1 day',:actor) ON CONFLICT(user_id) DO UPDATE SET
        token_digest=excluded.token_digest,expires_at=excluded.expires_at,issued_by=excluded.issued_by"""),
        dict(uid=uid, digest=digest, actor=who.user_id),
    )
    return {"username": username, "activation_code": code}


def activate_invitation(conn, hasher, username, activation_code, password):
    if not isinstance(password, str) or not 12 <= len(password) <= 256:
        raise PortalError("Use a password of 12–256 characters.")
    if not isinstance(activation_code, str) or len(activation_code) != 43:
        raise PortalError("Invalid or expired invitation.", 403)
    params = {
        "name": label(username, 80).lower(),
        "digest": hashlib.sha256(activation_code.encode()).hexdigest(),
    }
    uid = conn.scalar(
        text("""SELECT u.user_id FROM uslp.account_invitations i JOIN uslp.users u USING(user_id)
        WHERE u.username=:name AND i.token_digest=:digest AND i.expires_at>clock_timestamp()
        AND NOT u.is_active AND u.password_hash IS NULL AND NOT EXISTS (
        SELECT 1 FROM uslp.user_roles ur JOIN uslp.roles r USING(role_id)
        WHERE ur.user_id=u.user_id AND r.role_name NOT IN ('Student','Lecturer'))
        AND (EXISTS (SELECT 1 FROM uslp.student_accounts a JOIN uslp_portal.students s USING(student_id)
        WHERE a.user_id=u.user_id AND s.status='active') OR EXISTS(SELECT 1 FROM uslp.lecturers l
        WHERE l.user_id=u.user_id AND l.is_active)) FOR UPDATE OF u,i"""),
        params,
    )
    if uid is None:
        raise PortalError("Invalid or expired invitation.", 403)
    conn.execute(text("SELECT set_config('uslp.actor_user_id',:uid,true)"), {"uid": str(uid)})
    conn.execute(
        text("UPDATE uslp.users SET password_hash=:hash,is_active=true WHERE user_id=:uid"),
        dict(uid=uid, hash=hasher.hash(password)),
    )
    conn.execute(text("DELETE FROM uslp.account_invitations WHERE user_id=:uid"), {"uid": uid})
    return {"activated": True}
