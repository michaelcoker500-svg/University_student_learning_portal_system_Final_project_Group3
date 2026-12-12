-- Installed by backend.upgrade_live in a single transaction.
CREATE TABLE IF NOT EXISTS uslp.drop_requests(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 enrollment_id bigint NOT NULL REFERENCES uslp.enrollments,
 requester bigint NOT NULL REFERENCES uslp.users, reason text NOT NULL,
 state text NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','approved','rejected')),
 created_at timestamptz NOT NULL DEFAULT now(),reviewer bigint REFERENCES uslp.users,decision_note text,decided_at timestamptz,
 CHECK(requester<>reviewer));
CREATE UNIQUE INDEX IF NOT EXISTS pending_drop ON uslp.drop_requests(enrollment_id) WHERE state='pending';
CREATE TABLE IF NOT EXISTS uslp.final_results(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 enrollment_id bigint NOT NULL REFERENCES uslp.enrollments,grade text NOT NULL,
 grade_points numeric(10,4) NOT NULL CHECK(grade_points>=0), credits smallint NOT NULL CHECK(credits>0),
 passed boolean NOT NULL, include_in_gpa boolean NOT NULL, rule_reference text NOT NULL,
 author bigint NOT NULL REFERENCES uslp.users,created_at timestamptz NOT NULL DEFAULT now(),
 state text NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','approved','rejected')),
 reviewer bigint REFERENCES uslp.users,decision_note text,decided_at timestamptz,CHECK(author<>reviewer));
CREATE UNIQUE INDEX IF NOT EXISTS current_final ON uslp.final_results(enrollment_id) WHERE state<>'rejected';
CREATE TABLE IF NOT EXISTS uslp.prerequisites(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,course_id bigint NOT NULL REFERENCES uslp.courses,
 required_course bigint NOT NULL REFERENCES uslp.courses,reference text NOT NULL,
 UNIQUE(course_id,required_course),CHECK(course_id<>required_course));
CREATE TABLE IF NOT EXISTS uslp.exam_clearance(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,exam_id bigint NOT NULL REFERENCES uslp.calendar_entries,
 enrollment_id bigint NOT NULL REFERENCES uslp.enrollments,eligible boolean NOT NULL,reason text NOT NULL,
 reviewer bigint NOT NULL REFERENCES uslp.users,decided_at timestamptz NOT NULL DEFAULT now(),UNIQUE(exam_id,enrollment_id));
CREATE TABLE IF NOT EXISTS uslp.payment_allocations(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,payment_id bigint NOT NULL REFERENCES uslp.fee_entries,
 charge_id bigint NOT NULL REFERENCES uslp.fee_entries, amount numeric(14,2) NOT NULL CHECK(amount>0),
 recorded_by bigint NOT NULL REFERENCES uslp.users,created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(payment_id,charge_id));
CREATE TABLE IF NOT EXISTS uslp.installments(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,charge_id bigint NOT NULL REFERENCES uslp.fee_entries,
 due_on date NOT NULL,amount numeric(14,2) NOT NULL CHECK(amount>0),reference text NOT NULL,
 recorded_by bigint NOT NULL REFERENCES uslp.users,UNIQUE(charge_id,due_on));
CREATE TABLE IF NOT EXISTS uslp.teaching_reviews(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,class_session_id bigint NOT NULL REFERENCES uslp.class_sessions,
 lecturer_id bigint NOT NULL REFERENCES uslp.lecturers,explanation text NOT NULL,
 state text NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','approved','rejected')),
 reviewer bigint REFERENCES uslp.users,decision_note text,decided_at timestamptz,UNIQUE(class_session_id,lecturer_id));
ALTER TABLE uslp.teaching_resources ADD COLUMN IF NOT EXISTS archived boolean NOT NULL DEFAULT false;
CREATE OR REPLACE FUNCTION uslp.validate_progression() RETURNS trigger LANGUAGE plpgsql
SET search_path=pg_catalog,uslp AS $$
BEGIN
 IF TG_OP='UPDATE' AND (NEW.status='withdrawn' OR NEW.offering_id<>OLD.offering_id OR NEW.student_id<>OLD.student_id)
 AND EXISTS(SELECT 1 FROM final_results WHERE enrollment_id=OLD.enrollment_id AND state<>'rejected')
 THEN RAISE EXCEPTION 'Review the final result first' USING ERRCODE='23514'; END IF;
 IF NEW.status='enrolled' AND EXISTS(
 SELECT 1 FROM prerequisites p JOIN course_offerings o ON o.course_id=p.course_id WHERE o.offering_id=NEW.offering_id
 AND NOT EXISTS(SELECT 1 FROM enrollments e JOIN course_offerings prev USING(offering_id)
 JOIN final_results r USING(enrollment_id) WHERE e.student_id=NEW.student_id AND prev.course_id=p.required_course
 AND r.passed AND r.state='approved')) THEN
 RAISE EXCEPTION 'Prerequisite not passed' USING ERRCODE='23514'; END IF;
 RETURN NEW;
