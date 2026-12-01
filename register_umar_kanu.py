from getpass import getpass

import psycopg

from backend.settings import read_connection
from backend.setup_portal import add_account


USERNAME = "umar.kanu"
DISPLAY_NAME = "Mr Umar Kanu"


def required(prompt):
    value = input(prompt).strip()
    if not value:
        raise ValueError("A required field was left empty.")
    return value


def main():
    config = read_connection()
    print("Database:", config["dbname"])
    print("Host:", config["host"])

    config["user"] = input("Database owner [postgres]: ").strip() or "postgres"
    config["password"] = getpass("PostgreSQL owner password: ")

    with psycopg.connect(**config) as conn:
        # Check for an existing registration before creating anything.
        existing = conn.execute(
            """
            SELECT username
            FROM uslp.users
            WHERE lower(username) = lower(%s)
            """,
            (USERNAME,),
        ).fetchone()

        if existing:
            raise ValueError(
                "The portal username umar.kanu already exists. "
                "Check that account before registering him again."
            )

        profiles = conn.execute(
            """
            SELECT lecturer_id, staff_number
            FROM uslp.lecturers
            WHERE lower(trim(first_name)) = 'umar'
              AND lower(trim(last_name)) = 'kanu'
            """
        ).fetchall()

        if profiles:
            staff_numbers = ", ".join(str(row[1]) for row in profiles)
            raise ValueError(
                f"A lecturer named Umar Kanu already exists under {staff_numbers}. "
                "Check the existing profile before creating another."
            )

        offerings = conn.execute(
            """
            SELECT
                o.offering_id,
                c.course_code,
                c.course_title,
                c.department_id,
                d.department_name,
                sem.semester_name,
                COUNT(e.enrollment_id) AS enrolled_students
            FROM uslp.course_offerings AS o
            JOIN uslp.courses AS c
                ON c.course_id = o.course_id
            JOIN uslp.departments AS d
                ON d.department_id = c.department_id
            JOIN uslp.semesters AS sem
                ON sem.semester_id = o.semester_id
            LEFT JOIN uslp.enrollments AS e
                ON e.offering_id = o.offering_id
               AND e.status = 'enrolled'
            WHERE (now() AT TIME ZONE 'UTC')::date
                  BETWEEN sem.starts_on AND sem.ends_on
            GROUP BY
                o.offering_id, c.course_code, c.course_title,
                c.department_id, d.department_name, sem.semester_name
            ORDER BY c.course_code, o.offering_id
            """
        ).fetchall()

        if not offerings:
            raise ValueError(
                "There are no offerings in a current semester. "
                "Create a current-semester offering in the portal, then run this again."
            )

        print("\nAvailable course offerings:")
        for oid, code, title, dept_id, dept_name, semester, count in offerings:
            print(f"  {oid} | {code} | {title} | {semester} | {count} enrolled")

        offering_id = int(required("\nEnter the offering ID Mr Kanu will teach: "))
        choices = {row[0]: row for row in offerings}
        if offering_id not in choices:
            raise ValueError("Choose an offering ID from the displayed list.")

        _, code, title, department_id, department, _, _ = choices[offering_id]

        staff_number = input("Staff number [DICT-L13]: ").strip() or "DICT-L13"
        taken = conn.execute(
            "SELECT 1 FROM uslp.lecturers WHERE staff_number = %s",
            (staff_number,),
        ).fetchone()
        if taken:
            raise ValueError(f"{staff_number} is already assigned to another profile.")

        email = required("Mr Kanu's email: ")
        phone = required("Mr Kanu's phone number, including +232: ")
        gender = required("Gender as recorded for Mr Kanu: ")

        password = getpass("Create his portal password (12–256 characters): ")
        if not 12 <= len(password) <= 256:
            raise ValueError("The portal password must contain 12–256 characters.")
        if password != getpass("Confirm his portal password: "):
            raise ValueError("The portal passwords do not match.")

        lecturer_id = conn.execute(
            """
            INSERT INTO uslp.lecturers (
                staff_number, first_name, last_name, department_id,
                email, phone_number, gender, is_active
            )
            VALUES (%s, 'Umar', 'Kanu', %s, %s, %s, %s, true)
            RETURNING lecturer_id
            """,
            (staff_number, department_id, email, phone, gender),
        ).fetchone()[0]

        # Existing project helper creates the active user, hashes the password,
        # assigns the role and links the user to this lecturer's staff number.
        add_account(conn, USERNAME, DISPLAY_NAME, "Lecturer", password, staff_number)

        conn.execute(
            """
            INSERT INTO uslp.teaching_assignments (offering_id, lecturer_id)
            VALUES (%s, %s)
            """,
            (offering_id, lecturer_id),
        )

    # The connection context commits before this success message is printed.
    print("\nLecturer registration successful.")
    print("Name:", DISPLAY_NAME)
    print("Portal username:", USERNAME)
    print("Role: Lecturer")
    print("Account: Active")
    print("Staff number:", staff_number)
    print("Department:", department)
    print(f"Assigned offering: {offering_id} | {code} | {title}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, psycopg.Error) as error:
        message = getattr(getattr(error, "diag", None), "message_primary", None)
        raise SystemExit(f"Registration stopped: {message or error}")