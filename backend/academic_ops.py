"""Additive operations. Each handler runs inside the authenticated service transaction."""

from sqlalchemy import text
from .portal_data import positive, label, one, rows, PortalError, add_enrollment
from .attendance import stamp
from .live_modules import scope, MANAGE, ENROLLED, page
from .dashboard_events import announce


def capabilities(w):
    a = {"search_portal", "calendar_events", "list_exams", "notification_summary"}
    if w.read_scope("courses")["student"]:
        a.update(
            [
                "advising_history",
                "available_surveys",
                "submit_survey",
                "registration_options",
                "request_registration",
                "my_registrations",
                "cancel_registration",
            ]
        )
    if "Student" in w.roles and "grades.own" in w.permissions:
        a.add("academic_progress")
    if w.staff and "enrollments.create" in w.permissions:
        a.update(["registration_queue", "decide_registration"])
    if w.staff and "academics.manage" in w.permissions:
        a.update(
            [
                "create_survey",
                "survey_summary",
                "set_registration_window",
                "save_calendar_event",
                "schedule_exam",
                "publish_calendar_event",
                "cancel_calendar_event",
                "admin_summary",
                "teaching_history",
                "schedule_announcement",
                "submission_report",
            ]
        )
    if "Lecturer" in w.roles and "grades.assigned" in w.permissions:
        a.update(["schedule_announcement", "submission_report"])
    if "Lecturer" in w.roles and "attendance.record" in w.permissions:
        a.update(["lecturer_check_in", "lecturer_check_out", "teaching_history"])
    if w.staff and "users.manage" in w.permissions:
        a.add("admin_health")
    if w.staff and any(w.allows(op) for op, _ in transfers.FIELDS.values()):
        a.update(["preview_import", "confirm_import"])
    if w.staff and "audit.view" in w.permissions:
        a.add("export_csv")
    if "finance.manage" in w.permissions:
        a.add("finance_report")
    if w.read_scope("courses")["student"]:
        a.update(["resubmit_work", "submission_history"])
    if "submission_report" in a:
        a.update(
            ["add_recommendation", "advising_history", "configure_assignment", "submission_history"]
        )
        if (w.staff and "grades.institution" in w.permissions) or (
            "Lecturer" in w.roles and "grades.assigned" in w.permissions
        ):
            a.update(["link_assignment", "save_submission_grade"])
    if "submission_history" in a:a.add("previous_file")
    return a | records24.actions(w) | team26.actions(w)


def interval(start, end):
    a, b = stamp(start), stamp(end)
    if a >= b:
        raise PortalError("The end must follow the start.")
    return a, b


def student(c, w):
    return one(
        c,
        """SELECT s.student_id FROM uslp.student_accounts a JOIN uslp_portal.students s USING(student_id)
    WHERE a.user_id=:u AND s.status='active'""",
        u=w.user_id,
    )["student_id"]


def tell(c, uid, title, message):
    c.execute(
        text("INSERT INTO uslp.notifications(recipient_user_id,title,message) VALUES(:u,:t,:m)"),
        dict(u=uid, t=title, m=message),
    )


def set_registration_window(c, w, offering_id, opens_at, closes_at, capacity):
    a, b = interval(opens_at, closes_at)
    args = dict(o=positive(offering_id), a=a, b=b, n=positive(capacity, 2147483647))
    one(c, "SELECT offering_id FROM uslp.course_offerings WHERE offering_id=:o FOR UPDATE", **args)
    one(
        c,
        "SELECT count(*) FROM uslp.enrollments WHERE offering_id=:o AND status='enrolled' HAVING count(*)<=:n",
        **args,
    )
    return one(
        c,
        """INSERT INTO uslp.registration_windows VALUES(:o,:a,:b,:n)
        ON CONFLICT(offering_id) DO UPDATE SET opens_at=:a,closes_at=:b,capacity=:n RETURNING *""",
        **args,
    )


