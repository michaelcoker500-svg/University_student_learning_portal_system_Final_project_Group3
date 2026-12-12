# Physical data dictionary

Generated from the tested PostgreSQL catalog. All tables are in uslp except the curriculum catalogue group in uslp_catalogue. The view uslp_portal.students adapts column names. FK references use parent keys. See 01_schema.sql and 01b_integrity.sql for defaults, indexes, constraint names and trigger bodies.

## Academic structure

### departments

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|department_id|bigint|yes|always|
|department_code|character varying(20)|yes||
|department_name|character varying(150)|yes||
|is_active|boolean|yes||

- `CHECK ((((department_code)::text = upper(btrim((department_code)::text))) AND ((department_code)::text <> ''::text)))`
- `CHECK ((btrim((department_name)::text) <> ''::text))`
- `PRIMARY KEY (department_id)`
- `UNIQUE (department_code)`

### programmes

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|programme_id|bigint|yes|always|
|department_id|bigint|yes||
|programme_code|character varying(20)|yes||
|programme_name|character varying(150)|yes||
|duration_years|smallint|yes||
|is_active|boolean|yes||

- `CHECK ((((programme_code)::text = upper(btrim((programme_code)::text))) AND ((programme_code)::text <> ''::text)))`
- `CHECK ((btrim((programme_name)::text) <> ''::text))`
- `CHECK ((duration_years > 0))`
- `FOREIGN KEY (department_id) REFERENCES uslp.departments(department_id) ON DELETE RESTRICT`
- `PRIMARY KEY (programme_id)`
- `UNIQUE (programme_code)`

### courses

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|course_id|bigint|yes|always|
|department_id|bigint|yes||
|course_code|character varying(20)|yes||
|course_title|character varying(180)|yes||
|credits|smallint|yes||
|is_active|boolean|yes||
|created_at|timestamp with time zone|yes||
|updated_at|timestamp with time zone|yes||
|total_lessons|integer|yes||

- `CHECK ((((course_code)::text = upper(btrim((course_code)::text))) AND ((course_code)::text <> ''::text)))`
- `CHECK (((total_lessons >= 1) AND (total_lessons <= 10000)))`
- `CHECK ((btrim((course_title)::text) <> ''::text))`
- `CHECK ((credits > 0))`
- `FOREIGN KEY (department_id) REFERENCES uslp.departments(department_id) ON DELETE RESTRICT`
- `PRIMARY KEY (course_id)`
- `UNIQUE (course_code)`

### academic_sessions

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|academic_session_id|bigint|yes|always|
|session_name|character varying(60)|yes||
|starts_on|date|yes||
|ends_on|date|yes||

- `CHECK ((btrim((session_name)::text) <> ''::text))`
- `CHECK ((ends_on >= starts_on))`
- `PRIMARY KEY (academic_session_id)`
- `UNIQUE (session_name)`

### semesters

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|semester_id|bigint|yes|always|
|academic_session_id|bigint|yes||
|semester_name|character varying(60)|yes||
|starts_on|date|yes||
|ends_on|date|yes||

- `CHECK ((btrim((semester_name)::text) <> ''::text))`
- `CHECK ((ends_on >= starts_on))`
- `FOREIGN KEY (academic_session_id) REFERENCES uslp.academic_sessions(academic_session_id) ON DELETE RESTRICT`
- `PRIMARY KEY (semester_id)`
- `UNIQUE (academic_session_id, semester_name)`

### course_offerings

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|offering_id|bigint|yes|always|
|course_id|bigint|yes||
|semester_id|bigint|yes||
|enrollment_open|boolean|yes||

- `FOREIGN KEY (course_id) REFERENCES uslp.courses(course_id) ON DELETE RESTRICT`
- `FOREIGN KEY (semester_id) REFERENCES uslp.semesters(semester_id) ON DELETE RESTRICT`
- `PRIMARY KEY (offering_id)`
- `UNIQUE (course_id, semester_id)`

### lecturers

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|lecturer_id|bigint|yes|always|
|staff_number|character varying(40)|yes||
|user_id|bigint|no||
|department_id|bigint|yes||
|first_name|character varying(80)|yes||
|last_name|character varying(80)|yes||
|email|character varying(254)|yes||
|is_active|boolean|yes||
|created_at|timestamp with time zone|yes||
|updated_at|timestamp with time zone|yes||
|phone_number|character varying(16)|yes||
|gender|character varying(30)|yes||

