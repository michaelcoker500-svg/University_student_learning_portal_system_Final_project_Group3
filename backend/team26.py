"""Release 26. All handlers use the portal's authenticated transaction."""

import json, base64
from sqlalchemy import text
from .portal_data import positive, label, one, rows, PortalError
from .live_modules import MANAGE, scope, page
from .attendance import OFFERINGS, read_scope, stamp


def listing(c, sql, limit, offset, **args):
    page(offset, limit)
    result = rows(
        c, sql + " LIMIT :limit OFFSET :offset", limit=limit + 1, offset=offset, **args
    )
    return dict(
        items=result[:limit],
        next_offset=offset + limit if len(result) > limit else None,
    )


def event(c, w, action, **details):
    c.execute(
        text(
            "INSERT INTO uslp.team_events(actor,action,details) VALUES(:u,:a,CAST(:d AS jsonb))"
        ),
        dict(u=w.user_id, a=action, d=json.dumps(details)),
    )


def search(q):
    if not isinstance(q, str) or len(q) > 100:
        raise PortalError("Search up to 100 characters.")
    return q.strip().lower()


def list_classes(c, w, limit=100, offset=0, term_id=None, query=""):
    return listing(
        c,
        """SELECT g.*,p.programme_name,t.semester_name,t.academic_session_id,y.session_name AS academic_year,
    count(m.id) members,g.capacity-count(m.id) available FROM uslp.academic_classes g
    JOIN uslp.programmes p USING(programme_id) JOIN uslp.semesters t USING(semester_id) JOIN uslp.academic_sessions y USING(academic_session_id)
    LEFT JOIN uslp.class_memberships m ON m.class_id=g.id AND m.left_at IS NULL
    WHERE (CAST(:t AS bigint) IS NULL OR g.semester_id=:t) AND strpos(lower(g.name),:q)>0
    GROUP BY g.id,p.programme_name,t.semester_name,t.academic_session_id,y.session_name ORDER BY g.id""",
        limit,
        offset,
        t=positive(term_id) if term_id is not None else None,
        q=search(query),
    )


def class_members(c, w, class_id, limit=100, offset=0):
    return listing(
        c,
        """SELECT m.id membership_id,m.id version,m.student_id,d.student_number official_id,d.full_name,m.joined_at
    FROM uslp.class_memberships m JOIN uslp.v_student_directory d USING(student_id)
    WHERE m.class_id=:i AND m.left_at IS NULL ORDER BY m.student_id""",
        limit,
        offset,
        i=positive(class_id),
    )


def my_classes(c, w, limit=100, offset=0):
    return listing(
        c,
        """SELECT g.id,g.name,g.programme_id,g.semester_id,m.joined_at,m.left_at
    FROM uslp.student_accounts a JOIN uslp.class_memberships m USING(student_id)
    JOIN uslp.academic_classes g ON g.id=m.class_id WHERE a.user_id=:u ORDER BY m.id DESC""",
        limit,
        offset,
        u=w.user_id,
    )


def class_history(c, w, student_id, limit=100, offset=0):
    return listing(
        c,
        "SELECT m.*,g.name FROM uslp.class_memberships m JOIN uslp.academic_classes g ON g.id=m.class_id WHERE m.student_id=:s ORDER BY m.id DESC",
        limit,
        offset,
        s=positive(student_id),
    )


def eligible_class_students(c, w, class_id, limit=100, offset=0, query=""):
    return listing(
        c,
        """SELECT s.student_number AS student_id,s.student_id official_id,s.first_name,s.last_name
    FROM uslp.academic_classes g JOIN uslp.students s USING(programme_id)
    WHERE strpos(lower(concat_ws(' ',s.student_id,s.first_name,s.last_name)),:q)>0 AND g.id=:i AND NOT g.archived AND s.status='active' AND NOT EXISTS(SELECT FROM uslp.class_memberships m
    WHERE m.student_id=s.student_number AND m.semester_id=g.semester_id AND m.left_at IS NULL) ORDER BY s.student_number""",
        limit,
        offset,
        i=positive(class_id),
        q=search(query),
    )


def create_class(c, w, programme_id, term_id, name, capacity):
    return one(
        c,
        """INSERT INTO uslp.academic_classes(programme_id,semester_id,name,capacity)
    VALUES(:p,:s,:n,:k) RETURNING id,version""",
        p=positive(programme_id),
        s=positive(term_id),
        n=label(name, 80),
        k=positive(capacity, 10000),
    )


def lock_class(c, i):
    return one(
        c,
        "SELECT * FROM uslp.academic_classes WHERE id=:i AND NOT archived FOR UPDATE",
        i=positive(i),
    )