END $$;
CREATE OR REPLACE TRIGGER academic_progression BEFORE INSERT OR UPDATE OF student_id,offering_id,status ON uslp.enrollments
 FOR EACH ROW EXECUTE FUNCTION uslp.validate_progression();
CREATE OR REPLACE FUNCTION uslp.reserve_exam_time() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,uslp AS $$
BEGIN
 IF NEW.cancelled THEN RETURN NEW; END IF;
 PERFORM pg_advisory_xact_lock(hashtext('uslp.schedule'));
 IF EXISTS(SELECT 1 FROM calendar_entries x WHERE x.kind='exam' AND x.published AND NOT x.cancelled
 AND x.starts_at<NEW.ends_at AND NEW.starts_at<x.ends_at AND (x.offering_id=NEW.offering_id OR lower(trim(x.venue))=lower(trim(NEW.room))
 OR EXISTS(SELECT 1 FROM teaching_assignments a JOIN teaching_assignments b USING(lecturer_id)
 WHERE a.offering_id=x.offering_id AND b.offering_id=NEW.offering_id)
 OR EXISTS(SELECT 1 FROM enrollments a JOIN enrollments b USING(student_id)
 WHERE a.offering_id=x.offering_id AND b.offering_id=NEW.offering_id AND a.status='enrolled' AND b.status='enrolled')))
 THEN RAISE EXCEPTION 'Exam clash' USING ERRCODE='23P01'; END IF;
 RETURN NEW;
END $$;
CREATE OR REPLACE TRIGGER reserve_exam_time BEFORE INSERT OR UPDATE ON uslp.class_sessions FOR EACH ROW EXECUTE FUNCTION uslp.reserve_exam_time();
DO $install$
DECLARE tab text;
BEGIN
 FOREACH tab IN ARRAY ARRAY['drop_requests','final_results','prerequisites','exam_clearance','payment_allocations','installments','teaching_reviews'] LOOP
 EXECUTE format('CREATE OR REPLACE TRIGGER audit_records AFTER INSERT OR UPDATE OR DELETE ON uslp.%I FOR EACH ROW EXECUTE FUNCTION uslp.audit_change(''id'')',tab);
 END LOOP;
END $install$;
ALTER TABLE uslp.final_results ADD COLUMN IF NOT EXISTS percentage numeric(5,2) CHECK(percentage BETWEEN 0 AND 100),
 ADD COLUMN IF NOT EXISTS division text, ADD COLUMN IF NOT EXISTS calculation jsonb;
ALTER TABLE uslp.final_results ALTER COLUMN grade_points DROP NOT NULL;
CREATE TABLE IF NOT EXISTS uslp.assessment_weights(
 assessment_id bigint PRIMARY KEY REFERENCES uslp.assessments,
 weight numeric(5,2) NOT NULL CHECK(weight>0 AND weight<=100), changed_by bigint NOT NULL REFERENCES uslp.users);
CREATE OR REPLACE TRIGGER audit_weight AFTER INSERT OR UPDATE OR DELETE ON uslp.assessment_weights
FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('assessment_id');

-- Keep the special pass distinct from numeric grades and prevent missing GPA inputs.
DO $policy$
BEGIN
 IF NOT EXISTS (SELECT FROM pg_constraint WHERE conrelid='uslp.final_results'::regclass AND conname='result_inputs') THEN
  ALTER TABLE uslp.final_results ADD CONSTRAINT result_inputs CHECK (
   (NOT include_in_gpa OR grade_points IS NOT NULL) AND
   ((grade='S' AND passed AND percentage IS NULL AND NOT include_in_gpa AND grade_points IS NULL)
    OR (grade IN ('A','A-','B+','B','B-','C+','C','C-','D','F') AND percentage IS NOT NULL
       AND passed=(percentage>=40) AND passed=(grade<>'F'))));
 END IF;
END $policy$;