- `CHECK ((((staff_number)::text = upper(btrim((staff_number)::text))) AND ((staff_number)::text <> ''::text)))`
- `CHECK (((email)::text ~ '^[^[:space:]@]+@[^[:space:]@]+[.][^[:space:]@]+$'::text))`
- `CHECK (((phone_number)::text ~ '^[+]232[0-9]{8}$'::text))`
- `CHECK (((phone_number)::text ~ '^[+][1-9][0-9]{6,14}$'::text))`
- `CHECK ((btrim((first_name)::text) <> ''::text))`
- `CHECK ((btrim((gender)::text) <> ''::text))`
- `CHECK ((btrim((last_name)::text) <> ''::text))`
- `FOREIGN KEY (department_id) REFERENCES uslp.departments(department_id) ON DELETE RESTRICT`
- `FOREIGN KEY (user_id) REFERENCES uslp.users(user_id) ON DELETE RESTRICT`
- `PRIMARY KEY (lecturer_id)`
- `UNIQUE (staff_number)`
- `UNIQUE (user_id)`

### teaching_assignments

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|offering_id|bigint|yes||
|lecturer_id|bigint|yes||

- `FOREIGN KEY (lecturer_id) REFERENCES uslp.lecturers(lecturer_id) ON DELETE RESTRICT`
- `FOREIGN KEY (offering_id) REFERENCES uslp.course_offerings(offering_id) ON DELETE RESTRICT`
- `PRIMARY KEY (offering_id, lecturer_id)`

### prerequisites

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|id|bigint|yes|always|
|course_id|bigint|yes||
|required_course|bigint|yes||
|reference|text|yes||

- `CHECK ((course_id <> required_course))`
- `FOREIGN KEY (course_id) REFERENCES uslp.courses(course_id)`
- `FOREIGN KEY (required_course) REFERENCES uslp.courses(course_id)`
- `PRIMARY KEY (id)`
- `UNIQUE (course_id, required_course)`

## Student registration

### students

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|student_number|bigint|yes|always|
|student_id|character varying(40)|yes||
|programme_id|bigint|yes||
|status|character varying(15)|yes||
|created_at|timestamp with time zone|yes||
|updated_at|timestamp with time zone|yes||
|gender|character varying(30)|yes||
|first_name|character varying(80)|no||
|last_name|character varying(80)|no||
|email|character varying(254)|no||
|phone_number|character varying(16)|no||
|study_level|smallint|no||
|admitted_on|date|no||

- `CHECK (((status)::text = ANY (ARRAY[('active'::character varying)::text, ('inactive'::character varying)::text, ('suspended'::character varying)::text, ('graduated'::character varying)::text])))`
- `CHECK ((btrim((gender)::text) <> ''::text))`
- `CHECK ((btrim((student_id)::text) <> ''::text))`
- `FOREIGN KEY (programme_id) REFERENCES uslp.programmes(programme_id) ON DELETE RESTRICT`
- `FOREIGN KEY (student_number) REFERENCES uslp.student_profile_details(student_id) DEFERRABLE INITIALLY DEFERRED`
- `PRIMARY KEY (student_number)`
- `TRIGGER DEFERRABLE INITIALLY DEFERRED`
- `UNIQUE (student_id)`

### student_profile_details

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|student_id|bigint|yes||
|first_name|character varying(80)|yes||
|last_name|character varying(80)|yes||
|email|character varying(254)|yes||
|study_level|smallint|yes||
|admitted_on|date|yes||
|phone_number|character varying(16)|yes||

- `CHECK (((email)::text ~ '^[^[:space:]@]+@[^[:space:]@]+[.][^[:space:]@]+$'::text))`
- `CHECK (((phone_number)::text ~ '^[+]232[0-9]{8}$'::text))`
- `CHECK (((phone_number)::text ~ '^[+][1-9][0-9]{6,14}$'::text))`
- `CHECK ((btrim((first_name)::text) <> ''::text))`
- `CHECK ((btrim((last_name)::text) <> ''::text))`
- `CHECK ((study_level > 0))`
- `FOREIGN KEY (student_id) REFERENCES uslp.students(student_number) ON DELETE CASCADE`
- `PRIMARY KEY (student_id)`

### class_lists

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|class_list_id|bigint|yes|always|
|programme_id|bigint|yes||
|class_label|character varying(80)|yes||
|semester_label|character varying(80)|yes||
|source_filename|text|yes||
|source_sha256|character varying(64)|yes||
|imported_at|timestamp with time zone|yes||

- `CHECK (((source_sha256)::text ~ '^[0-9a-f]{64}$'::text))`
- `CHECK ((btrim((class_label)::text) <> ''::text))`
- `CHECK ((btrim((semester_label)::text) <> ''::text))`
- `CHECK ((btrim(source_filename) <> ''::text))`
- `FOREIGN KEY (programme_id) REFERENCES uslp.programmes(programme_id) ON DELETE RESTRICT`
- `PRIMARY KEY (class_list_id)`
- `UNIQUE (source_sha256)`

### class_list_entries

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|class_list_id|bigint|yes||
|student_id|bigint|yes||
|source_row|smallint|yes||
|source_code|character varying(40)|yes||