def edit_class(c, w, class_id, version, name, capacity):
    id = class_id
    lock_class(c, id)
    return one(
        c,
        """UPDATE uslp.academic_classes SET name=:n,capacity=:k,version=version+1
    WHERE id=:i AND version=:v AND :k>=(SELECT count(*) FROM uslp.class_memberships WHERE class_id=:i AND left_at IS NULL)
    RETURNING id,version""",
        i=id,
        v=positive(version),
        n=label(name, 80),
        k=positive(capacity, 10000),
    )


def archive_class(c, w, id, version):
    lock_class(c, id)
    return one(
        c,
        """UPDATE uslp.academic_classes SET archived=true,version=version+1 WHERE id=:i AND version=:v
    AND NOT EXISTS(SELECT FROM uslp.class_memberships WHERE class_id=:i AND left_at IS NULL) RETURNING id,version""",
        i=id,
        v=positive(version),
    )


def bulk_allocate_students(c, w, class_id, student_ids):
    if type(student_ids) != list or not 1 <= len(student_ids) <= 100:
        raise PortalError("Select 1–100 students.")
    ids = sorted(positive(i) for i in student_ids)
    if len(set(ids)) != len(ids):
        raise PortalError("Repeated student.")
    g = lock_class(c, class_id)
    added = []
    for i in ids:
        added.append(
            one(
                c,
                """INSERT INTO uslp.class_memberships(class_id,semester_id,student_id,joined_by)
        VALUES(:g,:t,:s,:u) RETURNING id,student_id""",
                g=g["id"],
                t=g["semester_id"],
                s=i,
                u=w.user_id,
            )
        )
        c.execute(
            text("""INSERT INTO uslp.notifications(recipient_user_id,title,message)
        SELECT user_id,'Class allocation',:m FROM uslp.student_accounts WHERE student_id=:s"""),
            dict(m=g["name"], s=i),
        )
    return {"id": class_id, "members": added}


def allocate_student(c, w, class_id, student_id):
    return bulk_allocate_students(c, w, class_id, [student_id])["members"][0]


def remove_class_member(c, w, membership_id, reason):
    return one(
        c,
        """UPDATE uslp.class_memberships SET left_at=clock_timestamp(),left_by=:u,reason=:r
    WHERE id=:i AND left_at IS NULL RETURNING id,student_id,semester_id,class_id""",
        u=w.user_id,
        r=label(reason, 300),
        i=positive(membership_id),
    )


def transfer_student(c, w, membership_id, class_id, reason):
    g = lock_class(c, class_id)
    m = remove_class_member(c, w, membership_id, reason)
    if m["semester_id"] != g["semester_id"] or class_id == m["class_id"]:
        raise PortalError("Choose a different class in the same semester.")
    return allocate_student(c, w, class_id, m["student_id"])


def restore_submission_version(c, w, submission_id, version, previous_version, reason):
    from .academic_ops import resubmit_work

    reason = label(reason, 300)
    old = one(
        c,
        """SELECT p.answer,p.filename,p.contents FROM uslp.previous_attempts p
    JOIN uslp.student_submissions s ON s.id=p.submission_id JOIN uslp.enrollments e ON e.enrollment_id=s.enrollment_id
    JOIN uslp.student_accounts a ON a.student_id=e.student_id WHERE p.submission_id=:i AND p.version=:v AND a.user_id=:u""",
        i=positive(submission_id),
        v=positive(previous_version),
        u=w.user_id,
    )
    file = (
        None
        if old["contents"] is None
        else dict(
            filename=old["filename"], base64=base64.b64encode(old["contents"]).decode()
        )
    )
    result = resubmit_work(c, w, submission_id, version, old["answer"], file)
    event(
        c,
        w,
        "restore_submission_version",
        submission_id=submission_id,
        restored=previous_version,
        replaced=version,
        reason=reason,
    )
    return result


def qr_session_history(c, w, limit=100, offset=0):
    return listing(
        c,
        OFFERINGS
        + """SELECT o.course_code,o.semester_id,o.academic_year_id,s.class_session_id,s.offering_id,s.starts_at,s.topic,
    q.expires_at,q.closed_at,CASE WHEN q.closed_at IS NOT NULL THEN 'closed' WHEN q.expires_at<=now() THEN 'expired' ELSE 'open' END status,
    (SELECT count(*) FROM uslp.qr_checkins k JOIN uslp.attendance a USING(attendance_id) WHERE a.class_session_id=s.class_session_id) checkins
    FROM offerings o JOIN uslp.class_sessions s USING(offering_id) JOIN uslp.qr_windows q USING(class_session_id)
    WHERE o.team_access ORDER BY s.starts_at DESC,s.class_session_id DESC""",
        limit,
        offset,
        **read_scope(w),
    )