OPTIONS = """SELECT o.offering_id,k.course_code,k.course_title,o.semester_id,r.closes_at,
 r.capacity-(SELECT count(*) FROM uslp.enrollments e WHERE e.offering_id=o.offering_id AND e.status='enrolled') AS seats
 FROM uslp.registration_windows r JOIN uslp.course_offerings o USING(offering_id) JOIN uslp.courses k USING(course_id)
 WHERE o.enrollment_open AND k.is_active AND clock_timestamp()>=r.opens_at AND clock_timestamp()<r.closes_at
 AND NOT EXISTS(SELECT 1 FROM uslp.prerequisites p WHERE p.course_id=o.course_id AND NOT EXISTS(
 SELECT 1 FROM uslp.enrollments e JOIN uslp.course_offerings v USING(offering_id) JOIN uslp.final_results r2 USING(enrollment_id)
 WHERE e.student_id=:s AND v.course_id=p.required_course AND r2.passed AND r2.state='approved'))
 AND NOT EXISTS(SELECT 1 FROM uslp.enrollments e WHERE e.offering_id=o.offering_id AND e.student_id=:s)"""


def registration_options(c, w, limit=100, offset=0):
    return {
        "items": rows(
            c,
            "SELECT * FROM ("
            + OPTIONS
            + """) x WHERE seats>0 AND NOT EXISTS(
    SELECT 1 FROM uslp.registration_requests q WHERE q.offering_id=x.offering_id AND q.student_id=:s AND state='pending')
    ORDER BY offering_id LIMIT :limit OFFSET :offset""",
            s=student(c, w),
            **page(offset, limit),
        )
    }


def check_seat(c, s, o):
    r = one(c, OPTIONS + " AND o.offering_id=:o FOR UPDATE OF r", s=s, o=o)
    if r["seats"] <= 0:
        raise PortalError("No seats available.", 409)


def request_registration(c, w, offering_id):
    s = student(c, w)
    check_seat(c, s, positive(offering_id))
    return one(
        c,
        "INSERT INTO uslp.registration_requests(student_id,offering_id) VALUES(:s,:o) RETURNING id,state",
        s=s,
        o=offering_id,
    )


def my_registrations(c, w, limit=100, offset=0):
    return {
        "items": rows(
            c,
            "SELECT id,offering_id,state,reason,created_at,decided_at FROM uslp.registration_requests WHERE student_id=:s ORDER BY id DESC LIMIT :limit OFFSET :offset",
            s=student(c, w),
            **page(offset, limit),
        )
    }


def registration_queue(c, w, limit=100, offset=0):
    return {
        "items": rows(
            c,
            """SELECT q.id,q.offering_id,d.student_number,d.full_name,q.created_at,k.course_code,o.semester_id
    FROM uslp.registration_requests q JOIN uslp.v_student_directory d USING(student_id)
    JOIN uslp.course_offerings o USING(offering_id) JOIN uslp.courses k USING(course_id)
    WHERE state='pending' ORDER BY q.id LIMIT :limit OFFSET :offset""",
            **page(offset, limit),
        )
    }


def cancel_registration(c, w, id):
    return one(
        c,
        """UPDATE uslp.registration_requests SET state='cancelled',decided_at=now(),decided_by=:u
    WHERE id=:i AND student_id=:s AND state='pending' RETURNING id,state""",
        u=w.user_id,
        i=positive(id),
        s=student(c, w),
    )


def decide_registration(c, w, id, decision, reason):
    if decision not in ("approve", "reject"):
        raise PortalError("Choose approve or reject.")
    r = one(
        c,
        """SELECT q.*,a.user_id FROM uslp.registration_requests q JOIN uslp.student_accounts a USING(student_id)
      JOIN uslp_portal.students s USING(student_id) WHERE q.id=:i AND q.state='pending' AND s.status='active' FOR UPDATE OF q""",
        i=positive(id),
    )
    if r["user_id"] == w.user_id:
        raise PortalError("Another registrar must review this request.", 403)
    result = one(
        c,
        "UPDATE uslp.registration_requests SET state=:state,reason=:reason,decided_at=now(),decided_by=:u WHERE id=:i RETURNING id,state",
        state="approved" if decision == "approve" else "rejected",
        reason=label(reason, 500),
        u=w.user_id,
        i=id,
    )
    if decision == "approve":
        check_seat(c, r["student_id"], r["offering_id"])
        result["enrollment_id"] = add_enrollment(c, w, r["student_id"], r["offering_id"])["id"]
    tell(
        c,
        r["user_id"],
        "Registration " + result["state"],
        f"Offering {r['offering_id']} · {reason.strip()}",
    )
    return result