- `CHECK ((btrim((source_code)::text) <> ''::text))`
- `CHECK ((source_row > 0))`
- `FOREIGN KEY (class_list_id) REFERENCES uslp.class_lists(class_list_id) ON DELETE RESTRICT`
- `FOREIGN KEY (student_id) REFERENCES uslp.students(student_number) ON DELETE RESTRICT`
- `PRIMARY KEY (class_list_id, student_id)`
- `UNIQUE (class_list_id, source_code)`
- `UNIQUE (class_list_id, source_row)`

### enrollments

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|enrollment_id|bigint|yes|always|
|student_id|bigint|yes||
|offering_id|bigint|yes||
|enrolled_on|date|yes||
|status|character varying(12)|yes||
|created_at|timestamp with time zone|yes||
|lessons_completed|integer|yes||
|revision|bigint|yes||

- `CHECK (((status)::text = ANY (ARRAY[('enrolled'::character varying)::text, ('withdrawn'::character varying)::text, ('completed'::character varying)::text])))`
- `CHECK ((lessons_completed >= 0))`
- `FOREIGN KEY (offering_id) REFERENCES uslp.course_offerings(offering_id) ON DELETE RESTRICT`
- `FOREIGN KEY (student_id) REFERENCES uslp.students(student_number) ON DELETE RESTRICT`
- `PRIMARY KEY (enrollment_id)`
- `UNIQUE (student_id, offering_id)`

### registration_requests

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|id|bigint|yes|always|
|student_id|bigint|yes||
|offering_id|bigint|yes||
|created_at|timestamp with time zone|yes||
|state|text|yes||
|decided_by|bigint|no||
|decided_at|timestamp with time zone|no||
|reason|text|no||

- `CHECK ((state = ANY (ARRAY['pending'::text, 'approved'::text, 'rejected'::text, 'cancelled'::text])))`
- `FOREIGN KEY (decided_by) REFERENCES uslp.users(user_id)`
- `FOREIGN KEY (offering_id) REFERENCES uslp.course_offerings(offering_id)`
- `FOREIGN KEY (student_id) REFERENCES uslp.students(student_number)`
- `PRIMARY KEY (id)`

### registration_windows

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|offering_id|bigint|yes||
|opens_at|timestamp with time zone|yes||
|closes_at|timestamp with time zone|yes||
|capacity|integer|yes||

- `CHECK ((capacity > 0))`
- `CHECK ((opens_at < closes_at))`
- `FOREIGN KEY (offering_id) REFERENCES uslp.course_offerings(offering_id)`
- `PRIMARY KEY (offering_id)`

### drop_requests

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|id|bigint|yes|always|
|enrollment_id|bigint|yes||
|requester|bigint|yes||
|reason|text|yes||
|state|text|yes||
|created_at|timestamp with time zone|yes||
|reviewer|bigint|no||
|decision_note|text|no||
|decided_at|timestamp with time zone|no||

- `CHECK ((requester <> reviewer))`
- `CHECK ((state = ANY (ARRAY['pending'::text, 'approved'::text, 'rejected'::text])))`
- `FOREIGN KEY (enrollment_id) REFERENCES uslp.enrollments(enrollment_id)`
- `FOREIGN KEY (requester) REFERENCES uslp.users(user_id)`
- `FOREIGN KEY (reviewer) REFERENCES uslp.users(user_id)`
- `PRIMARY KEY (id)`

## Attendance and scheduling

### class_sessions

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|class_session_id|bigint|yes|always|
|offering_id|bigint|yes||
|starts_at|timestamp with time zone|yes||
|ends_at|timestamp with time zone|yes||
|topic|character varying(180)|yes||
|room|character varying(120)|no||
|schedule_version|integer|yes||
|cancelled|boolean|yes||

- `CHECK ((btrim((topic)::text) <> ''::text))`
- `CHECK ((ends_at > starts_at))`
- `FOREIGN KEY (offering_id) REFERENCES uslp.course_offerings(offering_id) ON DELETE RESTRICT`
- `PRIMARY KEY (class_session_id)`
- `UNIQUE (offering_id, starts_at)`

### attendance

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|attendance_id|bigint|yes|always|
|enrollment_id|bigint|yes||
|class_session_id|bigint|yes||
|status|character varying(10)|yes||
|recorded_by|bigint|yes||
|correction_reason|text|no||
|created_at|timestamp with time zone|yes||
|updated_at|timestamp with time zone|yes||

- `CHECK (((status)::text = ANY (ARRAY[('present'::character varying)::text, ('late'::character varying)::text, ('absent'::character varying)::text, ('excused'::character varying)::text])))`
- `FOREIGN KEY (class_session_id) REFERENCES uslp.class_sessions(class_session_id) ON DELETE RESTRICT`
- `FOREIGN KEY (enrollment_id) REFERENCES uslp.enrollments(enrollment_id) ON DELETE RESTRICT`
- `FOREIGN KEY (recorded_by) REFERENCES uslp.users(user_id) ON DELETE RESTRICT`
- `PRIMARY KEY (attendance_id)`
- `UNIQUE (enrollment_id, class_session_id)`