def qr_checkin_report(c, w, class_session_id, missing_only=False, limit=100, offset=0):
    if type(missing_only) != bool:
        raise PortalError("Use true or false.")
    return listing(
        c,
        OFFERINGS
        + """SELECT e.enrollment_id,e.student_id,d.full_name,d.student_number official_id,
    a.status,k.checked_at,k.attendance_id IS NULL AS missing_qr FROM offerings o JOIN uslp.class_sessions s USING(offering_id)
    JOIN uslp.qr_windows q USING(class_session_id) JOIN uslp.enrollments e ON e.offering_id=s.offering_id
    JOIN uslp.v_student_directory d ON d.student_id=e.student_id
    LEFT JOIN uslp.attendance a ON a.enrollment_id=e.enrollment_id AND a.class_session_id=s.class_session_id
    LEFT JOIN uslp.qr_checkins k ON k.attendance_id=a.attendance_id
    WHERE o.team_access AND s.class_session_id=:i AND ((e.status='enrolled' AND e.enrolled_on<=(s.starts_at AT TIME ZONE 'UTC')::date)
    OR a.attendance_id IS NOT NULL) AND (NOT :missing OR k.attendance_id IS NULL) ORDER BY e.student_id""",
        limit,
        offset,
        i=positive(class_session_id),
        missing=missing_only,
        **read_scope(w),
    )


def scheduled_notifications(c, w, limit=100, offset=0):
    return listing(
        c,
        """SELECT j.*,CASE WHEN j.sent_at IS NOT NULL THEN 'sent' WHEN j.cancelled_at IS NOT NULL THEN 'cancelled'
    WHEN j.failure IS NOT NULL THEN 'blocked' WHEN j.due_at<=now() THEN 'overdue' ELSE 'pending' END state
    FROM uslp.reminder_jobs j JOIN uslp.course_offerings o USING(offering_id) WHERE (:manage OR j.author_id=:uid) AND """
        + MANAGE
        + " ORDER BY j.id DESC",
        limit,
        offset,
        **scope(w),
    )


def manage_notification(
    c, w, id, revision, action, title=None, message=None, due_at=None
):
    args = dict(i=positive(id), v=positive(revision), **scope(w))
    if action == "edit":
        args.update(t=label(title, 80), m=label(message, 500), d=stamp(due_at))
        change = "title=:t,message=:m,due_at=:d"
    elif action == "cancel":
        change = "cancelled_at=now()"
    elif action == "retry":
        change = "due_at=now(),failure=NULL"
    else:
        raise PortalError("Choose edit, cancel or retry.")
    result = one(
        c,
        "UPDATE uslp.reminder_jobs j SET revision=j.revision+1,"
        + change
        + """
    FROM uslp.course_offerings o WHERE o.offering_id=j.offering_id AND j.id=:i AND j.revision=:v
    AND j.sent_at IS NULL AND j.cancelled_at IS NULL AND (:manage OR j.author_id=:uid) AND """
        + MANAGE
        + (" AND j.failure IS NOT NULL" if action == "retry" else "")
        + " RETURNING j.id,j.revision",
        **args,
    )
    event(c, w, "manage_notification", id=id, action_taken=action)
    return result


def operation_history(c, w, limit=100, offset=0, start=None, end=None, operation=None):
    return listing(
        c,
        FIELDS + OPS + " ORDER BY h.happened_at DESC,h.id DESC",
        limit,
        offset,
        **filters(w, start, end, operation),
    )


def team_history(c, w, limit=100, offset=0):
    return listing(
        c,
        "SELECT h.*,u.username FROM uslp.team_events h JOIN uslp.users u ON u.user_id=h.actor ORDER BY h.id DESC",
        limit,
        offset,
    )


def access_catalogue(c, w):
    return dict(
        roles=rows(c, "SELECT role_id,role_name FROM uslp.roles ORDER BY role_id"),
        permissions=rows(
            c,
            "SELECT permission_code,description FROM uslp.permissions ORDER BY permission_code",
        ),
        assignments=rows(
            c,
            "SELECT role_name,permission_code FROM uslp.role_permissions JOIN uslp.roles USING(role_id) JOIN uslp.permissions USING(permission_id) ORDER BY 1,2",
        ),
    )


def change_access(c, w, role, enabled, reason, user_id=None, permission=None):
    if (user_id is None) == (permission is None) or type(enabled) != bool:
        raise PortalError("Select exactly one target and an enabled flag.")
    args = dict(
        u=positive(user_id) if user_id is not None else None,
        r=label(role, 50),
        p=label(permission, 80) if permission is not None else None,
        b=enabled,
    )
    if not c.scalar(text("SELECT uslp.change_access26(:u,:r,:p,:b)"), args):
        raise PortalError("Restricted or unchanged access request.", 409)
    event(
        c,
        w,
        "change_access",
        role=role,
        enabled=enabled,
        user_id=user_id,
        permission=permission,
        reason=label(reason, 300),
    )
    return dict(id=user_id or role, changed=True)