def save_calendar_event(c, w, semester_id, kind, title, starts_at, ends_at, venue="", offering_id=None):
    if kind not in ("holiday", "deadline", "event", "exam"):
        raise PortalError("Invalid event type.")
    a, b = interval(starts_at, ends_at)
    if kind == "exam" or offering_id is not None:
        positive(offering_id)
    return one(
        c,
        """INSERT INTO uslp.calendar_entries(semester_id,kind,title,starts_at,ends_at,venue,offering_id,author_id)
    SELECT semester_id,:k,:t,:a,:b,:v,:o,:u FROM uslp.semesters WHERE semester_id=:s AND
    (CAST(:o AS bigint) IS NULL OR EXISTS(SELECT 1 FROM uslp.course_offerings WHERE semester_id=:s AND offering_id=:o))
    RETURNING id,version,published""",
        s=positive(semester_id),
        k=kind,
        t=label(title, 150),
        a=a,
        b=b,
        v=label(venue, 100) if venue != "" or kind == "exam" else "",
        o=offering_id,
        u=w.user_id,
    )


def schedule_exam(c, w, semester_id, offering_id, title, starts_at, ends_at, venue):
    return save_calendar_event(c, w, semester_id, "exam", title, starts_at, ends_at, venue, offering_id)


def publish_calendar_event(c, w, id, version):
    c.execute(text("SELECT pg_advisory_xact_lock(hashtext('uslp.schedule'))"))
    r = one(
        c,
        "SELECT * FROM uslp.calendar_entries WHERE id=:i AND version=:v AND NOT cancelled AND NOT published FOR UPDATE",
        i=positive(id),
        v=positive(version),
    )
    if r["kind"] == "exam" and c.scalar(
        text("""SELECT EXISTS(SELECT 1 FROM (
       SELECT offering_id,venue,starts_at,ends_at FROM uslp.calendar_entries WHERE kind='exam' AND published AND NOT cancelled
       UNION ALL SELECT offering_id,room,starts_at,ends_at FROM uslp.class_sessions WHERE NOT cancelled
       ) x WHERE x.starts_at<:ends_at AND x.ends_at>:starts_at AND (lower(trim(x.venue))=lower(:venue) OR x.offering_id=:offering_id
       OR EXISTS(SELECT 1 FROM uslp.enrollments a JOIN uslp.enrollments b USING(student_id)
       WHERE a.offering_id=x.offering_id AND b.offering_id=:offering_id AND a.status='enrolled' AND b.status='enrolled')
       OR EXISTS(SELECT 1 FROM uslp.teaching_assignments a JOIN uslp.teaching_assignments b USING(lecturer_id)
       WHERE a.offering_id=x.offering_id AND b.offering_id=:offering_id)))"""),
        r,
    ):
        raise PortalError("Exam overlaps a venue, class, lecturer or enrolled student.", 409)
    if r["offering_id"]:
        announce(c, r["offering_id"], "Calendar update", r["title"])
    return one(
        c,
        "UPDATE uslp.calendar_entries SET published=true,version=version+1 WHERE id=:i RETURNING id,version,published",
        i=id,
    )


def cancel_calendar_event(c, w, id, version):
    r = one(
        c,
        "UPDATE uslp.calendar_entries SET cancelled=true,version=version+1 WHERE id=:i AND version=:v AND NOT cancelled RETURNING id,version,published,offering_id,title",
        i=positive(id),
        v=positive(version),
    )
    if r["published"] and r["offering_id"]:
        announce(c, r["offering_id"], "Event cancelled", r["title"])
    return r


