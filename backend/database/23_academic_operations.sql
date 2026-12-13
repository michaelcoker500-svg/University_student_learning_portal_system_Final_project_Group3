-- Run via backend.upgrade_live, in its existing transaction.
ALTER TABLE uslp.users ADD COLUMN IF NOT EXISTS login_epoch bigint NOT NULL DEFAULT 0;
CREATE OR REPLACE FUNCTION uslp.bump_login_epoch() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.is_active IS DISTINCT FROM OLD.is_active OR NEW.password_hash IS DISTINCT FROM OLD.password_hash
 THEN NEW.login_epoch := OLD.login_epoch+1; END IF;
 RETURN NEW;
END $$;
CREATE OR REPLACE TRIGGER auth_changed BEFORE UPDATE OF password_hash,is_active ON uslp.users
FOR EACH ROW EXECUTE FUNCTION uslp.bump_login_epoch();
CREATE OR REPLACE FUNCTION uslp.role_epoch() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 IF TG_OP <> 'INSERT' THEN UPDATE uslp.users SET login_epoch=login_epoch+1 WHERE user_id=OLD.user_id; END IF;
 IF TG_OP <> 'DELETE' THEN UPDATE uslp.users SET login_epoch=login_epoch+1 WHERE user_id=NEW.user_id; END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION uslp.role_epoch() FROM PUBLIC;
CREATE OR REPLACE TRIGGER role_changed AFTER INSERT OR DELETE OR UPDATE ON uslp.user_roles
FOR EACH ROW EXECUTE FUNCTION uslp.role_epoch();

CREATE TABLE IF NOT EXISTS uslp.registration_windows(
 offering_id bigint PRIMARY KEY REFERENCES uslp.course_offerings, opens_at timestamptz NOT NULL,
 closes_at timestamptz NOT NULL, capacity int NOT NULL CHECK(capacity>0), CHECK(opens_at<closes_at));
CREATE TABLE IF NOT EXISTS uslp.registration_requests(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, student_id bigint NOT NULL REFERENCES uslp.students,
 offering_id bigint NOT NULL REFERENCES uslp.course_offerings, created_at timestamptz NOT NULL DEFAULT now(),
 state text NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','approved','rejected','cancelled')),
 decided_by bigint REFERENCES uslp.users, decided_at timestamptz, reason text);
CREATE UNIQUE INDEX IF NOT EXISTS pending_registration ON uslp.registration_requests(student_id,offering_id) WHERE state='pending';
CREATE OR REPLACE FUNCTION uslp.enforce_seats() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE seats int;
BEGIN
 IF NEW.status='enrolled' THEN
 SELECT capacity INTO seats FROM uslp.registration_windows WHERE offering_id=NEW.offering_id FOR UPDATE;
 IF FOUND AND (SELECT count(*) FROM uslp.enrollments WHERE offering_id=NEW.offering_id AND status='enrolled'
 AND enrollment_id IS DISTINCT FROM NEW.enrollment_id)>=seats THEN
 RAISE EXCEPTION 'Class is full' USING ERRCODE='23514'; END IF;
 END IF;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION uslp.enforce_seats() FROM PUBLIC;
CREATE OR REPLACE TRIGGER limit_seats BEFORE INSERT OR UPDATE OF status,offering_id ON uslp.enrollments
FOR EACH ROW EXECUTE FUNCTION uslp.enforce_seats();

CREATE TABLE IF NOT EXISTS uslp.calendar_entries(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, semester_id bigint NOT NULL REFERENCES uslp.semesters,
 offering_id bigint REFERENCES uslp.course_offerings, kind text NOT NULL CHECK(kind IN ('exam','holiday','deadline','event')),
 title text NOT NULL, starts_at timestamptz NOT NULL, ends_at timestamptz NOT NULL, venue text NOT NULL,
 published boolean NOT NULL DEFAULT false, cancelled boolean NOT NULL DEFAULT false,
 author_id bigint NOT NULL REFERENCES uslp.users, version int NOT NULL DEFAULT 1,
 CHECK(ends_at>starts_at),CHECK(kind<>'exam' OR (offering_id IS NOT NULL AND btrim(venue)<>'')));
CREATE TABLE IF NOT EXISTS uslp.teaching_log(
 class_session_id bigint REFERENCES uslp.class_sessions, lecturer_id bigint REFERENCES uslp.lecturers,
 arrived_at timestamptz NOT NULL DEFAULT clock_timestamp(), departed_at timestamptz, explanation text,
 PRIMARY KEY(class_session_id,lecturer_id));
ALTER TABLE uslp.qr_windows ADD COLUMN IF NOT EXISTS phone_required boolean NOT NULL DEFAULT false;
CREATE TABLE IF NOT EXISTS uslp.phone_codes(
 user_id bigint REFERENCES uslp.users, class_session_id bigint REFERENCES uslp.qr_windows,
 token_hash text NOT NULL, code_hash text UNIQUE NOT NULL, expires_at timestamptz NOT NULL,
 used_at timestamptz, PRIMARY KEY(user_id,class_session_id));