def actions(w):
    p = w.permissions
    out = set()
    if w.staff and {"students.view", "enrollments.view"} <= p:
        out.update(
            (
                "list_classes",
                "class_members",
                "eligible_class_students",
                "class_history",
            )
        )
        if "academics.manage" in p:
            out.update(("create_class", "edit_class", "archive_class"))
        if "enrollments.create" in p:
            out.update(("allocate_student", "bulk_allocate_students"))
        if "enrollments.update" in p:
            out.add("remove_class_member")
            if "enrollments.create" in p:
                out.add("transfer_student")
    if w.read_scope("courses")["student"]:
        out.update(("my_classes", "restore_submission_version"))
    if "attendance.view" in p and (w.staff or "Lecturer" in w.roles):
        out.update(("qr_session_history", "qr_checkin_report"))
    if w.staff and "audit.view" in p:
        out.update(("operation_history", "team_history"))
    if scope(w)["manage"] or scope(w)["teach"]:
        out.update(
            (
                "scheduled_notifications",
                "manage_notification",
                "document_versions",
                "download_resource_version",
                "restore_resource_version",
            )
        )
    if w.staff and "users.manage" in p:
        out.add("team_status")
    if "Super Administrator" in w.roles and "roles.manage" in p:
        out.update(("access_catalogue", "change_access"))
    return out


READS = (
    list_classes,
    class_members,
    eligible_class_students,
    class_history,
    my_classes,
    qr_session_history,
    qr_checkin_report,
    scheduled_notifications,
    operation_history,
    team_history,
    access_catalogue,
)
WRITES = (
    create_class,
    edit_class,
    archive_class,
    bulk_allocate_students,
    allocate_student,
    remove_class_member,
    transfer_student,
    restore_submission_version,
    manage_notification,
    change_access,
)

RESOURCE_LINK = (
    """ FROM uslp.document_history h JOIN uslp.teaching_resources r ON r.id=h.resource_id
 JOIN uslp.course_offerings o ON o.offering_id=r.offering_id WHERE h.resource_id=:i AND NOT r.archived AND """
    + MANAGE
)


def document_versions(c, w, resource_id, limit=100, offset=0):
    return listing(
        c,
        "SELECT h.id,h.filename,h.uploaded_at,h.uploaded_by,h.sha256,r.version AS current_version"
        + RESOURCE_LINK
        + " ORDER BY h.id DESC",
        limit,
        offset,
        i=positive(resource_id),
        **scope(w),
    )


def version_data(c, w, resource_id, document_id):
    import hashlib
    from .documents import validate

    h = one(
        c,
        "SELECT h.filename,h.contents,h.sha256" + RESOURCE_LINK + " AND h.id=:d",
        i=positive(resource_id),
        d=positive(document_id),
        **scope(w),
    )
    data = bytes(h["contents"])
    if hashlib.sha256(data).hexdigest() != h["sha256"]:
        raise PortalError("Historical checksum mismatch.", 409)
    validate(h["filename"], data, False)
    return dict(filename=h["filename"], base64=base64.b64encode(data).decode())


def download_resource_version(c, w, resource_id, document_id):
    data = version_data(c, w, resource_id, document_id)
    event(
        c,
        w,
        "download_resource_version",
        resource_id=resource_id,
        document_id=document_id,
    )
    return data


def restore_resource_version(c, w, resource_id, document_id, version, reason):
    from .live_modules import attachment

    data = version_data(c, w, resource_id, document_id)
    result = one(
        c,
        """UPDATE uslp.teaching_resources r SET published=false,version=r.version+1 FROM uslp.course_offerings o
    WHERE r.id=:i AND r.version=:v AND r.offering_id=o.offering_id AND NOT r.archived AND """
        + MANAGE
        + " RETURNING r.id,r.version",
        **scope(w),
        i=resource_id,
        v=positive(version),
    )
    # Preserve a legacy current attachment if it was uploaded before document history.
    import hashlib

    current = rows(
        c,
        "SELECT filename,contents FROM uslp.coursework_files WHERE resource_id=:i",
        i=resource_id,
    )
    for item in current:
        c.execute(
            text("""INSERT INTO uslp.document_history(resource_id,filename,contents,sha256)
        SELECT :i,:n,:data,:hash WHERE NOT EXISTS(SELECT FROM uslp.document_history WHERE resource_id=:i AND filename=:n AND sha256=:hash)"""),
            dict(
                i=resource_id,
                n=item["filename"],
                data=bytes(item["contents"]),
                hash=hashlib.sha256(item["contents"]).hexdigest(),
            ),
        )
    attachment(c, "resource_id", resource_id, data)
    event(
        c,
        w,
        "restore_resource_version",
        resource_id=resource_id,
        document_id=document_id,
        reason=label(reason, 300),
    )
    return result


