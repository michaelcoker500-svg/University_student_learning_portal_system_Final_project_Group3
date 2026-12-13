-- Fictional classroom fixture. No credentials. For an empty schema only.
BEGIN;
DO $$ BEGIN IF current_database() <> 'uslp_group3_exam' THEN
 RAISE EXCEPTION 'Select the separate uslp_group3_exam database'; END IF; END $$;

INSERT INTO uslp.roles OVERRIDING SYSTEM VALUE VALUES
(1,'Super Administrator','Manage accounts, roles and academic records'),
(2,'Administrator','Manage operational academic records'),
(3,'Registrar','Manage students, academic structure and enrollment'),
(4,'Lecturer','Work with assigned course offerings'),
(5,'Student','View personal learning records');
ALTER TABLE uslp.roles ALTER COLUMN role_id RESTART WITH 6;
INSERT INTO uslp.permissions OVERRIDING SYSTEM VALUE VALUES
(1,'students.view','View student records'),
(2,'students.create','Register students'),
(3,'students.update','Update student details'),
(4,'students.deactivate','Deactivate students'),
(5,'lecturers.manage','Manage lecturer profiles'),
(6,'academics.manage','Manage departments, programmes and academic periods'),
(7,'courses.view','View courses and offerings'),
(8,'courses.manage','Manage courses and teaching assignments'),
(9,'enrollments.view','View enrollment records'),
(10,'enrollments.create','Create enrollments'),
(11,'enrollments.update','Withdraw or complete enrollments'),
(12,'attendance.view','View attendance'),
(13,'attendance.record','Record attendance'),
(14,'attendance.correct','Correct attendance with a reason'),
(15,'users.manage','Manage application accounts'),
(16,'roles.manage','Manage role assignments and permissions'),
(17,'audit.view','View administrative change history'),
(18,'students.view_own','View my student profile'),
(19,'courses.view_own','View courses in my enrolments'),
(20,'enrollments.view_own','View my enrolments'),
(21,'lessons.record','Record lesson progress for an authorised offering'),
(22,'students.delete','Delete an unreferenced student'),
(23,'enrollments.delete','Delete an enrolment without attendance history'),
(24,'grades.institution','Read and manage assessments and grades across the institution'),
(25,'grades.assigned','Read and manage assessments and grades for assigned offerings'),
(26,'grades.own','Read published assessments and personal released grades'),
(27,'lecturers.count','Read institution-wide active and total lecturer counts'),
(28,'notifications.send','Create an in-app notification for a recipient'),
(29,'attendance.view_own','View personal attendance history'),
(30,'finance.manage','Record, review and reverse student fee entries');
ALTER TABLE uslp.permissions ALTER COLUMN permission_id RESTART WITH 31;
INSERT INTO uslp.role_permissions VALUES
(1,1),
(2,1),
(3,1),
(4,1),
(1,2),
(2,2),
(3,2),
(1,3),
(2,3),
(3,3),
(1,4),
(2,4),
(3,4),
(1,5),
(2,5),
(1,6),
(2,6),
(3,6),
(1,7),
(2,7),
(3,7),
(4,7),
(1,8),
(2,8),
(3,8),
(1,9),
(2,9),
(3,9),
(4,9),
(1,10),
(2,10),
(3,10),
(1,11),
(2,11),
(3,11),
(1,12),
(2,12),
(3,12),
(4,12),
(1,13),
(2,13),
(4,13),
(1,14),
(2,14),
(1,15),
(2,15),
(1,16),
(1,17),
(2,17),
(1,21),
(1,22),
(1,23),
(2,21),
(2,22),
(2,23),
(3,21),
(4,21),
(5,18),
(5,19),
(5,20),
(1,24),
(2,24),
(3,24),
(4,25),
(5,26),
(1,27),
(2,27),
(3,27),
(1,28),
(2,28),
(3,28),
(5,29);
INSERT INTO uslp.departments(department_code,department_name) VALUES ('ICT','Information and Communication Technology'),('BUS','Business Studies');
INSERT INTO uslp.programmes(department_id,programme_code,programme_name,duration_years) VALUES (1,'BSEM','Software Engineering',4),(2,'BBA','Business Administration',4);
INSERT INTO uslp.academic_sessions(session_name,starts_on,ends_on) VALUES ('2026/2027','2026-09-01','2027-08-31');
INSERT INTO uslp.semesters(academic_session_id,semester_name,starts_on,ends_on) VALUES (1,'Semester 1','2026-09-01','2027-01-31'),(1,'Semester 2','2027-02-01','2027-07-31');
INSERT INTO uslp.courses(department_id,course_code,course_title,credits,total_lessons) VALUES
 (1,'DCOMP114','Database Systems',3,12),(1,'PROG211','Object-Oriented Programming 1',4,14),(2,'BUS101','Business Foundations',3,10);