### qr_windows

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|class_session_id|bigint|yes||
|token_hash|text|yes||
|present_until|timestamp with time zone|yes||
|expires_at|timestamp with time zone|yes||
|closed_at|timestamp with time zone|no||
|phone_required|boolean|yes||

- `FOREIGN KEY (class_session_id) REFERENCES uslp.class_sessions(class_session_id)`
- `PRIMARY KEY (class_session_id)`
- `UNIQUE (token_hash)`

### qr_checkins

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|attendance_id|bigint|yes||
|checked_at|timestamp with time zone|yes||

- `FOREIGN KEY (attendance_id) REFERENCES uslp.attendance(attendance_id)`
- `PRIMARY KEY (attendance_id)`

### phone_codes

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|user_id|bigint|yes||
|class_session_id|bigint|yes||
|token_hash|text|yes||
|code_hash|text|yes||
|expires_at|timestamp with time zone|yes||
|used_at|timestamp with time zone|no||

- `FOREIGN KEY (class_session_id) REFERENCES uslp.qr_windows(class_session_id)`
- `FOREIGN KEY (user_id) REFERENCES uslp.users(user_id)`
- `PRIMARY KEY (user_id, class_session_id)`
- `UNIQUE (code_hash)`

### teaching_log

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|class_session_id|bigint|yes||
|lecturer_id|bigint|yes||
|arrived_at|timestamp with time zone|yes||
|departed_at|timestamp with time zone|no||
|explanation|text|no||

- `FOREIGN KEY (class_session_id) REFERENCES uslp.class_sessions(class_session_id)`
- `FOREIGN KEY (lecturer_id) REFERENCES uslp.lecturers(lecturer_id)`
- `PRIMARY KEY (class_session_id, lecturer_id)`

### teaching_reviews

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|id|bigint|yes|always|
|class_session_id|bigint|yes||
|lecturer_id|bigint|yes||
|explanation|text|yes||
|state|text|yes||
|reviewer|bigint|no||
|decision_note|text|no||
|decided_at|timestamp with time zone|no||

- `CHECK ((state = ANY (ARRAY['pending'::text, 'approved'::text, 'rejected'::text])))`
- `FOREIGN KEY (class_session_id) REFERENCES uslp.class_sessions(class_session_id)`
- `FOREIGN KEY (lecturer_id) REFERENCES uslp.lecturers(lecturer_id)`
- `FOREIGN KEY (reviewer) REFERENCES uslp.users(user_id)`
- `PRIMARY KEY (id)`
- `UNIQUE (class_session_id, lecturer_id)`

### calendar_entries

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|id|bigint|yes|always|
|semester_id|bigint|yes||
|offering_id|bigint|no||
|kind|text|yes||
|title|text|yes||
|starts_at|timestamp with time zone|yes||
|ends_at|timestamp with time zone|yes||
|venue|text|yes||
|published|boolean|yes||
|cancelled|boolean|yes||
|author_id|bigint|yes||
|version|integer|yes||

- `CHECK (((kind <> 'exam'::text) OR ((offering_id IS NOT NULL) AND (btrim(venue) <> ''::text))))`
- `CHECK ((ends_at > starts_at))`
- `CHECK ((kind = ANY (ARRAY['exam'::text, 'holiday'::text, 'deadline'::text, 'event'::text])))`
- `FOREIGN KEY (author_id) REFERENCES uslp.users(user_id)`
- `FOREIGN KEY (offering_id) REFERENCES uslp.course_offerings(offering_id)`
- `FOREIGN KEY (semester_id) REFERENCES uslp.semesters(semester_id)`
- `PRIMARY KEY (id)`

### exam_clearance

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|id|bigint|yes|always|
|exam_id|bigint|yes||
|enrollment_id|bigint|yes||
|eligible|boolean|yes||
|reason|text|yes||
|reviewer|bigint|yes||
|decided_at|timestamp with time zone|yes||

- `FOREIGN KEY (enrollment_id) REFERENCES uslp.enrollments(enrollment_id)`
- `FOREIGN KEY (exam_id) REFERENCES uslp.calendar_entries(id)`
- `FOREIGN KEY (reviewer) REFERENCES uslp.users(user_id)`
- `PRIMARY KEY (id)`
- `UNIQUE (exam_id, enrollment_id)`

## Assessment and coursework

### teaching_resources

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|id|bigint|yes|always|
|kind|text|yes||
|offering_id|bigint|yes||
|title|character varying(160)|yes||
|instructions|text|yes||
|due_at|timestamp with time zone|no||
|published|boolean|yes||
|version|integer|yes||
|author_id|bigint|yes||
|assessment_id|bigint|no||
|max_marks|integer|no||
|allow_resubmit|boolean|yes||
|allow_late|boolean|yes||
|closed|boolean|yes||
|archived|boolean|yes||

