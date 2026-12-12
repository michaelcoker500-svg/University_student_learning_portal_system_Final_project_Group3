"""Deliver notifications in the same transaction as each successful portal action."""

from sqlalchemy import text
from .portal_data import one, rows
from .live_modules import TEAM, ENROLLED, scope


def rooms(conn, who):
    return rows(
        conn,
        """SELECT c.course_code, c.course_title, s.topic, s.room, s.class_session_id,
        to_char(s.starts_at AT TIME ZONE 'UTC','YYYY-MM-DD HH24:MI') AS starts,
        to_char(s.ends_at AT TIME ZONE 'UTC','HH24:MI') AS ends,
        CASE WHEN s.ends_at<=now() THEN 'Past' WHEN s.starts_at<=now() THEN 'Now'
             ELSE 'Upcoming' END AS phase
        FROM uslp.class_sessions s JOIN uslp.course_offerings o USING(offering_id)
        JOIN uslp.courses c USING(course_id)
        WHERE NOT s.cancelled AND nullif(trim(s.room),'') IS NOT NULL AND ("""
        + TEAM
        + " OR (:student AND "
        + ENROLLED
        + """))
        ORDER BY s.ends_at<=now(), CASE WHEN s.ends_at>now() THEN s.starts_at END,
        s.starts_at DESC,s.class_session_id""",
        **scope(who),
    )


def announce(conn, oid, title, message, *, broadcast=False, personal=None):
    # A single user may belong to multiple roles. Insert only once per account.
    conn.execute(
        text("""
        WITH audience AS (
          SELECT ur.user_id FROM uslp.user_roles ur JOIN uslp.roles r USING(role_id)
            WHERE r.role_name IN ('Administrator','Super Administrator')
          UNION SELECT l.user_id FROM uslp.teaching_assignments t JOIN uslp.lecturers l USING(lecturer_id)
            WHERE t.offering_id=:oid AND l.is_active
          UNION SELECT a.user_id FROM uslp.enrollments e JOIN uslp.student_accounts a USING(student_id)
            WHERE e.offering_id=:oid AND CASE WHEN CAST(:personal AS bigint) IS NULL
                THEN e.status='enrolled' ELSE e.enrollment_id=:personal END
        )
        INSERT INTO uslp.notifications(recipient_user_id,title,message)
        SELECT u.user_id,:title,CASE WHEN a.user_id IS NOT NULL THEN c.course_code || ' · ' || :msg
            ELSE 'A course has published a learning update. Your academic tools show your enrolled courses.' END
        FROM uslp.users u LEFT JOIN audience a ON a.user_id=u.user_id
        JOIN uslp.course_offerings o ON o.offering_id=:oid JOIN uslp.courses c USING(course_id)
        WHERE u.is_active AND (:broadcast OR a.user_id IS NOT NULL)
        """),
        dict(oid=oid, title=title, msg=message, broadcast=broadcast, personal=personal),
    )


def notify(conn, operation, result):
    if operation in ("create_resource", "update_resource"):
        row = one(
            conn,
            """SELECT offering_id,title,kind,published,author_id,
            to_char(due_at AT TIME ZONE 'UTC','YYYY-MM-DD HH24:MI') AS due
            FROM uslp.teaching_resources WHERE id=:id""",
            id=result["id"],
        )
        if row["published"]:
            kind = "Assignment" if row["kind"] == "assignment" else "Learning material"
            note = row["title"] + (
                " · Due " + row["due"] + " UTC" if row["due"] else ""
            )
            announce(
                conn,
                row["offering_id"],
                kind + " published or updated",
                note,
                broadcast=True,
            )
            result["notice"] = "published"
        elif row["kind"] == "assignment" and operation == "create_resource":
            conn.execute(text("""
                INSERT INTO uslp.notifications(recipient_user_id,title,message)
                VALUES (:uid,'Assignment draft saved',:message)
            """), {"uid":row["author_id"], "message":row["title"] + " · Only you received this notice. Publish to notify students."})
            result["notice"] = "draft"
        else:
            result["notice"] = "unpublished"
    elif operation in ("schedule_class", "change_schedule", "create_class_session"):
        row = one(
            conn,
            """SELECT offering_id,topic,to_jsonb(s)->>'room' AS room,
            coalesce((to_jsonb(s)->>'cancelled')::boolean,false) AS cancelled,
            to_char(starts_at AT TIME ZONE 'UTC','YYYY-MM-DD HH24:MI') AS start
            FROM uslp.class_sessions s WHERE class_session_id=:id""",
            id=result.get("id", result.get("class_session_id")),
        )
        title = (
            "Class cancelled"
            if row["cancelled"]
            else "Class updated"
            if operation == "change_schedule"
            else "Class scheduled"
        )
        announce(
            conn,
            row["offering_id"],
            title,
            f"{row['topic']} · {row['start']} UTC · Room {row['room'] or 'pending'}",
        )
    elif operation in (
        "submit_work",
        "review_work",
        "add_enrollment",
        "withdraw_enrollment",
    ):
        if operation in ("submit_work", "review_work"):
            row = one(
                conn,
                """SELECT r.offering_id,r.title,s.enrollment_id FROM uslp.student_submissions s
                JOIN uslp.teaching_resources r ON s.resource_id=r.id WHERE s.id=:id""",
                id=result["id"],
            )
            title = (
                "Assignment submitted"
                if operation == "submit_work"
                else "Feedback available"
            )
            note = f"{row['title']} · Submission #{result['id']}"
        else:
            row = one(
                conn,
                "SELECT offering_id,enrollment_id FROM uslp.enrollments WHERE enrollment_id=:id",
                id=result["id"],
            )
            title = (
                "Enrolment confirmed"
                if operation == "add_enrollment"
                else "Enrolment withdrawn"
            )
            note = "Open Enrolments for details."
        announce(conn, row["offering_id"], title, note, personal=row["enrollment_id"])
    elif operation == "publish_results":
        row = one(
            conn,
            "SELECT offering_id,title FROM uslp.assessments WHERE assessment_id=:id",
            id=result["id"],
        )
        announce(
            conn,
            row["offering_id"],
            "Results published",
            row["title"] + " · Open Gradebook for available results.",
        )
    return result
