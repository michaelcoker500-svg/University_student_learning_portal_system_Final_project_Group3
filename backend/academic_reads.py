"""Authenticated academic directory and personal inbox operations."""
from sqlalchemy import text
from .portal_data import PortalError, positive, label, rows, snapshot


def academic_records(conn, who, resource, query="", id=None, limit=50, offset=0):
    searchable = {
        "students": ("number", "name", "programme"),
        "courses": ("code", "title", "department"),
        "enrollments": ("student_number", "student", "course_code", "course", "term"),
    }
    if not isinstance(resource, str) or resource not in searchable:
        raise PortalError("Choose students, courses or enrollments.")
    if not who.permissions.intersection({resource + ".view", resource + ".view_own"}):
        raise PortalError("Access denied.", 403)
    if not isinstance(query, str) or len(query) > 200:
        raise PortalError("Search text must be at most 200 characters.")
    positive(limit, 200)
    if type(offset) is not int or offset < 0:
        raise PortalError("Invalid offset.")
    if id is not None:
        positive(id)
    needle = query.strip().casefold()
    visible = snapshot(conn, who)[resource]
    found = [r for r in visible if (id is None or r["id"] == id)
             and any(needle in str(r.get(k) or "").casefold() for k in searchable[resource])]
    return {"records": found[offset:offset+limit], "total": len(found)}


def notifications(conn, who, limit=50, offset=0):
    positive(limit, 200)
    if type(offset) is not int or offset < 0:
        raise PortalError("Invalid offset.")
    uid = who.user_id
    items = rows(conn, """
        SELECT n.notification_id AS id,n.title,n.message,n.created_at::text AS created_at,
               r.read_at::text AS read_at
        FROM uslp.notifications n LEFT JOIN uslp.notification_reads r USING(notification_id)
        WHERE n.recipient_user_id=:uid ORDER BY n.created_at DESC,n.notification_id DESC
        LIMIT :limit OFFSET :offset""", uid=uid, limit=limit, offset=offset)
    count = conn.execute(text("""
        SELECT count(*) FROM uslp.notifications n LEFT JOIN uslp.notification_reads r USING(notification_id)
        WHERE n.recipient_user_id=:uid AND r.notification_id IS NULL"""), {"uid": uid}).scalar_one()
    return {"items": items, "unread": count}


def mark_notifications_read(conn, who, id=None, all=False):
    if type(all) is not bool or (id is None) != all:
        raise PortalError("Supply a notification id or explicitly set all to true.")
    if id is not None:
        positive(id)
    conn.execute(text("SELECT set_config('uslp.actor_user_id',:uid,true)"), {"uid":str(who.user_id)})
    result = conn.execute(text("""
        INSERT INTO uslp.notification_reads(notification_id)
        SELECT notification_id FROM uslp.notifications WHERE recipient_user_id=:uid
          AND (CAST(:id AS bigint) IS NULL OR notification_id=:id)
        ON CONFLICT(notification_id) DO NOTHING"""), {"uid":who.user_id,"id":id})
    return {"marked": result.rowcount}


def send_notification(conn, who, recipient_id, title, message):
    if not who.staff or "notifications.send" not in who.permissions:
        raise PortalError("Access denied.",403)
    conn.execute(text("SELECT set_config('uslp.actor_user_id',:uid,true)"), {"uid":str(who.user_id)})
    result = conn.execute(text("""
        INSERT INTO uslp.notifications(recipient_user_id,title,message)
        VALUES (:recipient,:title,:message) RETURNING notification_id"""),
        {"recipient":positive(recipient_id),"title":label(title,160),"message":label(message,4000)})
    return {"id":result.scalar_one()}


READS = {f.__name__: f for f in (academic_records, notifications)}
WRITES = {f.__name__: f for f in (mark_notifications_read, send_notification)}
OPERATIONS = {**READS, **WRITES}