- `CHECK (((kind = 'assignment'::text) = (due_at IS NOT NULL)))`
- `CHECK ((TRIM(BOTH FROM title) <> ''::text))`
- `CHECK ((kind = ANY (ARRAY['assignment'::text, 'material'::text])))`
- `CHECK ((max_marks > 0))`
- `FOREIGN KEY (assessment_id) REFERENCES uslp.assessments(assessment_id)`
- `FOREIGN KEY (author_id) REFERENCES uslp.users(user_id)`
- `FOREIGN KEY (offering_id) REFERENCES uslp.course_offerings(offering_id)`
- `PRIMARY KEY (id)`

### student_submissions

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|id|bigint|yes|always|
|resource_id|bigint|yes||
|enrollment_id|bigint|yes||
|answer|text|yes||
|submitted_at|timestamp with time zone|yes||
|version|integer|yes||
|feedback|text|no||

- `FOREIGN KEY (enrollment_id) REFERENCES uslp.enrollments(enrollment_id)`
- `FOREIGN KEY (resource_id) REFERENCES uslp.teaching_resources(id)`
- `PRIMARY KEY (id)`
- `UNIQUE (resource_id, enrollment_id)`

### coursework_files

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|resource_id|bigint|no||
|submission_id|bigint|no||
|filename|character varying(180)|yes||
|contents|bytea|yes||
|file_id|bigint|yes|always|

- `CHECK (((octet_length(contents) >= 1) AND (octet_length(contents) <= 5242880)))`
- `CHECK ((num_nonnulls(resource_id, submission_id) = 1))`
- `FOREIGN KEY (resource_id) REFERENCES uslp.teaching_resources(id)`
- `FOREIGN KEY (submission_id) REFERENCES uslp.student_submissions(id)`
- `PRIMARY KEY (file_id)`
- `UNIQUE (resource_id)`
- `UNIQUE (submission_id)`

### assessments

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|assessment_id|bigint|yes|always|
|offering_id|bigint|yes||
|title|character varying(160)|yes||
|due_on|date|yes||
|published|boolean|yes||
|created_at|timestamp with time zone|yes||

- `CHECK ((btrim((title)::text) <> ''::text))`
- `FOREIGN KEY (offering_id) REFERENCES uslp.course_offerings(offering_id)`
- `PRIMARY KEY (assessment_id)`
- `UNIQUE (assessment_id, offering_id)`
- `UNIQUE (offering_id, title)`

### grades

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|grade_id|bigint|yes|always|
|assessment_id|bigint|yes||
|enrollment_id|bigint|yes||
|offering_id|bigint|yes||
|mark_percent|numeric(5,2)|yes||
|published|boolean|yes||
|graded_at|timestamp with time zone|yes||
|graded_by|bigint|yes||

- `CHECK (((mark_percent >= (0)::numeric) AND (mark_percent <= (100)::numeric)))`
- `FOREIGN KEY (assessment_id, offering_id) REFERENCES uslp.assessments(assessment_id, offering_id)`
- `FOREIGN KEY (enrollment_id, offering_id) REFERENCES uslp.enrollments(enrollment_id, offering_id)`
- `FOREIGN KEY (graded_by) REFERENCES uslp.users(user_id)`
- `PRIMARY KEY (grade_id)`
- `UNIQUE (assessment_id, enrollment_id)`

### assessment_weights

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|assessment_id|bigint|yes||
|weight|numeric(5,2)|yes||
|changed_by|bigint|yes||

- `CHECK (((weight > (0)::numeric) AND (weight <= (100)::numeric)))`
- `FOREIGN KEY (assessment_id) REFERENCES uslp.assessments(assessment_id)`
- `FOREIGN KEY (changed_by) REFERENCES uslp.users(user_id)`
- `PRIMARY KEY (assessment_id)`

### final_results

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|id|bigint|yes|always|
|enrollment_id|bigint|yes||
|grade|text|yes||
|grade_points|numeric(10,4)|no||
|credits|smallint|yes||
|passed|boolean|yes||
|include_in_gpa|boolean|yes||
|rule_reference|text|yes||
|author|bigint|yes||
|created_at|timestamp with time zone|yes||
|state|text|yes||
|reviewer|bigint|no||
|decision_note|text|no||
|decided_at|timestamp with time zone|no||
|percentage|numeric(5,2)|no||
|division|text|no||
|calculation|jsonb|no||

