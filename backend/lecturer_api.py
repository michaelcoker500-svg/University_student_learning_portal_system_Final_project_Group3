"""Lecturer directory operations for the Group Three portal service."""

from sqlalchemy import text

from .portal_data import PortalError


PROFILE_SQL = """
    SELECT
        l.lecturer_id AS id,
        l.staff_number,
        l.first_name,
        l.last_name,
        concat_ws(' ', l.first_name, l.last_name) AS full_name,
        l.department_id,
        d.department_name AS department,
        l.email,
        l.phone_number,
        l.gender,
        l.is_active,
        l.updated_at::text AS version
    FROM uslp.lecturers AS l
    LEFT JOIN uslp.departments AS d
        ON d.department_id = l.department_id
"""


def positive_id(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise PortalError("Select a valid record.", 400)
    return value


def required_text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise PortalError(f"{field} is required.", 400)
    return value.strip()


def profile_fields(staff_number, first_name, last_name, department_id,
                   email, phone_number, gender):
    fields = {
        "staff_number": required_text(staff_number, "Staff number"),
        "first_name": required_text(first_name, "First name"),
        "last_name": required_text(last_name, "Last name"),
        "department_id": positive_id(department_id),
        "email": required_text(email, "Email"),
        "phone_number": required_text(phone_number, "Phone number"),
        "gender": required_text(gender, "Gender"),
    }
    address = fields["email"]
    local, separator, domain = address.partition("@")
    if (not separator or not local or not domain or "@" in domain
            or any(ch.isspace() for ch in address)):
        raise PortalError("Enter a valid email address.", 400)
    return fields


def list_lecturers(conn, who):
    query = PROFILE_SQL + " ORDER BY l.last_name, l.first_name, l.lecturer_id"
    lecturers = [
        dict(row)
        for row in conn.execute(text(query)).mappings()
    ]

    # An offering identifies a particular delivery of a course.
    # Several offerings may therefore represent one distinct course.
    assignments = conn.execute(text("""
        SELECT ta.lecturer_id, ta.offering_id, o.course_id
        FROM uslp.teaching_assignments AS ta
        JOIN uslp.course_offerings AS o
            ON o.offering_id = ta.offering_id
    """)).mappings()

    courses_by_lecturer = {}
    offerings_by_lecturer = {}
    all_courses = set()

    for assignment in assignments:
        lecturer_id = assignment["lecturer_id"]
        course_id = assignment["course_id"]
        courses_by_lecturer.setdefault(lecturer_id, set()).add(course_id)
        offerings_by_lecturer.setdefault(lecturer_id, set()).add(
            assignment["offering_id"]
        )
        all_courses.add(course_id)

    for lecturer in lecturers:
        lecturer_id = lecturer["id"]
        lecturer["assigned_courses"] = len(courses_by_lecturer.get(lecturer_id, ()))
        lecturer["assigned_offerings"] = len(offerings_by_lecturer.get(lecturer_id, ()))

    return {
        "lecturers": lecturers,
        "totals": {
            "active": sum(row["is_active"] is True for row in lecturers),
            "inactive": sum(row["is_active"] is False for row in lecturers),
            "assigned_courses": len(all_courses),
        },
    }


def get_lecturer(conn, who, id):
    lecturer_id = positive_id(id)
    query = PROFILE_SQL + " WHERE l.lecturer_id = :id"
    lecturer = conn.execute(
        text(query), {"id": lecturer_id}
    ).mappings().one_or_none()

    if lecturer is None:
        raise PortalError("Lecturer could not be found.", 404)

    offerings = conn.execute(text("""
        SELECT
            o.offering_id,
            c.course_id,
            c.course_code,
            c.course_title,
            sem.semester_id,
            sem.semester_name,
            sem.academic_session_id
        FROM uslp.teaching_assignments AS ta
        JOIN uslp.course_offerings AS o
            ON o.offering_id = ta.offering_id
        JOIN uslp.courses AS c
            ON c.course_id = o.course_id
        JOIN uslp.semesters AS sem
            ON sem.semester_id = o.semester_id
        WHERE ta.lecturer_id = :id
        ORDER BY sem.starts_on DESC, c.course_code, o.offering_id
    """), {"id": lecturer_id}).mappings()

    return {
        "lecturer": dict(lecturer),
        "offerings": [dict(row) for row in offerings],
    }


def add_lecturer(conn, who, staff_number, first_name, last_name,
                 department_id, email, phone_number, gender):
    fields = profile_fields(
        staff_number, first_name, last_name, department_id,
        email, phone_number, gender
    )
    row = conn.execute(text("""
        INSERT INTO uslp.lecturers (
            staff_number, first_name, last_name, department_id,
            email, phone_number, gender, is_active
        )
        VALUES (
            :staff_number, :first_name, :last_name, :department_id,
            :email, :phone_number, :gender, true
        )
        RETURNING lecturer_id AS id, updated_at::text AS version
    """), fields).mappings().one()
    return dict(row)


def edit_lecturer(conn, who, id, version, staff_number, first_name,
                  last_name, department_id, email, phone_number,
                  gender, is_active):
    if not isinstance(is_active, bool):
        raise PortalError("Active status must be true or false.", 400)

    fields = profile_fields(
        staff_number, first_name, last_name, department_id,
        email, phone_number, gender
    )
    fields.update(
        id=positive_id(id),
        version=required_text(version, "Record version"),
        is_active=is_active,
    )

    row = conn.execute(text("""
        UPDATE uslp.lecturers
        SET staff_number = :staff_number,
            first_name = :first_name,
            last_name = :last_name,
            department_id = :department_id,
            email = :email,
            phone_number = :phone_number,
            gender = :gender,
            is_active = :is_active,
            updated_at = clock_timestamp()
        WHERE lecturer_id = :id
          AND updated_at::text = :version
        RETURNING lecturer_id AS id, updated_at::text AS version
    """), fields).mappings().one_or_none()

    if row is None:
        raise PortalError(
            "The lecturer changed or is no longer available. Refresh and try again.",
            409,
        )
    return dict(row)