def team_status(c, w):
    return one(
        c,
        """SELECT 26 backend_release,now() server_time,
    (SELECT count(*) FROM uslp.reminder_jobs WHERE failure IS NOT NULL AND cancelled_at IS NULL AND sent_at IS NULL) blocked,
    (SELECT count(*) FROM uslp.reminder_jobs WHERE failure IS NULL AND cancelled_at IS NULL AND sent_at IS NULL AND due_at<=now()) overdue,
    (SELECT count(*) FROM uslp.academic_classes WHERE NOT archived) active_classes,
    (SELECT count(*) FROM uslp.class_memberships WHERE left_at IS NULL) active_memberships""",
    )


READS += (document_versions, download_resource_version, team_status)
WRITES += (restore_resource_version,)


def get_class_details(c, w, class_id):
    return one(
        c,
        """SELECT g.*,g.semester_id term_id,(SELECT count(*) FROM uslp.class_memberships m WHERE m.class_id=g.id AND left_at IS NULL) members FROM uslp.academic_classes g WHERE g.id=:i""",
        i=positive(class_id),
    )


def class_statistics(c, w, class_id):
    g = get_class_details(c, w, class_id)
    g["by_status"] = rows(
        c,
        "SELECT s.status,count(*) total FROM uslp.class_memberships m JOIN uslp.students s ON s.student_number=m.student_id WHERE m.class_id=:i AND left_at IS NULL GROUP BY s.status",
        i=class_id,
    )
    return g


def class_students(c, w, class_id, limit=100, offset=0):
    return class_members(c, w, class_id, limit, offset)


def add_class_student(c, w, class_id, student_id, version):
    if lock_class(c, class_id)["version"] != positive(version):
        raise PortalError("Refresh the class.", 409)
    m = allocate_student(c, w, class_id, student_id)
    return dict(**m, version=m["id"], state="active")


def remove_class_student(c, w, membership_id, version, reason):
    if positive(version) != positive(membership_id):
        raise PortalError("Refresh membership.", 409)
    return dict(
        **remove_class_member(c, w, membership_id, reason),
        state="ended",
        version=version,
    )


def transfer_class_student(c, w, membership_id, destination_class_id, version, reason):
    if positive(version) != positive(membership_id):
        raise PortalError("Refresh membership.", 409)
    m = transfer_student(c, w, membership_id, destination_class_id, reason)
    return dict(**m, previous_membership=membership_id, state="active", version=m["id"])


def document_history(c, w, document_id, limit=100, offset=0):
    return document_versions(c, w, document_id, limit, offset)


def document_version_details(c, w, document_id, version_id):
    return one(
        c,
        "SELECT h.id,h.filename,h.uploaded_by,h.uploaded_at,h.sha256,r.version current_version"
        + RESOURCE_LINK
        + " AND h.id=:v",
        **scope(w),
        i=positive(document_id),
        v=positive(version_id),
    )


def download_document_version(c, w, document_id, version_id):
    return download_resource_version(c, w, document_id, version_id)


def restore_document_version(c, w, document_id, version_id, expected_version, reason):
    return dict(
        **restore_resource_version(
            c, w, document_id, version_id, expected_version, reason
        ),
        state="draft",
    )


def list_roles(c, w, limit=100, offset=0):
    return listing(
        c,
        """SELECT r.role_id,r.role_name,r.description,ARRAY(SELECT permission_id FROM uslp.role_permissions p WHERE p.role_id=r.role_id ORDER BY permission_id) permission_ids, ARRAY(SELECT permission_id FROM uslp.role_permissions p WHERE p.role_id=r.role_id ORDER BY permission_id) version FROM uslp.roles r ORDER BY role_id""",
        limit,
        offset,
    )


def list_permissions(c, w, limit=100, offset=0):
    return listing(
        c,
        "SELECT permission_id,permission_code,description FROM uslp.permissions ORDER BY permission_id",
        limit,
        offset,
    )


def get_user_roles(c, w, user_id):
    return one(
        c,
        """SELECT user_id,login_epoch AS version,ARRAY(SELECT role_id FROM uslp.user_roles r WHERE r.user_id=u.user_id ORDER BY role_id) role_ids FROM uslp.users u WHERE user_id=:i""",
        i=positive(user_id),
    )