- `CHECK ((((NOT include_in_gpa) OR (grade_points IS NOT NULL)) AND (((grade = 'S'::text) AND passed AND (percentage IS NULL) AND (NOT include_in_gpa) AND (grade_points IS NULL)) OR ((grade = ANY (ARRAY['A'::text, 'A-'::text, 'B+'::text, 'B'::text, 'B-'::text, 'C+'::text, 'C'::text, 'C-'::text, 'D'::text, 'F'::text])) AND (percentage IS NOT NULL) AND (passed = (percentage >= (40)::numeric)) AND (passed = (grade <> 'F'::text))))))`
- `CHECK (((percentage >= (0)::numeric) AND (percentage <= (100)::numeric)))`
- `CHECK ((author <> reviewer))`
- `CHECK ((credits > 0))`
- `CHECK ((grade_points >= (0)::numeric))`
- `CHECK ((state = ANY (ARRAY['pending'::text, 'approved'::text, 'rejected'::text])))`
- `FOREIGN KEY (author) REFERENCES uslp.users(user_id)`
- `FOREIGN KEY (enrollment_id) REFERENCES uslp.enrollments(enrollment_id)`
- `FOREIGN KEY (reviewer) REFERENCES uslp.users(user_id)`
- `PRIMARY KEY (id)`

### previous_attempts

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|submission_id|bigint|yes||
|version|integer|yes||
|answer|text|yes||
|submitted_at|timestamp with time zone|yes||
|filename|text|no||
|contents|bytea|no||

- `FOREIGN KEY (submission_id) REFERENCES uslp.student_submissions(id)`
- `PRIMARY KEY (submission_id, version)`

### document_history

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|id|bigint|yes|always|
|resource_id|bigint|no||
|submission_id|bigint|no||
|filename|text|yes||
|contents|bytea|yes||
|uploaded_by|bigint|no||
|uploaded_at|timestamp with time zone|yes||
|sha256|text|yes||

- `FOREIGN KEY (uploaded_by) REFERENCES uslp.users(user_id)`
- `PRIMARY KEY (id)`

## Accounts and access

### roles

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|role_id|bigint|yes|always|
|role_name|character varying(50)|yes||
|description|text|yes||

- `CHECK ((btrim((role_name)::text) <> ''::text))`
- `PRIMARY KEY (role_id)`
- `UNIQUE (role_name)`

### permissions

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|permission_id|bigint|yes|always|
|permission_code|character varying(80)|yes||
|description|text|yes||

- `CHECK ((btrim((permission_code)::text) <> ''::text))`
- `PRIMARY KEY (permission_id)`
- `UNIQUE (permission_code)`

### role_permissions

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|role_id|bigint|yes||
|permission_id|bigint|yes||

- `FOREIGN KEY (permission_id) REFERENCES uslp.permissions(permission_id) ON DELETE RESTRICT`
- `FOREIGN KEY (role_id) REFERENCES uslp.roles(role_id) ON DELETE RESTRICT`
- `PRIMARY KEY (role_id, permission_id)`

### users

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|user_id|bigint|yes|always|
|username|character varying(80)|yes||
|password_hash|text|no||
|is_active|boolean|yes||
|failed_login_attempts|integer|yes||
|locked_until|timestamp with time zone|no||
|last_login_at|timestamp with time zone|no||
|created_at|timestamp with time zone|yes||
|updated_at|timestamp with time zone|yes||
|display_name|character varying(160)|no||
|login_epoch|bigint|yes||

- `CHECK ((((username)::text = lower(btrim((username)::text))) AND ((username)::text <> ''::text)))`
- `CHECK (((NOT is_active) OR (password_hash IS NOT NULL)))`
- `CHECK (((password_hash IS NULL) OR (password_hash ~~ '$argon2id$%'::text)))`
- `CHECK ((btrim((display_name)::text) <> ''::text))`
- `CHECK ((failed_login_attempts >= 0))`
- `PRIMARY KEY (user_id)`
- `UNIQUE (username)`

### user_roles

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|user_id|bigint|yes||
|role_id|bigint|yes||

- `FOREIGN KEY (role_id) REFERENCES uslp.roles(role_id) ON DELETE RESTRICT`
- `FOREIGN KEY (user_id) REFERENCES uslp.users(user_id) ON DELETE RESTRICT`
- `PRIMARY KEY (user_id, role_id)`

### student_accounts

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|student_id|bigint|yes||
|user_id|bigint|yes||

- `FOREIGN KEY (student_id) REFERENCES uslp.students(student_number) ON DELETE RESTRICT`
- `FOREIGN KEY (user_id) REFERENCES uslp.users(user_id) ON DELETE RESTRICT`
- `PRIMARY KEY (student_id)`
- `UNIQUE (user_id)`

### account_invitations

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|user_id|bigint|yes||
|token_digest|character varying(64)|yes||
|expires_at|timestamp with time zone|yes||
|issued_by|bigint|yes||

- `FOREIGN KEY (issued_by) REFERENCES uslp.users(user_id)`
- `FOREIGN KEY (user_id) REFERENCES uslp.users(user_id)`
- `PRIMARY KEY (user_id)`
- `UNIQUE (token_digest)`

## Support and communication

