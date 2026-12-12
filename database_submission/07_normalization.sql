-- Exam only. The temporary relations disappear on rollback. No application data is changed.
BEGIN;
DO $$ BEGIN IF current_database()<>'uslp_group3_exam' THEN RAISE EXCEPTION 'Wrong database'; END IF; END $$;
-- UNF. One row per learner with a repeating list of course offerings.
SELECT s.student_id,array_agg(e.offering_id ORDER BY e.offering_id) AS offerings
 FROM uslp.students s JOIN uslp.enrollments e ON e.student_id=s.student_number GROUP BY 1 ORDER BY 1;
-- 1NF. Each registration has one learner and one offering. Natural key (learner, offering).
CREATE TEMP TABLE reg_1 AS
 SELECT s.student_number AS learner,s.student_id AS official_id,s.programme_id,p.programme_name,
 e.offering_id AS offering,o.course_id,c.course_title,o.semester_id,e.status
 FROM uslp.enrollments e JOIN uslp.students s ON e.student_id=s.student_number
 JOIN uslp.programmes p ON p.programme_id=s.programme_id
 JOIN uslp.course_offerings o ON o.offering_id=e.offering_id JOIN uslp.courses c ON c.course_id=o.course_id;
ALTER TABLE reg_1 ADD PRIMARY KEY(learner,offering);
TABLE reg_1;
-- 2NF. Student facts and offering facts each depend on only half of the original pair.
CREATE TEMP TABLE learner_2 AS SELECT DISTINCT learner,official_id,programme_id,programme_name FROM reg_1;
ALTER TABLE learner_2 ADD PRIMARY KEY(learner);
CREATE TEMP TABLE offer_2 AS SELECT DISTINCT offering,course_id,course_title,semester_id FROM reg_1;
ALTER TABLE offer_2 ADD PRIMARY KEY(offering);
CREATE TEMP TABLE registration AS SELECT learner,offering,status FROM reg_1;
ALTER TABLE registration ADD PRIMARY KEY(learner,offering);
-- 3NF. Separate programme and course descriptions from the IDs determining them.
-- Use the full catalogues so courses offered to nobody are preserved too.
CREATE TEMP TABLE programme_3 AS SELECT programme_id,programme_name FROM uslp.programmes;
ALTER TABLE programme_3 ADD PRIMARY KEY(programme_id);
CREATE TEMP TABLE course_3 AS SELECT course_id,course_title FROM uslp.courses;
ALTER TABLE course_3 ADD PRIMARY KEY(course_id);
CREATE TEMP TABLE learner_3 AS SELECT student_number AS learner, student_id AS official_id,programme_id FROM uslp.students;
ALTER TABLE learner_3 ADD PRIMARY KEY(learner),ADD UNIQUE(official_id),ADD FOREIGN KEY(programme_id) REFERENCES programme_3;
CREATE TEMP TABLE offer_3 AS SELECT offering_id AS offering,course_id,semester_id FROM uslp.course_offerings;
ALTER TABLE offer_3 ADD PRIMARY KEY(offering), ADD UNIQUE(course_id,semester_id),ADD FOREIGN KEY(course_id) REFERENCES course_3;
ALTER TABLE registration ADD FOREIGN KEY(learner) REFERENCES learner_3, ADD FOREIGN KEY(offering) REFERENCES offer_3;
CREATE TEMP VIEW reconstructed AS
 SELECT learner,official_id,programme_id,programme_name,offering,course_id,course_title,semester_id,status
 FROM registration JOIN learner_3 USING(learner) JOIN programme_3 USING(programme_id)
 JOIN offer_3 USING(offering) JOIN course_3 USING(course_id);
DO $$ BEGIN
 IF EXISTS ((TABLE reg_1 EXCEPT ALL TABLE reconstructed) UNION ALL (TABLE reconstructed EXCEPT ALL TABLE reg_1))
 THEN RAISE EXCEPTION 'Decomposition changed registrations'; END IF;
 RAISE NOTICE 'PASS 3NF registration example is lossless in both directions';
END $$;
SELECT count(*) AS reconstructed_registrations FROM reconstructed;
-- The implementation carries an extra offering ID for two composite references.
-- Check that the normalized grade projection can recover it without losing rows.
SELECT count(*) AS recovered_grades FROM uslp.v_grade_fact g
 JOIN uslp.enrollments e ON e.enrollment_id=g.enrollment_id
 JOIN uslp.assessments a ON a.assessment_id=g.assessment_id AND a.offering_id=e.offering_id;
ROLLBACK;