def access_lock(c):
    c.execute(text("SELECT pg_advisory_xact_lock(hashtext('uslp.access26'))"))


def role_change(c, w, user_id, role_id, version, reason, enable):
    access_lock(c)
    if type(version) != int or get_user_roles(c, w, user_id)["version"] != version:
        raise PortalError("Refresh the account.", 409)
    role = one(
        c, "SELECT role_name FROM uslp.roles WHERE role_id=:i", i=positive(role_id)
    )["role_name"]
    change_access(c, w, role, enable, reason, user_id=user_id)
    return get_user_roles(c, w, user_id)


def assign_user_role(c, w, user_id, role_id, version, reason):
    return role_change(c, w, user_id, role_id, version, reason, True)


def remove_user_role(c, w, user_id, role_id, version, reason):
    return role_change(c, w, user_id, role_id, version, reason, False)


def update_role_permissions(c, w, role_id, permission_ids, version, reason):
    access_lock(c)
    if not isinstance(permission_ids, list) or len(permission_ids) > 200:
        raise PortalError("Use a permission ID list.")
    desired = {positive(i) for i in permission_ids}
    role = one(
        c, "SELECT role_name FROM uslp.roles WHERE role_id=:i", i=positive(role_id)
    )["role_name"]
    current = [
        r["permission_id"]
        for r in rows(
            c,
            "SELECT permission_id FROM uslp.role_permissions WHERE role_id=:i ORDER BY permission_id",
            i=role_id,
        )
    ]
    if (
        type(version) != list
        or any(type(x) != int for x in version)
        or version != current
    ):
        raise PortalError("Refresh permissions.", 409)
    if len(desired) != len(permission_ids) or not desired or desired == set(current):
        raise PortalError("Choose a changed nonempty grant set without duplicates.")
    for pid in sorted(desired.symmetric_difference(current)):
        code = one(
            c,
            "SELECT permission_code FROM uslp.permissions WHERE permission_id=:i",
            i=pid,
        )["permission_code"]
        change_access(c, w, role, pid in desired, reason, permission=code)
    return dict(id=role_id, permission_ids=sorted(desired), version=sorted(desired))


def role_change_history(c, w, user_id=None, role_id=None, limit=100, offset=0):
    args = dict(
        u=positive(user_id) if user_id is not None else None,
        r=positive(role_id) if role_id is not None else None,
    )
    return listing(
        c,
        """SELECT id,actor,happened_at,details FROM uslp.team_events WHERE action='change_access'
    AND (CAST(:u AS bigint) IS NULL OR details->>'user_id'=CAST(:u AS text))
    AND (CAST(:r AS bigint) IS NULL OR details->>'role'=(SELECT role_name FROM uslp.roles WHERE role_id=:r)) ORDER BY id DESC""",
        limit,
        offset,
        **args,
    )


def dates(start, end):
    a = stamp(start) if start is not None else None
    b = stamp(end) if end is not None else None
    if a and b and a >= b:
        raise PortalError("End must be later than start.")
    return dict(start=a, end=b)


TIME = " (CAST(:start AS timestamptz) IS NULL OR h.happened_at>=:start) AND (CAST(:end AS timestamptz) IS NULL OR h.happened_at<:end)"
OPS = (
    """ FROM uslp.operation_history h LEFT JOIN uslp.users u ON u.user_id=h.actor WHERE (:fin OR h.operation !~* '(payment|fee|financ|installment)') AND """
    + TIME
    + " AND (CAST(:op AS text) IS NULL OR h.operation=:op)"
)
FIELDS = "SELECT h.id,h.happened_at,u.username,h.operation,h.record_key"


def filters(w, start, end, operation):
    return dict(
        **dates(start, end),
        fin="finance.manage" in w.permissions,
        op=label(operation, 100) if operation is not None else None,
    )


def operation_details(c, w, operation_id):
    return one(
        c,
        FIELDS + OPS + " AND h.id=:i",
        i=positive(operation_id),
        **filters(w, None, None, None),
    )


def activity_summary(c, w, start=None, end=None, operation=None, limit=100, offset=0):
    return listing(
        c,
        "SELECT h.operation,count(*) total"
        + OPS
        + " GROUP BY h.operation ORDER BY h.operation",
        limit,
        offset,
        **filters(w, start, end, operation),
    )


def export_activity_report(c, w, start, end, operation=None, format="csv"):
    import csv, io

    if format != "csv" or not start or not end:
        raise PortalError("Choose CSV with start and end.")
    items = rows(
        c,
        FIELDS + OPS + " ORDER BY h.id DESC LIMIT 1001",
        **filters(w, start, end, operation),
    )
    if len(items) > 1000:
        raise PortalError("Narrow the time range to 1000 events.")
    f = io.StringIO()
    writer = csv.writer(f)
    writer.writerow(["id", "time", "account", "operation", "key"])
    for r in items:
        writer.writerow(
            [
                "'" + str(v)
                if str(v).lstrip().startswith(("=", "+", "-", "@"))
                else str(v)
                for v in r.values()
            ]
        )
    event(c, w, "export_activity_report", count=len(items))
    return dict(
        filename="activity.csv", base64=base64.b64encode(f.getvalue().encode()).decode()
    )


