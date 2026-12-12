-- Run after the host upgrade, in the portal database. Read-only checks.
SELECT current_database() AS database_name,
       (SELECT count(*) FROM uslp.students) AS students,
       (SELECT count(*) FROM uslp.v_student_directory) AS directory_rows,
       (SELECT count(*) FROM uslp.lecturers) AS lecturers,
       (SELECT count(*) FROM uslp.courses) AS courses,
       (SELECT count(*) FROM uslp.teaching_resources) AS teaching_resources;

-- Investigate any nonzero counts. Do not renumber primary or foreign keys.
SELECT
    (SELECT count(*) FROM uslp.students s
     LEFT JOIN uslp.v_student_directory d ON d.student_id=s.student_number
     WHERE d.student_id IS NULL OR d.student_number IS DISTINCT FROM s.student_id) AS mismatched_directory,
    (SELECT count(*) FROM uslp.students s
     LEFT JOIN uslp.student_profile_details p ON p.student_id=s.student_number
     WHERE p.student_id IS NULL) AS missing_profile,
    (SELECT count(*) FROM uslp.attendance a
     JOIN uslp.enrollments e USING(enrollment_id)
     JOIN uslp.class_sessions c ON c.class_session_id=a.class_session_id
     WHERE e.offering_id<>c.offering_id) AS attendance_wrong_offering,
    (SELECT count(*) FROM (SELECT class_session_id,enrollment_id FROM uslp.attendance
     GROUP BY class_session_id,enrollment_id HAVING count(*)>1) x) AS duplicate_marks;
SELECT row_number() OVER (ORDER BY student_number) AS roster_position,
       student_number AS internal_key,student_id AS official_id,
       first_name,last_name,programme_id,gender,email,phone_number,study_level,admitted_on,status
FROM uslp.students ORDER BY student_number ASC;
