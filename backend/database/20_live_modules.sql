-- Run through python -m backend.upgrade_live on the database host.
CREATE TABLE IF NOT EXISTS uslp.teaching_resources (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kind text NOT NULL CHECK(kind IN ('assignment','material')),
    offering_id bigint NOT NULL REFERENCES uslp.course_offerings,
    title varchar(160) NOT NULL CHECK(trim(title)<>''),
    instructions text NOT NULL,
    due_at timestamptz,
    published boolean NOT NULL DEFAULT false,
    version integer NOT NULL DEFAULT 1,
    author_id bigint NOT NULL REFERENCES uslp.users,
    CHECK ((kind='assignment')=(due_at IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS uslp.student_submissions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    resource_id bigint NOT NULL REFERENCES uslp.teaching_resources,
    enrollment_id bigint NOT NULL REFERENCES uslp.enrollments,
    answer text NOT NULL,
    submitted_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1,
    UNIQUE(resource_id,enrollment_id)
);
CREATE TABLE IF NOT EXISTS uslp.coursework_files (
    resource_id bigint UNIQUE REFERENCES uslp.teaching_resources,
    submission_id bigint UNIQUE REFERENCES uslp.student_submissions,
    filename varchar(180) NOT NULL,
    contents bytea NOT NULL CHECK(octet_length(contents) BETWEEN 1 AND 5242880),
    CHECK(num_nonnulls(resource_id,submission_id)=1)
);
CREATE TABLE IF NOT EXISTS uslp.fee_entries (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id bigint NOT NULL REFERENCES uslp.students(student_number),
    semester_id bigint NOT NULL REFERENCES uslp.semesters,
    kind text NOT NULL CHECK(kind IN ('charge','payment','reversal')),
    amount numeric(14,2) NOT NULL CHECK(amount>0),
    currency varchar(3) NOT NULL CHECK(currency ~ '^[A-Z]{3}$'),
    reference varchar(100) NOT NULL UNIQUE,
    description text NOT NULL,
    reverses_id bigint UNIQUE REFERENCES uslp.fee_entries,
    entered_by bigint NOT NULL REFERENCES uslp.users,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK((kind='reversal')=(reverses_id IS NOT NULL))
);
INSERT INTO uslp.permissions(permission_code,description)
VALUES ('finance.manage','Record, review and reverse student fee entries')
ON CONFLICT(permission_code) DO NOTHING;
DO $audit$
DECLARE tab text;
BEGIN
  FOREACH tab IN ARRAY ARRAY['teaching_resources','student_submissions','fee_entries'] LOOP
    IF NOT EXISTS(SELECT 1 FROM pg_trigger WHERE tgrelid=format('uslp.%I',tab)::regclass AND tgname='audit_live_module') THEN
      EXECUTE format('CREATE TRIGGER audit_live_module AFTER INSERT OR UPDATE OR DELETE ON uslp.%I FOR EACH ROW EXECUTE FUNCTION uslp.audit_change(''id'')',tab);
    END IF;
  END LOOP;
END $audit$;
ALTER TABLE uslp.student_submissions ADD COLUMN IF NOT EXISTS feedback text;

ALTER TABLE uslp.class_sessions ADD COLUMN IF NOT EXISTS room varchar(120);
ALTER TABLE uslp.class_sessions ADD COLUMN IF NOT EXISTS schedule_version integer NOT NULL DEFAULT 1;
ALTER TABLE uslp.class_sessions ADD COLUMN IF NOT EXISTS cancelled boolean NOT NULL DEFAULT false;
CREATE OR REPLACE FUNCTION uslp.check_schedule_change() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog,uslp AS $$
DECLARE room_edit boolean := false;
BEGIN
    IF TG_OP='UPDATE' THEN
        room_edit := NEW.room IS DISTINCT FROM OLD.room AND
            (to_jsonb(NEW) - 'room' - 'updated_at') = (to_jsonb(OLD) - 'room' - 'updated_at');
        IF OLD.cancelled OR (NOT room_edit AND (EXISTS(SELECT 1 FROM uslp.qr_windows WHERE class_session_id=OLD.class_session_id)
           OR EXISTS(SELECT 1 FROM uslp.attendance WHERE class_session_id=OLD.class_session_id))) THEN
            RAISE EXCEPTION 'A cancelled class or class with attendance history cannot be rescheduled' USING ERRCODE='23514';
        END IF;
        NEW.schedule_version=OLD.schedule_version+1;
    END IF;
    IF NEW.cancelled THEN RETURN NEW; END IF;
    PERFORM pg_advisory_xact_lock(hashtext('uslp.schedule'));
    IF EXISTS(SELECT 1 FROM uslp.class_sessions s WHERE NOT s.cancelled
        AND s.class_session_id<>NEW.class_session_id AND s.starts_at<NEW.ends_at AND NEW.starts_at<s.ends_at
        AND ((NOT room_edit AND s.offering_id=NEW.offering_id) OR
             (NEW.room IS NOT NULL AND lower(trim(NEW.room))=lower(trim(s.room))) OR
             (NOT room_edit AND EXISTS(SELECT 1 FROM uslp.teaching_assignments a JOIN uslp.teaching_assignments b USING(lecturer_id)
                    WHERE a.offering_id=NEW.offering_id AND b.offering_id=s.offering_id)))) THEN
        RAISE EXCEPTION 'Class overlaps the offering, lecturer or room schedule' USING ERRCODE='23P01';
    END IF;
    RETURN NEW;
END $$;
DO $install$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM pg_trigger WHERE tgrelid='uslp.class_sessions'::regclass AND tgname='schedule_change') THEN
        CREATE TRIGGER schedule_change BEFORE INSERT OR UPDATE ON uslp.class_sessions FOR EACH ROW EXECUTE FUNCTION uslp.check_schedule_change();
    END IF;
END $install$;
CREATE TABLE IF NOT EXISTS uslp.account_invitations (
    user_id bigint PRIMARY KEY REFERENCES uslp.users,
    token_digest varchar(64) NOT NULL UNIQUE,
    expires_at timestamptz NOT NULL,
    issued_by bigint NOT NULL REFERENCES uslp.users
);
CREATE TABLE IF NOT EXISTS uslp.fee_structures (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    programme_id bigint NOT NULL REFERENCES uslp.programmes,
    semester_id bigint NOT NULL REFERENCES uslp.semesters,
    category varchar(120) NOT NULL,
    currency varchar(3) NOT NULL CHECK(currency ~ '^[A-Z]{3}$'),
    amount numeric(14,2) NOT NULL CHECK(amount>0),
    version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX IF NOT EXISTS fee_structure_period ON uslp.fee_structures(programme_id,semester_id,lower(trim(category)),currency);
DO $audit$
BEGIN
 IF NOT EXISTS(SELECT 1 FROM pg_trigger WHERE tgrelid='uslp.fee_structures'::regclass AND tgname='audit_live_module') THEN
    CREATE TRIGGER audit_live_module AFTER INSERT OR UPDATE ON uslp.fee_structures FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('id');
 END IF;
END $audit$;
