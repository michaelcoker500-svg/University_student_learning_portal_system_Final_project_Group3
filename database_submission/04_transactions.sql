-- Use the entire script, or run each complete transaction separately on the exam DB.
-- The inserted department is removed by a later COMMIT. Audit history remains.
BEGIN;
DO $$ BEGIN IF current_database()<>'uslp_group3_exam' THEN RAISE EXCEPTION 'Wrong database'; END IF; END $$;
INSERT INTO uslp.departments(department_code,department_name) VALUES ('LABX','Database Practice Lab') RETURNING *;
COMMIT;

BEGIN;
DO $$ BEGIN IF current_database()<>'uslp_group3_exam' THEN RAISE EXCEPTION 'Wrong database'; END IF; END $$;
UPDATE uslp.departments SET department_name='Revised Practice Lab' WHERE department_code='LABX' RETURNING *;
SAVEPOINT before_delete;
DELETE FROM uslp.departments WHERE department_code='LABX' RETURNING department_code;
ROLLBACK TO SAVEPOINT before_delete;
SELECT department_name FROM uslp.departments WHERE department_code='LABX';
ROLLBACK;

BEGIN;
DO $$ BEGIN IF current_database()<>'uslp_group3_exam' THEN RAISE EXCEPTION 'Wrong database'; END IF; END $$;
SELECT department_name AS original_after_rollback FROM uslp.departments WHERE department_code='LABX';
DELETE FROM uslp.departments WHERE department_code='LABX' AND department_name='Database Practice Lab' RETURNING department_code;
COMMIT;

BEGIN;
DO $$ BEGIN IF current_database()<>'uslp_group3_exam' THEN RAISE EXCEPTION 'Wrong database'; END IF; END $$;
SELECT uslp.enroll_student(4,3) AS temporary_enrolment;
CALL uslp.correct_attendance(3,'excused',1,'Verified medical absence');
SELECT attendance_id,status,correction_reason FROM uslp.attendance WHERE attendance_id=3;
SELECT operation,old_data->>'status' AS previous,new_data->>'status' AS revised
FROM uslp.audit_logs WHERE table_name='attendance' ORDER BY audit_id DESC LIMIT 1;
ROLLBACK;
SELECT status AS restored_status FROM uslp.attendance WHERE attendance_id=3;