def qr_attendance_history(
    c, w, offering_id=None, start=None, end=None, limit=100, offset=0
):
    return listing(
        c,
        OFFERINGS
        + """SELECT o.offering_id,o.course_code,s.class_session_id,s.starts_at AS happened_at,q.closed_at,q.expires_at
    FROM offerings o JOIN uslp.class_sessions s USING(offering_id) JOIN uslp.qr_windows q USING(class_session_id)
    WHERE o.team_access AND (CAST(:oid AS bigint) IS NULL OR o.offering_id=:oid) AND """
        + TIME.replace("h.happened_at", "s.starts_at")
        + " ORDER BY s.starts_at DESC,s.class_session_id DESC",
        limit,
        offset,
        oid=positive(offering_id) if offering_id is not None else None,
        **dates(start, end),
        **read_scope(w),
    )


def qr_session_summary(c, w, class_session_id):
    return one(
        c,
        OFFERINGS
        + """SELECT s.class_session_id,
    count(*) FILTER(WHERE a.status='present') present,count(*) FILTER(WHERE a.status='absent') absent,
    count(*) FILTER(WHERE a.status='late') late,count(*) FILTER(WHERE a.status='excused') excused,
    count(k.attendance_id) qr,count(a.attendance_id)-count(k.attendance_id) non_qr
    FROM offerings o JOIN uslp.class_sessions s USING(offering_id) JOIN uslp.qr_windows q USING(class_session_id)
    LEFT JOIN uslp.attendance a ON a.class_session_id=s.class_session_id LEFT JOIN uslp.qr_checkins k ON k.attendance_id=a.attendance_id
    WHERE o.team_access AND s.class_session_id=:i GROUP BY s.class_session_id""",
        i=positive(class_session_id),
        **read_scope(w),
    )


def student_qr_history(c, w, student_id=None, limit=100, offset=0):
    return listing(
        c,
        OFFERINGS
        + """SELECT a.class_session_id,e.student_id,o.course_code,k.checked_at,a.status FROM offerings o
    JOIN uslp.enrollments e USING(offering_id) JOIN uslp.attendance a USING(enrollment_id) JOIN uslp.qr_checkins k USING(attendance_id)
    WHERE (CAST(:i AS bigint) IS NULL OR e.student_id=:i) AND (o.team_access OR (:student AND EXISTS(SELECT FROM uslp.student_accounts x WHERE x.student_id=e.student_id AND x.user_id=:uid)))
    ORDER BY k.checked_at DESC,k.attendance_id""",
        limit,
        offset,
        i=positive(student_id) if student_id is not None else None,
        **read_scope(w),
    )


JOBS = (
    """ FROM uslp.reminder_jobs j JOIN uslp.course_offerings o USING(offering_id) WHERE (:manage OR j.author_id=:uid) AND """
    + MANAGE
)
STATE = """CASE WHEN j.sent_at IS NOT NULL THEN 'sent' WHEN j.cancelled_at IS NOT NULL THEN 'cancelled' WHEN j.failure IS NOT NULL THEN 'blocked' WHEN j.due_at<=now() THEN 'overdue' ELSE 'pending' END"""


def list_scheduled_announcements(
    c, w, offering_id=None, state=None, limit=100, offset=0
):
    if state not in (None, "pending", "sent", "blocked", "overdue", "cancelled"):
        raise PortalError("Unknown state.")
    return listing(
        c,
        "SELECT j.*,j.revision version,"
        + STATE
        + " state"
        + JOBS
        + " AND (CAST(:i AS bigint) IS NULL OR j.offering_id=:i) AND (CAST(:st AS text) IS NULL OR "
        + STATE
        + "=:st) ORDER BY j.id DESC",
        limit,
        offset,
        **scope(w),
        i=positive(offering_id) if offering_id is not None else None,
        st=state,
    )


def edit_scheduled_announcement(c, w, job_id, version, due_at, title, message):
    r = manage_notification(c, w, job_id, version, "edit", title, message, due_at)
    return dict(id=job_id, version=r["revision"])


def cancel_scheduled_announcement(c, w, job_id, version, reason):
    reason = label(reason, 300)
    r = manage_notification(c, w, job_id, version, "cancel")
    event(c, w, "cancellation", id=job_id, reason=reason)
    return dict(id=job_id, version=r["revision"], state="cancelled")