def calendar_events(c, w, semester_id, limit=100, offset=0, kind=None):
    if kind is not None:
        label(kind, 20)
    return {
        "items": rows(
            c,
            """SELECT x.* FROM uslp.calendar_entries x LEFT JOIN uslp.course_offerings o USING(offering_id)
    WHERE x.semester_id=:s AND x.kind=coalesce(:k,x.kind) AND NOT x.cancelled AND
    (:manage OR (x.published AND (x.offering_id IS NULL OR """
            + MANAGE
            + " OR (:student AND "
            + ENROLLED
            + ")))) ORDER BY x.starts_at,x.id LIMIT :limit OFFSET :offset",
            s=positive(semester_id),
            k=kind,
            **scope(w),
            **page(offset, limit),
        )
    }


def list_exams(c, w, semester_id, limit=100, offset=0):
    return calendar_events(c, w, semester_id, limit, offset, "exam")


def lecturer_check_in(c, w, class_session_id):
    return one(
        c,
        """INSERT INTO uslp.teaching_log(class_session_id,lecturer_id)
    SELECT s.class_session_id,l.lecturer_id FROM uslp.class_sessions s JOIN uslp.teaching_assignments t USING(offering_id)
    JOIN uslp.lecturers l USING(lecturer_id) WHERE s.class_session_id=:i AND l.user_id=:u AND l.is_active
    AND NOT s.cancelled AND now()>=s.starts_at AND now()<s.ends_at RETURNING *""",
        i=positive(class_session_id),
        u=w.user_id,
    )


def lecturer_check_out(c, w, class_session_id, explanation=None):
    return one(
        c,
        """UPDATE uslp.teaching_log t SET departed_at=clock_timestamp(),explanation=:e FROM uslp.lecturers l
    WHERE l.lecturer_id=t.lecturer_id AND l.user_id=:u AND l.is_active AND t.class_session_id=:i AND departed_at IS NULL RETURNING t.*""",
        e=None if explanation is None else label(explanation, 500),
        i=positive(class_session_id),
        u=w.user_id,
    )


def teaching_history(c, w, limit=100, offset=0):
    return {
        "items": rows(
            c,
            """SELECT s.class_session_id,s.offering_id,s.starts_at,s.ends_at,l.staff_number,t.arrived_at,t.departed_at,t.explanation
    FROM uslp.class_sessions s JOIN uslp.teaching_assignments a USING(offering_id) JOIN uslp.lecturers l USING(lecturer_id)
    LEFT JOIN uslp.teaching_log t USING(class_session_id,lecturer_id) WHERE NOT s.cancelled AND (:manage OR l.user_id=:uid)
    ORDER BY s.starts_at DESC,s.class_session_id,l.lecturer_id LIMIT :limit OFFSET :offset""",
            **scope(w),
            **page(offset, limit),
        )
    }


def submission_report(c, w, assignment_id):
    return one(
        c,
        """SELECT r.id,count(e.enrollment_id) eligible,count(sub.id) submitted,
    count(e.enrollment_id)-count(sub.id) outstanding,count(sub.feedback) reviewed
    FROM uslp.teaching_resources r JOIN uslp.course_offerings o USING(offering_id)
    LEFT JOIN uslp.enrollments e ON e.offering_id=o.offering_id AND e.status='enrolled'
    LEFT JOIN uslp.student_submissions sub ON sub.enrollment_id=e.enrollment_id AND sub.resource_id=r.id
    WHERE r.kind='assignment' AND r.id=:i AND """
        + MANAGE
        + " GROUP BY r.id",
        i=positive(assignment_id),
        **scope(w),
    )


def academic_progress(c, w):
    return {
        "items": rows(
            c,
            """SELECT o.semester_id,k.course_code,k.credits,e.status,e.lessons_completed,
    count(g.grade_id) published_marks,round(avg(g.mark_percent),2) mean_published_percent
    FROM uslp.enrollments e JOIN uslp.course_offerings o USING(offering_id) JOIN uslp.courses k USING(course_id)
    LEFT JOIN uslp.grades g ON g.enrollment_id=e.enrollment_id AND g.published AND EXISTS(
    SELECT 1 FROM uslp.assessments a WHERE a.assessment_id=g.assessment_id AND a.published)
    WHERE e.student_id=:s GROUP BY e.enrollment_id,o.semester_id,k.course_code,k.credits ORDER BY o.semester_id,k.course_code""",
            s=student(c, w),
        )
    }