INSERT INTO uslp.course_offerings(course_id,semester_id,enrollment_open) VALUES (1,1,true),(2,1,true),(3,1,true);
INSERT INTO uslp.students(student_id,programme_id,first_name,last_name,email,phone_number,gender,study_level,admitted_on) VALUES
 ('SL-001',1,'Aminata','Kamara','aminata.kamara@example.org','+23276001001','Female',2,'2025-09-03'),
 ('SL-002',1,'Musa','Jalloh','musa.jalloh@example.org','+23276001002','Male',2,'2025-09-03'),
 ('SL-003',1,'Isata','Turay','isata.turay@example.org','+23276001003','Female',2,'2025-09-03'),
 ('SL-004',2,'Sorie','Conteh','sorie.conteh@example.org','+23276001004','Male',1,'2026-09-03');
INSERT INTO uslp.class_lists(programme_id,class_label,semester_label,source_filename,source_sha256)
VALUES (1,'BSEM Year 2','Semester 1','sample.txt',encode(sha256(convert_to('SL-001,SL-002,SL-003','UTF8')),'hex'));
INSERT INTO uslp.class_list_entries SELECT 1,student_number,student_number,student_id FROM uslp.students WHERE programme_id=1;
INSERT INTO uslp.users(username,display_name) VALUES ('exam.teacher','Mariama Sesay'),('exam.student','Aminata Kamara'),('exam.admin','Group Three Administrator');
INSERT INTO uslp.user_roles VALUES (1,4),(2,5),(3,2);
INSERT INTO uslp.student_accounts(student_id,user_id) VALUES(1,2);
INSERT INTO uslp.lecturers(staff_number,user_id,department_id,first_name,last_name,email,phone_number,gender)
VALUES ('ICT-01',1,1,'Mariama','Sesay','mariama.sesay@example.org','+23276001005','Female');
INSERT INTO uslp.teaching_assignments(offering_id,lecturer_id) VALUES (1,1),(2,1);
INSERT INTO uslp.enrollments(student_id,offering_id,enrolled_on) VALUES (1,1,'2026-09-04'),(2,1,'2026-09-04'),(3,1,'2026-09-04'),(1,2,'2026-09-04');
INSERT INTO uslp.class_sessions(offering_id,topic,starts_at,ends_at,room) VALUES
(1,'Relational keys','2026-10-02 10:00+00','2026-10-02 11:00+00','ICT 2'),
(2,'Objects','2026-10-03 10:00+00','2026-10-03 11:00+00','ICT 3');
CALL uslp.record_attendance(1,1,'present',1);
CALL uslp.record_attendance(2,1,'late',1);
CALL uslp.record_attendance(3,1,'absent',1);
INSERT INTO uslp.assessments(offering_id,title,due_on,published) VALUES(1,'Relational design','2026-10-15',true),(1,'Practical SQL','2026-11-15',true);
INSERT INTO uslp.assessment_weights(assessment_id,weight,changed_by) VALUES (1,40,1),(2,60,1);
INSERT INTO uslp.grades(assessment_id,enrollment_id,offering_id,mark_percent,published,graded_by)
VALUES(1,1,1,90,true,1),(2,1,1,70,true,1),(1,2,1,65,true,1),(2,2,1,80,true,1),(1,3,1,52,true,1);
COMMIT;
