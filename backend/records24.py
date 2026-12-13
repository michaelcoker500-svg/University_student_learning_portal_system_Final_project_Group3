"""Reviewed results and registration, shared by the existing action dispatcher."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from datetime import date
from sqlalchemy import text
from .portal_data import rows, one, label, positive, PortalError, withdraw_enrollment
from .live_modules import scope, MANAGE, page, money
from .gradebook import TEACHER_SCOPE, scope as grade_scope

BANDS = (
    (80, "A", "Distinction"),
    (75, "A-", "Distinction"),
    (70, "B+", "Merit"),
    (65, "B", "Merit"),
    (60, "B-", "Merit"),
    (55, "C+", "Pass"),
    (50, "C", "Pass"),
    (45, "C-", "Pass"),
    (40, "D", "Pass"),
    (0, "F", "Fail"),
)


def decimal_value(v, maximum, precision=2):
    try:
        n = Decimal(str(v))
        if n.is_finite() and 0 <= n <= maximum and n == n.quantize(Decimal(1).scaleb(-precision)):
            return n
    except (ValueError, InvalidOperation):
        pass
    raise PortalError(f"Enter a value from 0 to {maximum} with at most {precision} decimal places.")


def classify(p):
    p = decimal_value(p, 100)
    return next((g, d) for floor, g, d in BANDS if p >= floor)


def actions(w):
    a = {"list_prerequisites"}
    if w.read_scope("courses")["student"]:
        a.update(["request_drop", "my_drops", "my_clearances"])
    if w.read_scope("enrollments")["staff"] and "enrollments.update" in w.permissions:
        a.update(["drop_queue", "decide_drop"])
    if grade_scope(w)["own"] or grade_scope(w)["institution"]:
        a.update(["transcript", "credit_summary"])
    if grade_scope(w)["institution"] or grade_scope(w)["assigned"]:
        a.update(["weight_sheet", "set_weight", "result_candidates", "propose_result"])
    if grade_scope(w)["institution"]:
        a.update(["propose_pass", "result_queue", "decide_result", "performance_report"])
    if w.staff and "academics.manage" in w.permissions:
        a.update(
            [
                "add_prerequisite",
                "remove_prerequisite",
                "edit_calendar_draft",
                "exam_roster",
                "set_clearance",
                "survey_directory",
                "teaching_report",
                "review_teaching",
            ]
        )
    if "Lecturer" in w.roles and "attendance.record" in w.permissions:
        a.add("explain_teaching")
    if w.staff and "notifications.send" in w.permissions:
        a.add("send_notification")
    if "finance.manage" in w.permissions:
        a.update(["allocate_payment", "add_installment"])
    if "finance.manage" in w.permissions or "Student" in w.roles:
        a.update(["payment_receipt", "payment_schedule"])
    if (w.staff and "academics.manage" in w.permissions) or (
        "Lecturer" in w.roles and "grades.assigned" in w.permissions
    ):
        a.update(["archive_resource", "archived_resources", "restore_resource"])
    return a


def listing(c, query, limit, offset, **kw):
    return {"items": rows(c, query + " LIMIT :limit OFFSET :offset", **kw, **page(offset, limit))}


def inform(c, eid, title, message):
    c.execute(
        text("""INSERT INTO uslp.notifications(recipient_user_id,title,message)
    SELECT a.user_id,:t,:m FROM uslp.student_accounts a JOIN uslp.enrollments e USING(student_id)
    WHERE e.enrollment_id=:e"""),
        dict(e=eid, t=title, m=message),
    )


def locked(c):
    c.execute(text("SELECT pg_advisory_xact_lock(hashtext('uslp.records24'))"))


def list_prerequisites(c, w, limit=100, offset=0):
    return listing(
        c,
        """SELECT p.id,k.course_code,r.course_code required_course,p.reference FROM uslp.prerequisites p
    JOIN uslp.courses k ON k.course_id=p.course_id JOIN uslp.courses r ON r.course_id=p.required_course ORDER BY k.course_code,p.id""",
        limit,
        offset,
    )


def add_prerequisite(c, w, course_id, required_course, reference):
    locked(c)
    return one(
        c,
        """WITH RECURSIVE deps(i) AS (SELECT CAST(:r AS bigint) UNION SELECT p.required_course FROM uslp.prerequisites p JOIN deps ON deps.i=p.course_id)
    INSERT INTO uslp.prerequisites(course_id,required_course,reference) SELECT :k,:r,:ref WHERE NOT EXISTS(SELECT 1 FROM deps WHERE i=:k) RETURNING id""",
        k=positive(course_id),
        r=positive(required_course),
        ref=label(reference, 200),
    )


def remove_prerequisite(c, w, id):
    locked(c)
    return one(c, "DELETE FROM uslp.prerequisites WHERE id=:i RETURNING id", i=positive(id))


def request_drop(c, w, enrollment_id, reason):
    locked(c)
    return one(
        c,
        """INSERT INTO uslp.drop_requests(enrollment_id,requester,reason)
    SELECT e.enrollment_id,:uid,:reason FROM uslp.enrollments e JOIN uslp.student_accounts a USING(student_id)
    WHERE e.enrollment_id=:i AND a.user_id=:uid AND e.status='enrolled' AND NOT EXISTS
    (SELECT 1 FROM uslp.final_results f WHERE f.enrollment_id=e.enrollment_id AND f.state<>'rejected')
    FOR SHARE OF e RETURNING id,state""",
        i=positive(enrollment_id),
        uid=w.user_id,
        reason=label(reason, 500),
    )


DROP = """SELECT q.id,d.student_number,k.course_code,q.state,q.reason,q.decision_note,q.created_at
 FROM uslp.drop_requests q JOIN uslp.enrollments e USING(enrollment_id) JOIN uslp.v_student_directory d USING(student_id)
 JOIN uslp.course_offerings o USING(offering_id) JOIN uslp.courses k USING(course_id) """


def my_drops(c, w, limit=100, offset=0):
    return listing(c, DROP + "WHERE q.requester=:u ORDER BY q.id DESC", limit, offset, u=w.user_id)


def drop_queue(c, w, limit=100, offset=0):
    return listing(c, DROP + "WHERE q.state='pending' ORDER BY q.id", limit, offset)


def review(c, w, table, id, decision, reason):
    if decision not in ("approve", "reject"):
        raise PortalError("Choose approve or reject.")
    locked(c)
    condition = {
        "final_results": "author<>:u",
        "drop_requests": "requester<>:u",
        "teaching_reviews": "NOT EXISTS(SELECT 1 FROM uslp.lecturers l WHERE l.lecturer_id=q.lecturer_id AND l.user_id=:u)",
    }[table]
    return one(
        c,
        f"""UPDATE uslp.{table} q SET state=:s,reviewer=:u,decision_note=:note,decided_at=now()
    WHERE id=:i AND state='pending' AND {condition} RETURNING *""",
        s="approved" if decision == "approve" else "rejected",
        u=w.user_id,
        note=label(reason, 500),
        i=positive(id),
    )


def decide_drop(c, w, id, decision, reason):
    r = review(c, w, "drop_requests", id, decision, reason)
    if decision == "approve":
        withdraw_enrollment(c, w, r["enrollment_id"])
    inform(c, r["enrollment_id"], "Drop request " + r["state"], reason)
    return dict(id=id, state=r["state"])


def weight_sheet(c, w, limit=100, offset=0):
    return listing(
        c,
        """SELECT a.assessment_id,o.offering_id,k.course_code,t.semester_name,a.title,a.published,b.weight
      FROM uslp.assessments a LEFT JOIN uslp.assessment_weights b USING(assessment_id)
      JOIN uslp.course_offerings o USING(offering_id) JOIN uslp.semesters t USING(semester_id)
      JOIN uslp.courses k USING(course_id) WHERE """
        + TEACHER_SCOPE
        + " ORDER BY o.offering_id,a.assessment_id",
        limit,
        offset,
        **grade_scope(w),
    )


def set_weight(c, w, assessment_id, weight):
    locked(c)
    a = one(
        c,
        "SELECT a.offering_id FROM uslp.assessments a JOIN uslp.course_offerings o USING(offering_id) WHERE assessment_id=:i AND "
        + TEACHER_SCOPE,
        i=positive(assessment_id),
        **grade_scope(w),
    )
    if c.scalar(
        text("""SELECT EXISTS(SELECT 1 FROM uslp.final_results f JOIN uslp.enrollments USING(enrollment_id)
    WHERE offering_id=:offering_id AND state<>'rejected')"""),
        a,
    ):
        raise PortalError("Weights locked after results are proposed.", 409)
    n = decimal_value(weight, 100)
    if n == 0:
        c.execute(
            text("DELETE FROM uslp.assessment_weights WHERE assessment_id=:i"), dict(i=assessment_id)
        )
    else:
        c.execute(
            text("""INSERT INTO uslp.assessment_weights VALUES(:i,:n,:u) ON CONFLICT(assessment_id)
        DO UPDATE SET weight=:n,changed_by=:u"""),
            dict(i=assessment_id, n=n, u=w.user_id),
        )
    return dict(id=assessment_id, weight=n)


def result_candidates(c, w, limit=100, offset=0):
    return listing(
        c,
        """SELECT e.enrollment_id,d.student_number,k.course_code,o.offering_id,t.semester_name,
    count(a.assessment_id) assessments,count(g.grade_id) published_marks,sum(b.weight) total_weight,
    CASE WHEN count(a.assessment_id)=count(g.grade_id) AND count(g.grade_id)=count(b.weight) AND sum(b.weight)=100
    THEN round(sum(g.mark_percent*b.weight)/100,2) END weighted_percent
    FROM uslp.enrollments e JOIN uslp.v_student_directory d USING(student_id) JOIN uslp.course_offerings o USING(offering_id)
    JOIN uslp.courses k USING(course_id) JOIN uslp.semesters t USING(semester_id) LEFT JOIN uslp.assessments a USING(offering_id)
    LEFT JOIN uslp.assessment_weights b USING(assessment_id) LEFT JOIN uslp.grades g ON g.assessment_id=a.assessment_id
    AND g.enrollment_id=e.enrollment_id AND a.published AND g.published
    WHERE e.status IN ('enrolled','completed') AND NOT EXISTS(SELECT 1 FROM uslp.final_results f WHERE f.enrollment_id=e.enrollment_id AND state<>'rejected')
    AND NOT EXISTS(SELECT 1 FROM uslp.drop_requests q WHERE q.enrollment_id=e.enrollment_id AND q.state='pending')
    AND """
        + TEACHER_SCOPE
        + " GROUP BY e.enrollment_id,d.student_number,k.course_code,o.offering_id,t.semester_name ORDER BY e.enrollment_id",
        limit,
        offset,
        **grade_scope(w),
    )


def check_proposal(c, enrollment_id):
    locked(c)
    if c.scalar(
        text(
            "SELECT EXISTS(SELECT 1 FROM uslp.drop_requests WHERE enrollment_id=:i AND state='pending')"
        ),
        dict(i=positive(enrollment_id)),
    ):
        raise PortalError("Review the drop request before proposing a result.", 409)


def propose_result(
    c, w, enrollment_id, percentage, rule_reference, grade_points=None, include_in_gpa=False
):
    import json

    check_proposal(c, enrollment_id)
    r = one(
        c,
        """SELECT o.offering_id,k.credits FROM uslp.enrollments e JOIN uslp.course_offerings o USING(offering_id)
    JOIN uslp.courses k USING(course_id) WHERE e.enrollment_id=:i AND e.status IN ('enrolled','completed') AND """
        + TEACHER_SCOPE
        + " FOR UPDATE OF e",
        i=positive(enrollment_id),
        **grade_scope(w),
    )
    marks = rows(
        c,
        """SELECT a.assessment_id,b.weight,g.mark_percent FROM uslp.assessments a LEFT JOIN uslp.assessment_weights b USING(assessment_id)
    LEFT JOIN uslp.grades g ON g.assessment_id=a.assessment_id AND g.enrollment_id=:e AND g.published AND a.published
    WHERE a.offering_id=:o ORDER BY a.assessment_id""",
        o=r["offering_id"],
        e=enrollment_id,
    )
    if (
        not marks
        or any(m["weight"] is None or m["mark_percent"] is None for m in marks)
        or sum(m["weight"] for m in marks) != 100
    ):
        raise PortalError("Publish every mark and set weights totalling 100% first.", 409)
    pct = (sum(m["weight"] * m["mark_percent"] for m in marks) / 100).quantize(
        Decimal(".01"), rounding=ROUND_HALF_UP
    )
    if pct != decimal_value(percentage, 100):
        raise PortalError("Weighted percentage changed. Refresh first.", 409)
    grade, division = classify(pct)
    if type(include_in_gpa) != bool or (include_in_gpa and grade_points is None):
        raise PortalError("Enter the approved grade points before including this result in GPA.")
    return one(
        c,
        """INSERT INTO uslp.final_results(enrollment_id,grade,grade_points,credits,passed,include_in_gpa,rule_reference,author,percentage,division,calculation)
     VALUES(:e,:g,:points,:credits,:passed,:use,:ref,:uid,:p,:division,CAST(:calc AS jsonb)) RETURNING id,grade,percentage,division,state""",
        e=enrollment_id,
        g=grade,
        points=None if grade_points is None else decimal_value(grade_points, 999999, 4),
        credits=r["credits"],
        passed=pct >= 40,
        use=include_in_gpa,
        ref=label(rule_reference, 200),
        uid=w.user_id,
        p=pct,
        division=division,
        calc=json.dumps(marks, default=str),
    )


FINAL = """ FROM uslp.final_results f JOIN uslp.enrollments e USING(enrollment_id) JOIN uslp.v_student_directory d USING(student_id)
 JOIN uslp.course_offerings o USING(offering_id) JOIN uslp.courses k USING(course_id)
 JOIN uslp.semesters t USING(semester_id) JOIN uslp.academic_sessions y USING(academic_session_id) """


def result_queue(c, w, limit=100, offset=0):
    return listing(
        c,
        "SELECT f.id,d.student_number,k.course_code,y.session_name,t.semester_name,f.percentage,f.grade,f.division,f.grade_points,f.credits,f.include_in_gpa,f.rule_reference,f.calculation,f.author"
        + FINAL
        + " WHERE f.state='pending' ORDER BY f.id",
        limit,
        offset,
    )


def propose_pass(c, w, enrollment_id, rule_reference, reason):
    """Pass-only awards require an explicit registry decision, never a guessed threshold."""
    check_proposal(c, enrollment_id)
    return one(
        c,
        """INSERT INTO uslp.final_results(enrollment_id,grade,credits,passed,include_in_gpa,
      rule_reference,author,division,calculation)
      SELECT e.enrollment_id,'S',k.credits,true,false,:ref,:u,'Pass',jsonb_build_object('basis',CAST(:reason AS text))
      FROM uslp.enrollments e JOIN uslp.course_offerings o USING(offering_id) JOIN uslp.courses k USING(course_id)
      WHERE e.enrollment_id=:e AND e.status IN ('enrolled','completed') FOR UPDATE OF e
      RETURNING id,grade,division,state""",
        ref=label(rule_reference, 200),
        reason=label(reason, 500),
        u=w.user_id,
        e=positive(enrollment_id),
    )


def decide_result(c, w, id, decision, reason):
    r = review(c, w, "final_results", id, decision, reason)
    if decision == "approve":
        one(
            c,
            "UPDATE uslp.enrollments SET status='completed' WHERE enrollment_id=:i AND status IN ('enrolled','completed') RETURNING enrollment_id",
            i=r["enrollment_id"],
        )
        inform(
            c,
            r["enrollment_id"],
            "Course result released",
            "Open your transcript to view the approved result.",
        )
    return dict(id=id, state=r["state"])


OWN = """ WHERE f.state='approved' AND (:institution OR EXISTS(SELECT 1 FROM uslp.student_accounts sa WHERE sa.student_id=e.student_id AND sa.user_id=:uid)) """


TRANSCRIPT = (
    """SELECT e.enrollment_id,d.student_number,d.full_name,y.session_name,t.semester_name,
    k.course_code,k.course_title,f.percentage,f.grade,f.division,f.credits,
    CASE WHEN f.passed AND row_number() OVER(PARTITION BY e.student_id,k.course_id
        ORDER BY f.passed DESC,t.starts_on,f.id)=1 THEN f.credits ELSE 0 END earned,
    f.grade_points,f.include_in_gpa,f.decided_at"""
    + FINAL
    + OWN
)


def transcript(c, w, limit=100, offset=0):
    return listing(
        c,
        TRANSCRIPT + " ORDER BY d.student_number,t.starts_on,k.course_code,f.id",
        limit,
        offset,
        **grade_scope(w),
    )


def credit_summary(c, w, limit=100, offset=0):
    return listing(
        c,
        """WITH data AS (SELECT d.student_number,t.semester_id,t.starts_on,y.session_name,t.semester_name,f.credits,f.grade_points,f.include_in_gpa,f.passed,k.course_id,
    row_number() OVER(PARTITION BY e.student_id,k.course_id ORDER BY f.passed DESC,t.starts_on,f.id) seq"""
        + FINAL
        + OWN
        + """), totals AS (
    SELECT student_number,semester_id,starts_on,session_name,semester_name,sum(credits) attempted,
    coalesce(sum(credits) FILTER(WHERE passed AND seq=1),0) earned,
    sum(grade_points*credits) FILTER(WHERE include_in_gpa) quality,sum(credits) FILTER(WHERE include_in_gpa) weighted
    FROM data GROUP BY student_number,semester_id,starts_on,session_name,semester_name)
    SELECT student_number,session_name,semester_name,attempted,earned,weighted AS gpa_credits,
    round(quality/nullif(weighted,0),4) gpa,round(sum(quality) OVER run/nullif(sum(weighted) OVER run,0),4) cgpa
    FROM totals WINDOW run AS (PARTITION BY student_number ORDER BY starts_on,semester_id ROWS UNBOUNDED PRECEDING)
    ORDER BY student_number,starts_on,semester_id""",
        limit,
        offset,
        **grade_scope(w),
    )


def performance_report(c, w, limit=100, offset=0):
    return listing(
        c,
        """SELECT y.session_name,t.semester_name,k.course_code,count(*) results,
    round(avg(f.percentage),2) mean_percent,count(*) FILTER(WHERE f.passed) passes,count(*) FILTER(WHERE NOT f.passed) failures"""
        + FINAL
        + " WHERE f.state='approved' GROUP BY y.session_name,t.semester_name,k.course_code ORDER BY 1,2,3",
        limit,
        offset,
    )


def edit_calendar_draft(c, w, id, version, title, starts_at, ends_at, venue):
    from .academic_ops import interval

    start, end = interval(starts_at, ends_at)
    return one(
        c,
        """UPDATE uslp.calendar_entries SET title=:title,starts_at=:start,ends_at=:end,venue=:venue,version=version+1
     WHERE id=:i AND version=:v AND NOT cancelled AND NOT published AND (kind<>'exam' OR :venue<>'')
     RETURNING id,version""",
        title=label(title, 150),
        start=start,
        end=end,
        venue=label(venue, 100) if venue != "" else "",
        i=positive(id),
        v=positive(version),
    )


def exam_roster(c, w, limit=100, offset=0):
    return listing(
        c,
        """SELECT x.id exam_id,x.title,k.course_code,d.student_number,e.enrollment_id,b.eligible,b.reason
    FROM uslp.calendar_entries x JOIN uslp.course_offerings o USING(offering_id) JOIN uslp.courses k USING(course_id)
    JOIN uslp.enrollments e USING(offering_id) JOIN uslp.v_student_directory d USING(student_id)
    LEFT JOIN uslp.exam_clearance b ON b.exam_id=x.id AND b.enrollment_id=e.enrollment_id
    WHERE x.kind='exam' AND NOT x.cancelled AND e.status='enrolled' ORDER BY x.id,e.enrollment_id""",
        limit,
        offset,
    )


def set_clearance(c, w, exam_id, enrollment_id, eligible, reason):
    if type(eligible) != bool:
        raise PortalError("Choose an eligibility decision.")
    r = one(
        c,
        """INSERT INTO uslp.exam_clearance(exam_id,enrollment_id,eligible,reason,reviewer)
    SELECT x.id,e.enrollment_id,:ok,:msg,:u FROM uslp.calendar_entries x JOIN uslp.enrollments e USING(offering_id)
    WHERE x.id=:x AND x.kind='exam' AND NOT x.cancelled AND e.enrollment_id=:e AND e.status='enrolled'
    ON CONFLICT(exam_id,enrollment_id) DO UPDATE SET eligible=:ok,reason=:msg,reviewer=:u,decided_at=now()
    RETURNING id""",
        x=positive(exam_id),
        e=positive(enrollment_id),
        ok=eligible,
        msg=label(reason, 500),
        u=w.user_id,
    )
    return r


def my_clearances(c, w, limit=100, offset=0):
    return listing(
        c,
        """SELECT x.title,k.course_code,x.starts_at,x.venue,b.eligible,b.reason FROM uslp.calendar_entries x
    JOIN uslp.course_offerings o USING(offering_id) JOIN uslp.courses k USING(course_id)
    JOIN uslp.enrollments e USING(offering_id) JOIN uslp.student_accounts a USING(student_id)
    LEFT JOIN uslp.exam_clearance b ON b.exam_id=x.id AND b.enrollment_id=e.enrollment_id
    WHERE x.kind='exam' AND x.published AND NOT x.cancelled AND e.status='enrolled' AND a.user_id=:u ORDER BY x.starts_at,x.id""",
        limit,
        offset,
        u=w.user_id,
    )


def survey_directory(c, w, limit=100, offset=0):
    return listing(
        c,
        "SELECT id,title,offering_id,opens_at,closes_at,minimum_responses FROM uslp.surveys ORDER BY id DESC",
        limit,
        offset,
    )


def active_entry(c, i, kind):
    return one(
        c,
        """SELECT * FROM uslp.fee_entries f WHERE f.id=:i AND f.kind=:k
        AND NOT EXISTS(SELECT 1 FROM uslp.fee_entries WHERE reverses_id=f.id)""",
        i=positive(i),
        k=kind,
    )


def allocate_payment(c, w, payment_id, charge_id, amount):
    locked(c)
    p = active_entry(c, payment_id, "payment")
    b = active_entry(c, charge_id, "charge")
    if any(p[k] != b[k] for k in ("student_id", "currency", "semester_id")):
        raise PortalError("Choose the same student, term and currency.")
    n = money(amount, p["currency"])["amount"]
    for column, r in [("payment_id", p), ("charge_id", b)]:
        used = c.scalar(
            text(f"""SELECT coalesce(sum(a.amount),0) FROM uslp.payment_allocations a WHERE a.{column}=:i
         AND NOT EXISTS(SELECT 1 FROM uslp.fee_entries WHERE reverses_id IN (a.payment_id,a.charge_id))"""),
            dict(i=r["id"]),
        )
        if used + n > r["amount"]:
            raise PortalError("Amount exceeds the unallocated balance.", 409)
    return one(
        c,
        "INSERT INTO uslp.payment_allocations(payment_id,charge_id,amount,recorded_by) VALUES(:p,:b,:a,:u) RETURNING id,amount",
        p=payment_id,
        b=charge_id,
        a=n,
        u=w.user_id,
    )


def add_installment(c, w, charge_id, due_on, amount, reference):
    locked(c)
    b = active_entry(c, charge_id, "charge")
    n = money(amount, b["currency"])["amount"]
    try:
        due = date.fromisoformat(due_on)
    except (ValueError, TypeError):
        raise PortalError("Enter a date as YYYY-MM-DD.") from None
    used = c.scalar(
        text("SELECT coalesce(sum(amount),0) FROM uslp.installments WHERE charge_id=:i"),
        dict(i=charge_id),
    )
    if used + n > b["amount"]:
        raise PortalError("Instalments exceed the original charge.", 409)
    return one(
        c,
        "INSERT INTO uslp.installments(charge_id,due_on,amount,reference,recorded_by) VALUES(:i,:d,:a,:r,:u) RETURNING id,due_on,amount",
        i=charge_id,
        d=due,
        a=n,
        r=label(reference, 140),
        u=w.user_id,
    )


FEE_SCOPE = "(:manage OR EXISTS(SELECT 1 FROM uslp.student_accounts a WHERE a.user_id=:u AND a.student_id=f.student_id))"


def payment_receipt(c, w, payment_id):
    return one(
        c,
        """SELECT f.id receipt_id,f.reference,d.student_number,d.full_name,f.amount,f.currency,t.semester_name,
    f.recorded_at,f.description,CASE WHEN EXISTS(SELECT 1 FROM uslp.fee_entries WHERE reverses_id=f.id) THEN 'Reversed' ELSE 'Recorded' END status,
    coalesce((SELECT sum(a.amount) FROM uslp.payment_allocations a WHERE a.payment_id=f.id AND NOT EXISTS(
    SELECT 1 FROM uslp.fee_entries WHERE reverses_id IN(a.payment_id,a.charge_id))),0) allocated
    FROM uslp.fee_entries f JOIN uslp.v_student_directory d USING(student_id) JOIN uslp.semesters t USING(semester_id)
    WHERE f.id=:i AND f.kind='payment' AND """
        + FEE_SCOPE,
        i=positive(payment_id),
        manage="finance.manage" in w.permissions,
        u=w.user_id,
    )


def payment_schedule(c, w, limit=100, offset=0):
    return listing(
        c,
        """SELECT d.student_number,f.id charge_id,f.reference,f.currency,i.due_on,i.amount scheduled_amount,
    f.amount-coalesce((SELECT sum(a.amount) FROM uslp.payment_allocations a WHERE a.charge_id=f.id AND NOT EXISTS(
    SELECT 1 FROM uslp.fee_entries WHERE reverses_id=a.payment_id)),0) charge_remaining
    FROM uslp.fee_entries f JOIN uslp.v_student_directory d USING(student_id) LEFT JOIN uslp.installments i ON i.charge_id=f.id
    WHERE f.kind='charge' AND NOT EXISTS(SELECT 1 FROM uslp.fee_entries WHERE reverses_id=f.id) AND """
        + FEE_SCOPE
        + " ORDER BY f.id,i.due_on",
        limit,
        offset,
        manage="finance.manage" in w.permissions,
        u=w.user_id,
    )


def explain_teaching(c, w, class_session_id, explanation):
    return one(
        c,
        """INSERT INTO uslp.teaching_reviews(class_session_id,lecturer_id,explanation)
    SELECT s.class_session_id,l.lecturer_id,:msg FROM uslp.class_sessions s JOIN uslp.teaching_assignments t USING(offering_id)
    JOIN uslp.lecturers l USING(lecturer_id) WHERE s.class_session_id=:i AND l.user_id=:u AND l.is_active
    AND NOT s.cancelled AND s.starts_at<=now() RETURNING id,state""",
        msg=label(explanation, 800),
        i=positive(class_session_id),
        u=w.user_id,
    )


def teaching_report(c, w, limit=100, offset=0):
    return listing(
        c,
        """SELECT r.id,s.class_session_id,l.staff_number,k.course_code,s.starts_at,s.ends_at,g.arrived_at,g.departed_at,
     r.explanation,r.state,r.decision_note FROM uslp.class_sessions s JOIN uslp.teaching_assignments a USING(offering_id)
     JOIN uslp.course_offerings o USING(offering_id) JOIN uslp.courses k USING(course_id)
     JOIN uslp.lecturers l USING(lecturer_id) LEFT JOIN uslp.teaching_log g USING(class_session_id,lecturer_id)
     LEFT JOIN uslp.teaching_reviews r USING(class_session_id,lecturer_id)
     WHERE NOT s.cancelled AND s.starts_at<=now() ORDER BY s.starts_at DESC,s.class_session_id,l.staff_number""",
        limit,
        offset,
    )


def review_teaching(c, w, id, decision, reason):
    r = review(c, w, "teaching_reviews", id, decision, reason)
    return dict(id=id, state=r["state"])


def archived_resources(c, w, limit=100, offset=0):
    return listing(
        c,
        "SELECT r.id,k.course_code,r.kind,r.title,r.version FROM uslp.teaching_resources r JOIN uslp.course_offerings o USING(offering_id) JOIN uslp.courses k USING(course_id) WHERE r.archived AND "
        + MANAGE
        + " ORDER BY r.id DESC",
        limit,
        offset,
        **scope(w),
    )


def archive_resource(c, w, id, version):
    return one(
        c,
        """UPDATE uslp.teaching_resources r SET archived=true,published=false,version=r.version+1 FROM uslp.course_offerings o
    WHERE o.offering_id=r.offering_id AND r.id=:i AND r.version=:v AND NOT r.archived AND """
        + MANAGE
        + " RETURNING r.id,r.version",
        i=positive(id),
        v=positive(version),
        **scope(w),
    )


def restore_resource(c, w, id, version):
    return one(
        c,
        """UPDATE uslp.teaching_resources r SET archived=false,version=r.version+1 FROM uslp.course_offerings o
    WHERE o.offering_id=r.offering_id AND r.id=:i AND r.version=:v AND r.archived AND """
        + MANAGE
        + " RETURNING r.id,r.version,r.published",
        i=positive(id),
        v=positive(version),
        **scope(w),
    )


def previous_file(c, w, submission_id, version):
    import base64
    from .live_modules import SUB_FROM, SUB_VISIBLE
    from .documents import validate

    row = one(
        c,
        "SELECT p.filename,p.contents "
        + SUB_FROM
        + " JOIN uslp.previous_attempts p ON p.submission_id=sub.id WHERE sub.id=:s AND p.version=:v AND p.contents IS NOT NULL AND "
        + SUB_VISIBLE,
        **scope(w),
        s=positive(submission_id),
        v=positive(version),
    )
    data = bytes(row["contents"])
    validate(row["filename"], data, True)
    c.execute(
        text(
            "INSERT INTO uslp.operation_history(actor,operation,record_key) VALUES(:u,'previous_file',:k)"
        ),
        dict(u=w.user_id, k=f"{submission_id}/{version}"),
    )
    return dict(filename=row["filename"], base64=base64.b64encode(data).decode("ascii"))


READS = (
    previous_file,
    list_prerequisites,
    my_drops,
    drop_queue,
    weight_sheet,
    result_candidates,
    result_queue,
    transcript,
    credit_summary,
    performance_report,
    exam_roster,
    my_clearances,
    survey_directory,
    payment_receipt,
    payment_schedule,
    teaching_report,
    archived_resources,
)
WRITES = (
    edit_calendar_draft,
    add_prerequisite,
    remove_prerequisite,
    request_drop,
    decide_drop,
    set_weight,
    propose_result,
    propose_pass,
    decide_result,
    set_clearance,
    allocate_payment,
    add_installment,
    explain_teaching,
    review_teaching,
    archive_resource,
    restore_resource,
)