def retry_notification(c, w, job_id, version):
    return manage_notification(c, w, job_id, version, "retry")


def notification_delivery_summary(c, w, job_id):
    return one(
        c,
        "SELECT j.id,j.sent_at,j.revision version,j.failure,j.delivered_count,j.cancelled_at,"
        + STATE
        + " state"
        + JOBS
        + " AND j.id=:i",
        i=positive(job_id),
        **scope(w),
    )


def deadline_delivery_history(c, w, job_id, limit=100, offset=0):
    notification_delivery_summary(c, w, job_id)
    return listing(
        c,
        """SELECT id,happened_at,details FROM uslp.team_events
      WHERE action='announcement' AND details->>'job_id'=CAST(:job AS text) ORDER BY id DESC""",
        limit,
        offset,
        job=job_id,
    )


def deliver(c, job):
    # Same audience as dashboard_events.announce without broadcast. One delivery per active account.
    r = c.execute(
        text("""WITH audience AS (
      SELECT user_id FROM uslp.user_roles JOIN uslp.roles USING(role_id) WHERE role_name IN ('Administrator','Super Administrator')
      UNION SELECT user_id FROM uslp.teaching_assignments JOIN uslp.lecturers USING(lecturer_id) WHERE offering_id=:offering_id AND is_active
      UNION SELECT user_id FROM uslp.student_accounts JOIN uslp.enrollments USING(student_id) WHERE offering_id=:offering_id AND status='enrolled')
      INSERT INTO uslp.notifications(recipient_user_id,title,message)
      SELECT u.user_id,:title,c.course_code||' · '||:message FROM audience JOIN uslp.users u USING(user_id)
      JOIN uslp.course_offerings o ON o.offering_id=:offering_id JOIN uslp.courses c ON c.course_id=o.course_id WHERE u.is_active"""),
        job,
    )
    c.execute(
        text(
            "UPDATE uslp.reminder_jobs SET delivered_count=:n,sent_at=now(),revision=revision+1 WHERE id=:i"
        ),
        dict(n=r.rowcount, i=job["id"]),
    )


_base_actions = actions


def published_actions(w):
    a = _base_actions(w)
    if "list_classes" in a:
        a.update(("get_class_details", "class_students", "class_statistics"))
    if "allocate_student" in a:
        a.add("add_class_student")
    if "remove_class_member" in a:
        a.add("remove_class_student")
    if "transfer_student" in a:
        a.add("transfer_class_student")
    if "change_access" in a:
        a.update(
            (
                "list_roles",
                "list_permissions",
                "get_user_roles",
                "assign_user_role",
                "remove_user_role",
                "update_role_permissions",
                "role_change_history",
            )
        )
    if "document_versions" in a:
        a.update(
            (
                "document_history",
                "document_version_details",
                "download_document_version",
                "restore_document_version",
            )
        )
    if "operation_history" in a:
        a.update(("operation_details", "activity_summary"))
        if "audit.export" in w.permissions:
            a.add("export_activity_report")
    if "qr_session_history" in a:
        a.update(("qr_attendance_history", "qr_session_summary", "student_qr_history"))
    if w.read_scope("attendance")["student"]:
        a.add("student_qr_history")
    if "scheduled_notifications" in a:
        a.update(
            (
                "list_scheduled_announcements",
                "edit_scheduled_announcement",
                "cancel_scheduled_announcement",
                "retry_notification",
                "deadline_delivery_history",
                "notification_delivery_summary",
            )
        )
    return a - HIDDEN


HIDDEN = {
    "change_access",
    "manage_notification",
    "allocate_student",
    "transfer_student",
    "remove_class_member",
    "document_versions",
    "download_resource_version",
    "restore_resource_version",
    "scheduled_notifications",
    "class_members",
}
actions = published_actions
READS = tuple(f for f in READS if f.__name__ not in HIDDEN) + (
    get_class_details,
    class_students,
    class_statistics,
    list_roles,
    list_permissions,
    get_user_roles,
    role_change_history,
    document_history,
    document_version_details,
    download_document_version,
    operation_details,
    activity_summary,
    export_activity_report,
    qr_attendance_history,
    qr_session_summary,
    student_qr_history,
    list_scheduled_announcements,
    deadline_delivery_history,
    notification_delivery_summary,
)
WRITES = tuple(f for f in WRITES if f.__name__ not in HIDDEN) + (
    add_class_student,
    remove_class_student,
    transfer_class_student,
    assign_user_role,
    remove_user_role,
    update_role_permissions,
    restore_document_version,
    edit_scheduled_announcement,
    cancel_scheduled_announcement,
    retry_notification,
)