### notifications

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|notification_id|bigint|yes|always|
|recipient_user_id|bigint|yes||
|title|character varying(160)|yes||
|message|text|yes||
|created_at|timestamp with time zone|yes||

- `CHECK ((btrim((title)::text) <> ''::text))`
- `CHECK ((btrim(message) <> ''::text))`
- `FOREIGN KEY (recipient_user_id) REFERENCES uslp.users(user_id)`
- `PRIMARY KEY (notification_id)`

### notification_reads

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|notification_id|bigint|yes||
|read_at|timestamp with time zone|yes||

- `FOREIGN KEY (notification_id) REFERENCES uslp.notifications(notification_id) ON DELETE CASCADE`
- `PRIMARY KEY (notification_id)`

### deadline_deliveries

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|resource_id|bigint|yes||
|recipient|bigint|yes||
|due_at|timestamp with time zone|yes||

- `FOREIGN KEY (recipient) REFERENCES uslp.users(user_id)`
- `FOREIGN KEY (resource_id) REFERENCES uslp.teaching_resources(id)`
- `PRIMARY KEY (resource_id, recipient, due_at)`

### reminder_jobs

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|id|bigint|yes|always|
|offering_id|bigint|no||
|author_id|bigint|yes||
|title|text|yes||
|message|text|yes||
|due_at|timestamp with time zone|yes||
|sent_at|timestamp with time zone|no||

- `FOREIGN KEY (author_id) REFERENCES uslp.users(user_id)`
- `FOREIGN KEY (offering_id) REFERENCES uslp.course_offerings(offering_id)`
- `PRIMARY KEY (id)`
- `UNIQUE (author_id, title, due_at, offering_id)`

### advising_notes

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|id|bigint|yes|always|
|enrollment_id|bigint|yes||
|author_id|bigint|yes||
|recommendation|text|yes||
|follow_up|timestamp with time zone|no||
|state|text|yes||
|created_at|timestamp with time zone|yes||

- `CHECK ((state = ANY (ARRAY['open'::text, 'follow_up'::text, 'resolved'::text])))`
- `FOREIGN KEY (author_id) REFERENCES uslp.users(user_id)`
- `FOREIGN KEY (enrollment_id) REFERENCES uslp.enrollments(enrollment_id)`
- `PRIMARY KEY (id)`

### survey_participation

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|survey_id|bigint|yes||
|user_id|bigint|yes||

- `FOREIGN KEY (survey_id) REFERENCES uslp.surveys(id)`
- `FOREIGN KEY (user_id) REFERENCES uslp.users(user_id)`
- `PRIMARY KEY (survey_id, user_id)`

### surveys

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|id|bigint|yes|always|
|offering_id|bigint|no||
|title|text|yes||
|questions|text[]|yes||
|opens_at|timestamp with time zone|yes||
|closes_at|timestamp with time zone|yes||
|minimum_responses|integer|yes||

- `CHECK ((minimum_responses >= 2))`
- `CHECK ((opens_at < closes_at))`
- `FOREIGN KEY (offering_id) REFERENCES uslp.course_offerings(offering_id)`
- `PRIMARY KEY (id)`

### survey_responses

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|survey_id|bigint|yes||
|ratings|integer[]|yes||
|response_id|bigint|yes|always|

- `CHECK (((1 <= ALL (ratings)) AND (5 >= ALL (ratings))))`
- `FOREIGN KEY (survey_id) REFERENCES uslp.surveys(id)`
- `PRIMARY KEY (response_id)`

## Finance and governance

### fee_entries

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|id|bigint|yes|always|
|student_id|bigint|yes||
|semester_id|bigint|yes||
|kind|text|yes||
|amount|numeric(14,2)|yes||
|currency|character varying(3)|yes||
|reference|character varying(100)|yes||
|description|text|yes||
|reverses_id|bigint|no||
|entered_by|bigint|yes||
|recorded_at|timestamp with time zone|yes||

- `CHECK (((currency)::text ~ '^[A-Z]{3}$'::text))`
- `CHECK (((kind = 'reversal'::text) = (reverses_id IS NOT NULL)))`
- `CHECK ((amount > (0)::numeric))`
- `CHECK ((kind = ANY (ARRAY['charge'::text, 'payment'::text, 'reversal'::text])))`
- `FOREIGN KEY (entered_by) REFERENCES uslp.users(user_id)`
- `FOREIGN KEY (reverses_id) REFERENCES uslp.fee_entries(id)`
- `FOREIGN KEY (semester_id) REFERENCES uslp.semesters(semester_id)`
- `FOREIGN KEY (student_id) REFERENCES uslp.students(student_number)`
- `PRIMARY KEY (id)`
- `UNIQUE (reference)`
- `UNIQUE (reverses_id)`

### fee_structures

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|id|bigint|yes|always|
|programme_id|bigint|yes||
|semester_id|bigint|yes||
|category|character varying(120)|yes||
|currency|character varying(3)|yes||
|amount|numeric(14,2)|yes||
|version|integer|yes||

