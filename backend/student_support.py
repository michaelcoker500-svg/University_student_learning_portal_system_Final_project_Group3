"""Student-facing recommendations and surveys. Responses have no direct account key."""

from sqlalchemy import text
from .portal_data import one, rows, label, positive, PortalError
from .live_modules import scope, page, ENROLLED, MANAGE, RESOURCE_FROM, VISIBLE, TEAM
from .attendance import stamp


def add_recommendation(c, w, enrollment_id, recommendation, state, follow_up=None):
    if state not in ("open", "follow_up", "resolved"):
        raise PortalError("Invalid follow-up status.")
    r = one(
        c,
        """INSERT INTO uslp.advising_notes(enrollment_id,author_id,recommendation,state,follow_up)
    SELECT e.enrollment_id,:uid,:note,:state,:follow FROM uslp.enrollments e JOIN uslp.course_offerings o USING(offering_id)
    WHERE e.enrollment_id=:i AND e.status='enrolled' AND """
        + MANAGE
        + " RETURNING id",
        **scope(w),
        note=label(recommendation, 1500),
        state=state,
        follow=stamp(follow_up) if follow_up is not None else None,
        i=positive(enrollment_id),
    )
    c.execute(
        text("""INSERT INTO uslp.notifications(recipient_user_id,title,message)
    SELECT a.user_id,'Academic support','A recommendation is available in your advising history.'
    FROM uslp.student_accounts a JOIN uslp.enrollments e USING(student_id) WHERE enrollment_id=:i"""),
        dict(i=enrollment_id),
    )
    return r


def advising_history(c, w, limit=100, offset=0):
    return {
        "items": rows(
            c,
            """SELECT n.id,n.enrollment_id,n.state,n.recommendation,n.follow_up,n.created_at,k.course_code
    FROM uslp.advising_notes n JOIN uslp.enrollments e USING(enrollment_id) JOIN uslp.course_offerings o USING(offering_id)
    JOIN uslp.courses k USING(course_id) WHERE (n.author_id=:uid AND """
            + MANAGE
            + """) OR (:student AND EXISTS(
    SELECT 1 FROM uslp.student_accounts a WHERE a.student_id=e.student_id AND a.user_id=:uid))
    ORDER BY n.id DESC LIMIT :limit OFFSET :offset""",
            **scope(w),
            **page(offset, limit),
        )
    }


def create_survey(c, w, title, questions, opens_at, closes_at, minimum_responses, offering_id=None):
    if not isinstance(questions, list) or not 1 <= len(questions) <= 25:
        raise PortalError("Supply 1–25 rating questions.")
    if positive(minimum_responses, 1000000) < 2 or stamp(opens_at) >= stamp(closes_at):
        raise PortalError("Invalid response threshold or dates.")
    return one(
        c,
        """INSERT INTO uslp.surveys(offering_id,title,questions,opens_at,closes_at,minimum_responses)
    VALUES(:o,:t,:q,:a,:b,:n) RETURNING id""",
        o=None if offering_id is None else positive(offering_id),
        t=label(title, 140),
        q=[label(q, 250) for q in questions],
        a=stamp(opens_at),
        b=stamp(closes_at),
        n=minimum_responses,
    )


OPEN = (
    """ FROM uslp.surveys s LEFT JOIN uslp.course_offerings o USING(offering_id)
WHERE now()>=opens_at AND now()<closes_at AND (s.offering_id IS NULL OR """
    + ENROLLED
    + """)
AND NOT EXISTS(SELECT 1 FROM uslp.survey_participation p WHERE p.survey_id=s.id AND p.user_id=:uid)"""
)


def available_surveys(c, w, limit=100, offset=0):
    return {
        "items": rows(
            c,
            "SELECT s.id,s.title,s.questions,s.offering_id,s.closes_at"
            + OPEN
            + " ORDER BY closes_at,s.id LIMIT :limit OFFSET :offset",
            uid=w.user_id,
            **page(offset, limit),
        )
    }


def submit_survey(c, w, id, ratings):
    n = one(
        c, "SELECT cardinality(s.questions) n" + OPEN + " AND s.id=:i", uid=w.user_id, i=positive(id)
    )["n"]
    if (
        not isinstance(ratings, list)
        or len(ratings) != n
        or any(type(r) != int or not 1 <= r <= 5 for r in ratings)
    ):
        raise PortalError("Rate each item from 1 to 5.")
    c.execute(text("INSERT INTO uslp.survey_participation VALUES(:i,:u)"), dict(i=id, u=w.user_id))
    c.execute(text("INSERT INTO uslp.survey_responses VALUES(:i,:r)"), dict(i=id, r=ratings))
    return {"accepted": True}


def survey_summary(c, w, id):
    return {
        "items": rows(
            c,
            """SELECT j AS position,s.questions[j] question,count(*) responses,round(avg(r.ratings[j]),2) mean_rating
    FROM uslp.surveys s JOIN uslp.survey_responses r ON r.survey_id=s.id
    CROSS JOIN LATERAL generate_subscripts(r.ratings,1) j
    WHERE s.id=:i AND now()>=s.closes_at GROUP BY s.id,j HAVING count(*)>=s.minimum_responses ORDER BY j""",
            i=positive(id),
        )
    }


def search_portal(c, w, query, limit=50, offset=0):
    return {
        "items": rows(
            c,
            """SELECT * FROM (SELECT r.kind,r.id,r.title"""
            + RESOURCE_FROM
            + " WHERE "
            + VISIBLE
            + """ UNION ALL SELECT 'class',s.class_session_id,concat_ws(' ',k.course_code,s.topic,s.room) FROM uslp.class_sessions s
        JOIN uslp.course_offerings o USING(offering_id) JOIN uslp.courses k USING(course_id)
        WHERE NOT s.cancelled AND ("""
            + TEAM
            + " OR (:student AND "
            + ENROLLED
            + """))
        UNION ALL SELECT 'notification',notification_id,title FROM uslp.notifications WHERE recipient_user_id=:uid
        ) x WHERE strpos(lower(title),lower(:q))>0 ORDER BY kind,id DESC LIMIT :limit OFFSET :offset""",
            **scope(w),
            q=label(query, 150),
            **page(offset, limit),
        )
    }


OPERATIONS = {
    f.__name__: f
    for f in (
        add_recommendation,
        advising_history,
        create_survey,
        available_surveys,
        submit_survey,
        survey_summary,
        search_portal,
    )
}
