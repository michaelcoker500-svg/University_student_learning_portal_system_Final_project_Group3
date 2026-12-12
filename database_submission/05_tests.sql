-- Baseline tests. Run after sample import and before editing sample records.
BEGIN;
DO $test$
BEGIN
 IF current_database()<>'uslp_group3_exam' THEN RAISE EXCEPTION 'Wrong database'; END IF;
 IF (SELECT count(*) FROM pg_tables WHERE schemaname='uslp')<>58 OR
    (SELECT count(*) FROM uslp.v_student_directory)<>4 THEN RAISE EXCEPTION 'Baseline differs'; END IF;
 IF EXISTS(SELECT FROM uslp.students s LEFT JOIN uslp.student_profile_details p ON p.student_id=s.student_number
 WHERE p.student_id IS NULL OR (s.first_name,s.last_name,s.phone_number,s.email,s.admitted_on,s.study_level)
 IS DISTINCT FROM (p.first_name,p.last_name,p.phone_number,p.email,p.admitted_on,p.study_level)) THEN RAISE EXCEPTION 'Profile mismatch'; END IF;
 RAISE NOTICE 'PASS schema, view and roster synchronisation';
 BEGIN
  INSERT INTO uslp.enrollments(student_id,offering_id) VALUES(1,1);
  RAISE EXCEPTION 'Duplicate enrolment allowed';
 EXCEPTION WHEN unique_violation THEN RAISE NOTICE 'PASS duplicate enrolment rejected'; END;
 BEGIN
  INSERT INTO uslp.teaching_assignments(offering_id,lecturer_id) VALUES(1,999999);
  RAISE EXCEPTION 'Unknown lecturer allowed';
 EXCEPTION WHEN foreign_key_violation THEN RAISE NOTICE 'PASS orphan rejected'; END;
 BEGIN
  UPDATE uslp.grades SET mark_percent=101 WHERE grade_id=1;
  RAISE EXCEPTION 'Invalid mark allowed';
 EXCEPTION WHEN check_violation THEN RAISE NOTICE 'PASS mark bounds'; END;
 BEGIN
  CALL uslp.record_attendance(1,1,'late',1);
  RAISE EXCEPTION 'Duplicate attendance allowed';
 EXCEPTION WHEN unique_violation THEN RAISE NOTICE 'PASS duplicate attendance rejected'; END;
 BEGIN
  CALL uslp.record_attendance(1,2,'late',1);
  RAISE EXCEPTION 'Wrong offering allowed';
 EXCEPTION WHEN check_violation THEN RAISE NOTICE 'PASS cross-offering attendance rejected'; END;
 BEGIN
  CALL uslp.correct_attendance(3,'late',1,' ');
  RAISE EXCEPTION 'No reason supplied';
 EXCEPTION WHEN check_violation THEN RAISE NOTICE 'PASS blank correction reason rejected'; END;
 CALL uslp.correct_attendance(3,'excused',1,'Classroom verification');
 IF NOT EXISTS(SELECT FROM uslp.audit_logs WHERE table_name='attendance' AND old_data->>'status'='absent'
 AND new_data->>'status'='excused' AND new_data->>'correction_reason'='Classroom verification') THEN RAISE EXCEPTION 'Missing audit event'; END IF;
 RAISE NOTICE 'PASS correction and audit trail';
END $test$;
ROLLBACK;
SELECT status FROM uslp.attendance WHERE attendance_id=3;
BEGIN;
DO $$
DECLARE i bigint;
BEGIN
 IF current_database()<>'uslp_group3_exam' THEN RAISE EXCEPTION 'Wrong database'; END IF;
 IF (SELECT count(*) FROM pg_constraint WHERE connamespace='uslp'::regnamespace AND contype='p')<>58 THEN RAISE EXCEPTION 'Missing primary key'; END IF;
 INSERT INTO uslp.surveys(title,questions,opens_at,closes_at,minimum_responses)
 VALUES ('Trial',ARRAY['Clarity','Pace'],now(),now()+interval '1 day',2) RETURNING id INTO i;
 BEGIN
  INSERT INTO uslp.survey_responses(survey_id,ratings) VALUES(i,ARRAY[5]);
  RAISE EXCEPTION 'Incomplete answer allowed';
 EXCEPTION WHEN check_violation THEN RAISE NOTICE 'PASS incomplete answer blocked'; END;
 INSERT INTO uslp.survey_responses VALUES(i,ARRAY[5,4]);
 IF (SELECT count(*) FROM uslp.v_response_item a JOIN uslp.survey_responses r USING(response_id) WHERE survey_id=i)<>2 THEN RAISE EXCEPTION 'Answer count'; END IF;
 BEGIN
  UPDATE uslp.surveys SET questions=ARRAY['Revised','Pace'] WHERE id=i;
  RAISE EXCEPTION 'An answered question was changed';
 EXCEPTION WHEN check_violation THEN RAISE NOTICE 'PASS answered questions protected'; END;
 BEGIN
  INSERT INTO uslp.survey_responses(survey_id,ratings) VALUES(i,ARRAY[5,6]);
  RAISE EXCEPTION 'Rating above five accepted';
 EXCEPTION WHEN check_violation THEN RAISE NOTICE 'PASS rating bounds'; END;
 RAISE NOTICE 'PASS identity, existing insert contract and two atomic ratings';
END $$;
ROLLBACK;