def admin_summary(c, w):
    return one(
        c,
        """SELECT (SELECT count(*) FROM uslp_portal.students WHERE status='active') active_students,
    (SELECT count(*) FROM uslp.lecturers WHERE is_active) active_lecturers,
    (SELECT count(*) FROM uslp.courses WHERE is_active) active_courses,
    (SELECT count(*) FROM uslp.enrollments WHERE status='enrolled') active_enrollments,
    (SELECT count(*) FROM uslp.registration_requests WHERE state='pending') pending_requests""",
    )


def admin_health(c, w):
    return one(
        c,
        "SELECT current_setting('server_version') postgres_version,pg_database_size(current_database()) database_bytes,now() server_time,(SELECT count(*) FROM uslp.reminder_jobs WHERE sent_at IS NULL AND cancelled_at IS NULL AND failure IS NULL AND due_at<=now()) due_jobs",
    )


def notification_summary(c, w):
    return one(
        c,
        "SELECT count(*) total,count(*) FILTER(WHERE r.read_at IS NULL) unread FROM uslp.notifications n LEFT JOIN uslp.notification_reads r USING(notification_id) WHERE n.recipient_user_id=:u",
        u=w.user_id,
    )


def schedule_announcement(c, w, offering_id, title, message, due_at):
    return one(
        c,
        """INSERT INTO uslp.reminder_jobs(offering_id,author_id,title,message,due_at)
    SELECT o.offering_id,:uid,:t,:m,:d FROM uslp.course_offerings o WHERE o.offering_id=:o AND """
        + MANAGE
        + " RETURNING id,due_at",
        **scope(w),
        o=positive(offering_id),
        t=label(title, 80),
        m=label(message, 500),
        d=stamp(due_at),
    )


def deliver_due(c):
    from .portal_data import Access
    import os

    hours = os.getenv("USLP_DEADLINE_HOURS", "")
    if hours.isdigit() and 0 < int(hours) <= 720:
        c.execute(
            text("""WITH sent AS (INSERT INTO uslp.deadline_deliveries
        SELECT r.id,a.user_id,r.due_at FROM uslp.teaching_resources r JOIN uslp.enrollments e USING(offering_id)
        JOIN uslp.student_accounts a USING(student_id) JOIN uslp.users u USING(user_id)
        WHERE r.kind='assignment' AND r.published AND NOT r.closed AND NOT r.archived AND u.is_active AND e.status='enrolled'
        AND r.due_at>now() AND r.due_at<=now()+make_interval(hours=>:h)
        AND NOT EXISTS(SELECT 1 FROM uslp.student_submissions s WHERE s.enrollment_id=e.enrollment_id AND s.resource_id=r.id)
        ON CONFLICT DO NOTHING RETURNING *)
        INSERT INTO uslp.notifications(recipient_user_id,title,message)
        SELECT sent.recipient,'Assignment deadline',r.title||' · '||sent.due_at::text FROM sent JOIN uslp.teaching_resources r ON r.id=sent.resource_id"""),
            dict(h=int(hours)),
        )

    for job in rows(
        c,
        "SELECT * FROM uslp.reminder_jobs WHERE sent_at IS NULL AND cancelled_at IS NULL AND failure IS NULL AND due_at<=now() ORDER BY due_at LIMIT 50 FOR UPDATE SKIP LOCKED",
    ):
        try:
            w = Access.load(c, job["author_id"])
        except PortalError:
            c.execute(text("UPDATE uslp.reminder_jobs SET failure='Author unavailable',revision=revision+1 WHERE id=:id"),job)
            continue
        if not c.scalar(
            text(
                "SELECT EXISTS(SELECT 1 FROM uslp.course_offerings o WHERE o.offering_id=:o AND "
                + MANAGE
                + ")"
            ),
            dict(o=job["offering_id"], **scope(w)),
        ):
            c.execute(text("UPDATE uslp.reminder_jobs SET failure='Author no longer assigned',revision=revision+1 WHERE id=:id"),job)
            continue
        team26.deliver(c,job)


