"""Print SQL for the database owner to grant the configured API role grading access."""
from .settings import read_connection


def main():
    role = '"' + read_connection()["user"].replace('"', '""') + '"'
    print("BEGIN;")
    print(f"GRANT SELECT, INSERT, UPDATE ON uslp.assessments, uslp.grades TO {role};")
    print(f"GRANT USAGE ON SEQUENCE uslp.assessments_assessment_id_seq, uslp.grades_grade_id_seq TO {role};")
    print("COMMIT;")


if __name__ == "__main__":
    main()