- `CHECK (((currency)::text ~ '^[A-Z]{3}$'::text))`
- `CHECK ((amount > (0)::numeric))`
- `FOREIGN KEY (programme_id) REFERENCES uslp.programmes(programme_id)`
- `FOREIGN KEY (semester_id) REFERENCES uslp.semesters(semester_id)`
- `PRIMARY KEY (id)`

### installments

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|id|bigint|yes|always|
|charge_id|bigint|yes||
|due_on|date|yes||
|amount|numeric(14,2)|yes||
|reference|text|yes||
|recorded_by|bigint|yes||

- `CHECK ((amount > (0)::numeric))`
- `FOREIGN KEY (charge_id) REFERENCES uslp.fee_entries(id)`
- `FOREIGN KEY (recorded_by) REFERENCES uslp.users(user_id)`
- `PRIMARY KEY (id)`
- `UNIQUE (charge_id, due_on)`

### payment_allocations

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|id|bigint|yes|always|
|payment_id|bigint|yes||
|charge_id|bigint|yes||
|amount|numeric(14,2)|yes||
|recorded_by|bigint|yes||
|created_at|timestamp with time zone|yes||

- `CHECK ((amount > (0)::numeric))`
- `FOREIGN KEY (charge_id) REFERENCES uslp.fee_entries(id)`
- `FOREIGN KEY (payment_id) REFERENCES uslp.fee_entries(id)`
- `FOREIGN KEY (recorded_by) REFERENCES uslp.users(user_id)`
- `PRIMARY KEY (id)`
- `UNIQUE (payment_id, charge_id)`

### audit_logs

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|audit_id|bigint|yes|always|
|actor_user_id|bigint|no||
|database_user|text|yes||
|table_name|text|yes||
|record_key|jsonb|yes||
|operation|character varying(6)|yes||
|old_data|jsonb|no||
|new_data|jsonb|no||
|occurred_at|timestamp with time zone|yes||

- `CHECK (((operation)::text = ANY (ARRAY[('INSERT'::character varying)::text, ('UPDATE'::character varying)::text, ('DELETE'::character varying)::text])))`
- `FOREIGN KEY (actor_user_id) REFERENCES uslp.users(user_id) ON DELETE RESTRICT`
- `PRIMARY KEY (audit_id)`

### operation_history

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|id|bigint|yes|always|
|actor|bigint|no||
|operation|text|yes||
|record_key|text|no||
|happened_at|timestamp with time zone|yes||

- `FOREIGN KEY (actor) REFERENCES uslp.users(user_id)`
- `PRIMARY KEY (id)`

### import_previews

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|nonce_hash|text|yes||
|actor|bigint|yes||
|payload_hash|text|yes||
|expires_at|timestamp with time zone|yes||

- `FOREIGN KEY (actor) REFERENCES uslp.users(user_id)`
- `PRIMARY KEY (nonce_hash)`

### coursework_backfills

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|entity_name|text|yes||
|entity_key|bigint|yes||
|field_name|text|yes||
|source_description|text|yes||

- `PRIMARY KEY (entity_name, entity_key, field_name)`

## Curriculum catalogue

### programme_curriculum

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|programme_id|bigint|yes||
|study_year|smallint|yes||
|semester_in_year|smallint|yes||
|position|smallint|yes||
|item_kind|text|yes||
|module_key|character varying(20)|no||
|brochure_title|text|yes||
|source_file|text|yes||
|source_page|smallint|yes||

- `CHECK (("position" > 0))`
- `CHECK (((item_kind = 'module'::text) = (module_key IS NOT NULL)))`
- `CHECK ((item_kind = ANY (ARRAY['module'::text, 'elective_slot'::text])))`
- `CHECK ((semester_in_year = ANY (ARRAY[1, 2])))`
- `CHECK ((source_page > 0))`
- `CHECK ((study_year > 0))`
- `FOREIGN KEY (module_key) REFERENCES uslp_catalogue.module_keys(module_key) ON DELETE RESTRICT`
- `FOREIGN KEY (programme_id) REFERENCES uslp.programmes(programme_id) ON DELETE RESTRICT`
- `PRIMARY KEY (programme_id, study_year, semester_in_year, "position")`
- `UNIQUE (programme_id, study_year, semester_in_year, module_key)`

### module_keys

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|module_key|character varying(20)|yes||
|course_id|bigint|yes||

- `FOREIGN KEY (course_id) REFERENCES uslp.courses(course_id) ON DELETE RESTRICT`
- `PRIMARY KEY (module_key)`
- `UNIQUE (course_id)`

### applied_updates

|Column|PostgreSQL type|Required|Identity|
|---|---|---|---|
|update_name|text|yes||
|applied_at|timestamp with time zone|yes||

- `PRIMARY KEY (update_name)`