OPERATIONS = {
    f.__name__: f
    for f in (
        registration_options,
        request_registration,
        my_registrations,
        cancel_registration,
        registration_queue,
        decide_registration,
        set_registration_window,
        save_calendar_event,
        schedule_exam,
        publish_calendar_event,
        cancel_calendar_event,
        calendar_events,
        list_exams,
        lecturer_check_in,
        lecturer_check_out,
        teaching_history,
        submission_report,
        academic_progress,
        admin_summary,
        admin_health,
        notification_summary,
        schedule_announcement,
    )
}
WRITES = {
    "request_registration",
    "cancel_registration",
    "decide_registration",
    "set_registration_window",
    "save_calendar_event",
    "schedule_exam",
    "publish_calendar_event",
    "cancel_calendar_event",
    "lecturer_check_in",
    "lecturer_check_out",
    "schedule_announcement",
}


def configure_assignment(c, w, assignment_id, version, allow_resubmit, allow_late, closed):
    if any(type(x) is not bool for x in [allow_resubmit, allow_late, closed]):
        raise PortalError("Choose true or false.")
    return one(
        c,
        """UPDATE uslp.teaching_resources r SET version=version+1,allow_resubmit=:retry,allow_late=:late,closed=:closed
    FROM uslp.course_offerings o WHERE o.offering_id=r.offering_id AND r.kind='assignment' AND r.id=:i AND NOT r.archived AND r.version=:v AND """
        + MANAGE
        + " RETURNING r.id,r.version",
        **scope(w),
        i=positive(assignment_id),
        v=positive(version),
        retry=allow_resubmit,
        late=allow_late,
        closed=closed,
    )


def resubmit_work(c, w, id, version, answer, file=None):
    from .live_modules import attachment
    from .dashboard_events import notify

    args = dict(i=positive(id), v=positive(version), u=w.user_id)
    one(
        c,
        """SELECT sub.id FROM uslp.student_submissions sub JOIN uslp.teaching_resources r ON r.id=sub.resource_id
    JOIN uslp.enrollments e ON e.enrollment_id=sub.enrollment_id AND e.offering_id=r.offering_id
    JOIN uslp.student_accounts a USING(student_id) WHERE a.user_id=:u AND sub.id=:i AND sub.version=:v
    AND sub.feedback IS NULL AND r.published AND r.allow_resubmit AND NOT r.closed AND e.status='enrolled'
    AND (r.allow_late OR clock_timestamp()<=r.due_at)
    AND NOT EXISTS(SELECT 1 FROM uslp.grades g WHERE g.enrollment_id=e.enrollment_id AND g.assessment_id=r.assessment_id)
    FOR UPDATE OF sub FOR SHARE OF r,e""",
        **args,
    )
    c.execute(
        text("""INSERT INTO uslp.previous_attempts SELECT s.id,s.version,s.answer,s.submitted_at,f.filename,f.contents
    FROM uslp.student_submissions s LEFT JOIN uslp.coursework_files f ON f.submission_id=s.id WHERE s.id=:i"""),
        args,
    )
    c.execute(text("DELETE FROM uslp.coursework_files WHERE submission_id=:i"), args)
    result = one(
        c,
        "UPDATE uslp.student_submissions SET answer=:a,submitted_at=clock_timestamp(),version=version+1 WHERE id=:i RETURNING id,version",
        a=label(answer, 8000),
        **args,
    )
    attachment(c, "submission_id", id, file)
    return notify(c, "submit_work", result)


def submission_history(c, w, id):
    from .live_modules import SUB_FROM, SUB_VISIBLE

    one(
        c,
        "SELECT sub.id " + SUB_FROM + " WHERE sub.id=:i AND " + SUB_VISIBLE,
        **scope(w),
        i=positive(id),
    )
    return {
        "previous": rows(
            c,
            "SELECT version,submitted_at,answer,filename FROM uslp.previous_attempts WHERE submission_id=:i ORDER BY version DESC",
            i=id,
        )
    }