CREATE TABLE IF NOT EXISTS uslp.reminder_jobs(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, offering_id bigint REFERENCES uslp.course_offerings,
 author_id bigint NOT NULL REFERENCES uslp.users,title text NOT NULL,message text NOT NULL,
 due_at timestamptz NOT NULL, sent_at timestamptz, UNIQUE(author_id,title,due_at,offering_id));
CREATE TABLE IF NOT EXISTS uslp.operation_history(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, actor bigint REFERENCES uslp.users,
 operation text NOT NULL, record_key text, happened_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS uslp.document_history(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,resource_id bigint,submission_id bigint,
 filename text NOT NULL, contents bytea NOT NULL, uploaded_by bigint REFERENCES uslp.users,
 uploaded_at timestamptz NOT NULL DEFAULT now(), sha256 text NOT NULL);
ALTER TABLE uslp.teaching_resources ADD COLUMN IF NOT EXISTS assessment_id bigint REFERENCES uslp.assessments,
 ADD COLUMN IF NOT EXISTS max_marks int CHECK(max_marks>0),
 ADD COLUMN IF NOT EXISTS allow_resubmit boolean NOT NULL DEFAULT false,
 ADD COLUMN IF NOT EXISTS allow_late boolean NOT NULL DEFAULT false,
 ADD COLUMN IF NOT EXISTS closed boolean NOT NULL DEFAULT false;
CREATE UNIQUE INDEX IF NOT EXISTS one_resource_per_assessment ON uslp.teaching_resources(assessment_id);
CREATE TABLE IF NOT EXISTS uslp.previous_attempts(
 submission_id bigint REFERENCES uslp.student_submissions,version int,answer text NOT NULL,
 submitted_at timestamptz NOT NULL,filename text,contents bytea,PRIMARY KEY(submission_id,version));
CREATE TABLE IF NOT EXISTS uslp.deadline_deliveries(
 resource_id bigint REFERENCES uslp.teaching_resources,recipient bigint REFERENCES uslp.users,
 due_at timestamptz,PRIMARY KEY(resource_id,recipient,due_at));
CREATE TABLE IF NOT EXISTS uslp.advising_notes(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,enrollment_id bigint NOT NULL REFERENCES uslp.enrollments,
 author_id bigint NOT NULL REFERENCES uslp.users,recommendation text NOT NULL,
 follow_up timestamptz,state text NOT NULL CHECK(state IN ('open','follow_up','resolved')),created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS uslp.surveys(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,offering_id bigint REFERENCES uslp.course_offerings,
 title text NOT NULL,questions text[] NOT NULL,opens_at timestamptz NOT NULL,closes_at timestamptz NOT NULL,
 minimum_responses int NOT NULL CHECK(minimum_responses>=2),CHECK(opens_at<closes_at));
CREATE TABLE IF NOT EXISTS uslp.survey_participation(
 survey_id bigint REFERENCES uslp.surveys,user_id bigint REFERENCES uslp.users,PRIMARY KEY(survey_id,user_id));
CREATE TABLE IF NOT EXISTS uslp.survey_responses(
 survey_id bigint REFERENCES uslp.surveys,ratings int[] NOT NULL CHECK(1<=ALL(ratings) AND 5>=ALL(ratings)));
CREATE TABLE IF NOT EXISTS uslp.import_previews(
 nonce_hash text PRIMARY KEY, actor bigint NOT NULL REFERENCES uslp.users,
 payload_hash text NOT NULL,expires_at timestamptz NOT NULL);
-- Only the linked student receives these alerts. Do not include balances or private notes.
CREATE OR REPLACE FUNCTION uslp.private_activity_notice() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE target_student bigint; subject text; body text;
BEGIN
 IF TG_TABLE_NAME='fee_entries' THEN
    target_student:=NEW.student_id; subject:='Finance update';
    body:='A '||NEW.kind||' was recorded. Check your fee statement.';
 ELSE
    IF TG_OP='UPDATE' AND NEW.status IS NOT DISTINCT FROM OLD.status THEN RETURN NEW; END IF;
    SELECT student_id INTO target_student FROM uslp.enrollments WHERE enrollment_id=NEW.enrollment_id;
    subject:='Attendance update';
    body:='Class '||NEW.class_session_id||' was marked '||NEW.status||'. Check attendance history.';
 END IF;
 INSERT INTO uslp.notifications(recipient_user_id,title,message)
 SELECT a.user_id,subject,body FROM uslp.student_accounts a JOIN uslp.users u USING(user_id)
 WHERE a.student_id=target_student AND u.is_active;
 RETURN NEW;
END $$;
CREATE OR REPLACE TRIGGER personal_fee_notice AFTER INSERT ON uslp.fee_entries FOR EACH ROW EXECUTE FUNCTION uslp.private_activity_notice();
CREATE OR REPLACE TRIGGER personal_mark_notice AFTER INSERT OR UPDATE OF status ON uslp.attendance FOR EACH ROW EXECUTE FUNCTION uslp.private_activity_notice();