def link_assignment(c, w, assignment_id, version, max_marks, assessment_id=None):
    from .gradebook import create_assessment, sheet

    r = one(
        c,
        """SELECT r.* FROM uslp.teaching_resources r JOIN uslp.course_offerings o USING(offering_id)
    WHERE r.id=:i AND r.kind='assignment' AND NOT r.archived AND r.version=:v AND r.assessment_id IS NULL AND """
        + MANAGE
        + " FOR UPDATE OF r",
        i=positive(assignment_id),
        v=positive(version),
        **scope(w),
    )
    if assessment_id is None:
        assessment_id = create_assessment(
            c, w, r["offering_id"], r["title"], r["due_at"].date().isoformat()
        )["id"]
    a = sheet(c, w, positive(assessment_id), True)
    if a["published"] or a["offering_id"] != r["offering_id"]:
        raise PortalError("Choose a draft in this offering.", 409)
    return one(
        c,
        "UPDATE uslp.teaching_resources SET assessment_id=:a,max_marks=:m,version=version+1 WHERE id=:i RETURNING id,version,assessment_id",
        a=assessment_id,
        m=positive(max_marks, 1000000),
        i=assignment_id,
    )


def save_submission_grade(c, w, id, version, points, assessment_version):
    from .gradebook import save_marks
    from decimal import Decimal, InvalidOperation

    r = one(
        c,
        """SELECT sub.enrollment_id,r.assessment_id,r.max_marks FROM uslp.student_submissions sub
    JOIN uslp.teaching_resources r ON sub.resource_id=r.id JOIN uslp.course_offerings o USING(offering_id)
    WHERE sub.id=:i AND sub.version=:v AND r.assessment_id IS NOT NULL AND """
        + MANAGE
        + " FOR UPDATE OF sub",
        **scope(w),
        i=positive(id),
        v=positive(version),
    )
    try:
        p = Decimal(str(points))
        if not p.is_finite() or not 0 <= p <= r["max_marks"] or p.quantize(Decimal(".01")) != p:
            raise ValueError
        mark = (p * 100 / r["max_marks"]).quantize(Decimal(".01"))
    except (InvalidOperation, ValueError):
        raise PortalError("Invalid points for this assignment.")
    return save_marks(
        c,
        w,
        r["assessment_id"],
        assessment_version,
        [dict(enrollment_id=r["enrollment_id"], mark_percent=mark)],
    )


def finance_report(c, w, semester_id):
    return {
        "items": rows(
            c,
            """SELECT currency,coalesce(sum(amount) FILTER(WHERE kind='charge'),0) charges,
    coalesce(sum(amount) FILTER(WHERE kind='payment'),0) payments,
    coalesce(sum(CASE WHEN kind='charge' THEN amount ELSE -amount END),0) balance
    FROM uslp.fee_entries f WHERE semester_id=:i AND kind<>'reversal'
    AND NOT EXISTS(SELECT 1 FROM uslp.fee_entries r WHERE r.reverses_id=f.id) GROUP BY currency ORDER BY currency""",
            i=positive(semester_id),
        )
    }


OPERATIONS.update(
    {
        f.__name__: f
        for f in (
            configure_assignment,
            resubmit_work,
            submission_history,
            link_assignment,
            save_submission_grade,
            finance_report,
        )
    }
)
WRITES.update(["configure_assignment", "resubmit_work", "link_assignment", "save_submission_grade"])
from . import student_support

OPERATIONS.update(student_support.OPERATIONS)
WRITES.update(["add_recommendation", "create_survey"])
from . import transfers

OPERATIONS.update(
    {f.__name__: f for f in (transfers.preview_import, transfers.confirm_import, transfers.export_csv)}
)
WRITES.update(["confirm_import", "export_csv"])

from . import records24
OPERATIONS.update({f.__name__:f for f in records24.READS+records24.WRITES})
WRITES.update(f.__name__ for f in records24.WRITES)


# USLP26 integration
from . import team26
OPERATIONS.update({f.__name__: f for f in team26.READS + team26.WRITES})
WRITES.update(f.__name__ for f in team26.WRITES)
