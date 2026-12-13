-- Consolidated schema from upgraded Group Three R24. Empty exam database only.
BEGIN;
DO $$ BEGIN IF current_database() <> 'uslp_group3_exam' THEN
 RAISE EXCEPTION 'Select the separate uslp_group3_exam database'; END IF; END $$;
--
-- PostgreSQL database dump
--

-- Dumped from database version 16.2
-- Dumped by pg_dump version 16.2

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: uslp; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA uslp;


--
-- Name: uslp_catalogue; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA uslp_catalogue;


--
-- Name: uslp_portal; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA uslp_portal;


--
-- Name: audit_change(); Type: FUNCTION; Schema: uslp; Owner: -
--

CREATE FUNCTION uslp.audit_change() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog', 'uslp'
    AS $$
DECLARE before_row JSONB; after_row JSONB; key_row JSONB; key_name TEXT;
        key_values JSONB := '{}'::jsonb; actor_text TEXT;
BEGIN
    IF TG_OP <> 'INSERT' THEN before_row := to_jsonb(OLD) - 'password_hash'; END IF;
    IF TG_OP <> 'DELETE' THEN after_row := to_jsonb(NEW) - 'password_hash'; END IF;
    key_row := coalesce(after_row, before_row);
    FOREACH key_name IN ARRAY TG_ARGV LOOP
        key_values := key_values || jsonb_build_object(key_name, key_row -> key_name);
    END LOOP;
    actor_text := nullif(current_setting('uslp.actor_user_id', TRUE), '');
    INSERT INTO uslp.audit_logs(actor_user_id, table_name, record_key, operation, old_data, new_data)
    VALUES (actor_text::bigint, TG_TABLE_NAME, key_values, TG_OP, before_row, after_row);
    RETURN NULL; -- Return value is ignored by AFTER triggers.
END;
$$;


--
-- Name: bump_enrollment_revision(); Type: FUNCTION; Schema: uslp; Owner: -
--

CREATE FUNCTION uslp.bump_enrollment_revision() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog'
    AS $$
BEGIN
    NEW.revision := OLD.revision + 1;
    RETURN NEW;
END;
$$;


--
-- Name: bump_login_epoch(); Type: FUNCTION; Schema: uslp; Owner: -
--

CREATE FUNCTION uslp.bump_login_epoch() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
 IF NEW.is_active IS DISTINCT FROM OLD.is_active OR NEW.password_hash IS DISTINCT FROM OLD.password_hash
 THEN NEW.login_epoch := OLD.login_epoch+1; END IF;
 RETURN NEW;
END $$;


--
-- Name: check_roster_profile(); Type: FUNCTION; Schema: uslp; Owner: -
--

CREATE FUNCTION uslp.check_roster_profile() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog', 'uslp'
    AS $$
BEGIN
 IF EXISTS (SELECT 1 FROM uslp.students s LEFT JOIN uslp.student_profile_details p
      ON p.student_id=s.student_number WHERE s.student_number=NEW.student_number AND
      (p.student_id IS NULL OR ROW(s.first_name,s.last_name,s.email,s.phone_number,s.study_level,s.admitted_on)
       IS DISTINCT FROM ROW(p.first_name,p.last_name,p.email,p.phone_number,p.study_level,p.admitted_on))) THEN
     RAISE EXCEPTION 'A matching, complete student profile is required at commit.' USING ERRCODE='23514';
 END IF;
 RETURN NULL;
END $$;


--
-- Name: check_schedule_change(); Type: FUNCTION; Schema: uslp; Owner: -
--

CREATE FUNCTION uslp.check_schedule_change() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog', 'uslp'
    AS $$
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


--
-- Name: correct_attendance(bigint, text, bigint, text); Type: PROCEDURE; Schema: uslp; Owner: -
--

CREATE PROCEDURE uslp.correct_attendance(IN p_attendance_id bigint, IN p_status text, IN p_recorded_by bigint, IN p_reason text)
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog', 'uslp'
    AS $$
BEGIN
    IF coalesce(btrim(p_reason), '') = '' THEN
        RAISE EXCEPTION 'A correction requires a reason' USING ERRCODE = '23514';
    END IF;
    UPDATE uslp.attendance SET status = p_status, recorded_by = p_recorded_by,
           correction_reason = p_reason WHERE attendance_id = p_attendance_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Attendance record does not exist' USING ERRCODE = 'P0002';
    END IF;
END;
$$;


--
-- Name: enforce_seats(); Type: FUNCTION; Schema: uslp; Owner: -
--

CREATE FUNCTION uslp.enforce_seats() RETURNS trigger
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path TO 'pg_catalog'
    AS $$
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


--
-- Name: enroll_student(bigint, bigint); Type: FUNCTION; Schema: uslp; Owner: -
--

CREATE FUNCTION uslp.enroll_student(p_student_id bigint, p_offering_id bigint) RETURNS bigint
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog', 'uslp'
    AS $$
DECLARE new_id BIGINT;
BEGIN
    INSERT INTO uslp.enrollments(student_id, offering_id)
    VALUES (p_student_id, p_offering_id) RETURNING enrollment_id INTO new_id;
    RETURN new_id;
END;
$$;


--
-- Name: private_activity_notice(); Type: FUNCTION; Schema: uslp; Owner: -
--

CREATE FUNCTION uslp.private_activity_notice() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog'
    AS $$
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


--
-- Name: protect_academic_session_dates(); Type: FUNCTION; Schema: uslp; Owner: -
--

CREATE FUNCTION uslp.protect_academic_session_dates() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog', 'uslp'
    AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM uslp.semesters WHERE academic_session_id = OLD.academic_session_id
               AND (starts_on < NEW.starts_on OR ends_on > NEW.ends_on)) THEN
        RAISE EXCEPTION 'Academic session dates would exclude an existing semester' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;


--
-- Name: protect_offering_identity(); Type: FUNCTION; Schema: uslp; Owner: -
--

CREATE FUNCTION uslp.protect_offering_identity() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog', 'uslp'
    AS $$
BEGIN
    IF NEW.course_id IS DISTINCT FROM OLD.course_id OR NEW.semester_id IS DISTINCT FROM OLD.semester_id THEN
        RAISE EXCEPTION 'Create a new offering instead of changing its course or semester' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;


--
-- Name: record_attendance(bigint, bigint, text, bigint); Type: PROCEDURE; Schema: uslp; Owner: -
--

CREATE PROCEDURE uslp.record_attendance(IN p_enrollment_id bigint, IN p_class_session_id bigint, IN p_status text, IN p_recorded_by bigint)
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog', 'uslp'
    AS $$
BEGIN
    INSERT INTO uslp.attendance(enrollment_id, class_session_id, status, recorded_by)
    VALUES (p_enrollment_id, p_class_session_id, p_status, p_recorded_by);
END;
$$;


--
-- Name: refresh_roster_from_profile(); Type: FUNCTION; Schema: uslp; Owner: -
--

CREATE FUNCTION uslp.refresh_roster_from_profile() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog', 'uslp'
    AS $$
BEGIN
 UPDATE uslp.students s SET (first_name,last_name,email,phone_number,study_level,admitted_on)=
   (NEW.first_name,NEW.last_name,NEW.email,NEW.phone_number,NEW.study_level,NEW.admitted_on)
 WHERE s.student_number=NEW.student_id AND
       ROW(s.first_name,s.last_name,s.email,s.phone_number,s.study_level,s.admitted_on) IS DISTINCT FROM
       ROW(NEW.first_name,NEW.last_name,NEW.email,NEW.phone_number,NEW.study_level,NEW.admitted_on);
 RETURN NULL;
END $$;


--
-- Name: reserve_exam_time(); Type: FUNCTION; Schema: uslp; Owner: -
--

CREATE FUNCTION uslp.reserve_exam_time() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog', 'uslp'
    AS $$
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


--
-- Name: role_epoch(); Type: FUNCTION; Schema: uslp; Owner: -
--

CREATE FUNCTION uslp.role_epoch() RETURNS trigger
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path TO 'pg_catalog'
    AS $$
BEGIN
 IF TG_OP <> 'INSERT' THEN UPDATE uslp.users SET login_epoch=login_epoch+1 WHERE user_id=OLD.user_id; END IF;
 IF TG_OP <> 'DELETE' THEN UPDATE uslp.users SET login_epoch=login_epoch+1 WHERE user_id=NEW.user_id; END IF;
 RETURN NULL;
END $$;


--
-- Name: set_updated_at(); Type: FUNCTION; Schema: uslp; Owner: -
--

CREATE FUNCTION uslp.set_updated_at() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog', 'uslp'
    AS $$
BEGIN
    NEW.updated_at := clock_timestamp();
    RETURN NEW;
END;
$$;


--
-- Name: validate_attendance(); Type: FUNCTION; Schema: uslp; Owner: -
--

CREATE FUNCTION uslp.validate_attendance() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog', 'uslp'
    AS $$
DECLARE enrolled_offering BIGINT; class_offering BIGINT; enrollment_status TEXT;
        registration_date DATE; class_start TIMESTAMPTZ;
BEGIN
    SELECT offering_id, status, enrolled_on INTO enrolled_offering, enrollment_status, registration_date
    FROM uslp.enrollments WHERE enrollment_id = NEW.enrollment_id FOR SHARE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Enrollment does not exist' USING ERRCODE = '23503';
    END IF;
    SELECT offering_id, starts_at INTO class_offering, class_start
    FROM uslp.class_sessions WHERE class_session_id = NEW.class_session_id FOR SHARE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Class session does not exist' USING ERRCODE = '23503';
    END IF;
    IF enrolled_offering <> class_offering THEN
        RAISE EXCEPTION 'Attendance class and enrollment belong to different offerings' USING ERRCODE = '23514';
    END IF;
    IF (class_start AT TIME ZONE 'UTC')::date < registration_date THEN
        RAISE EXCEPTION 'Attendance cannot predate enrollment' USING ERRCODE = '23514';
    END IF;
    IF TG_OP = 'INSERT' AND enrollment_status <> 'enrolled' THEN
        RAISE EXCEPTION 'New attendance needs a current enrollment' USING ERRCODE = '23514';
    END IF;
    IF TG_OP = 'UPDATE' THEN
        IF NEW.enrollment_id IS DISTINCT FROM OLD.enrollment_id
           OR NEW.class_session_id IS DISTINCT FROM OLD.class_session_id THEN
            RAISE EXCEPTION 'Attendance cannot be reassigned to a different student or class' USING ERRCODE = '23514';
        END IF;
        IF NEW.status IS DISTINCT FROM OLD.status AND coalesce(btrim(NEW.correction_reason), '') = '' THEN
            RAISE EXCEPTION 'An attendance correction requires a reason' USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;


--
-- Name: validate_class_session(); Type: FUNCTION; Schema: uslp; Owner: -
--

CREATE FUNCTION uslp.validate_class_session() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog', 'uslp'
    AS $$
DECLARE term_start DATE; term_end DATE;
BEGIN
    IF TG_OP = 'UPDATE' THEN
        IF NEW.offering_id IS DISTINCT FROM OLD.offering_id THEN
            RAISE EXCEPTION 'A class cannot be moved to a different offering' USING ERRCODE = '23514';
        END IF;
        IF NEW.starts_at IS DISTINCT FROM OLD.starts_at AND EXISTS (
            SELECT 1 FROM uslp.attendance WHERE class_session_id = OLD.class_session_id
        ) THEN
            RAISE EXCEPTION 'A class with attendance cannot have its start time rewritten' USING ERRCODE = '23514';
        END IF;
    END IF;
    SELECT s.starts_on, s.ends_on INTO term_start, term_end
    FROM uslp.semesters s JOIN uslp.course_offerings o ON o.semester_id = s.semester_id
    WHERE o.offering_id = NEW.offering_id FOR SHARE OF s, o;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Course offering does not exist' USING ERRCODE = '23503';
    END IF;
    IF (NEW.starts_at AT TIME ZONE 'UTC')::date < term_start
       OR (NEW.ends_at AT TIME ZONE 'UTC')::date > term_end THEN
        RAISE EXCEPTION 'Class must lie within its semester dates' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;


--
-- Name: validate_enrollment(); Type: FUNCTION; Schema: uslp; Owner: -
--

CREATE FUNCTION uslp.validate_enrollment() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog', 'uslp'
    AS $$
DECLARE student_status TEXT; accepts_enrollment BOOLEAN;
BEGIN
    IF TG_OP = 'UPDATE' THEN
        IF NEW.student_id IS DISTINCT FROM OLD.student_id
           OR NEW.offering_id IS DISTINCT FROM OLD.offering_id
           OR NEW.enrolled_on IS DISTINCT FROM OLD.enrolled_on THEN
            RAISE EXCEPTION 'Enrollment identity and registration date cannot be rewritten' USING ERRCODE = '23514';
        END IF;
        IF NEW.status = OLD.status OR NEW.status <> 'enrolled' THEN
            RETURN NEW;
        END IF;
    END IF;
    IF NEW.status = 'enrolled' THEN
        SELECT status INTO student_status FROM uslp_portal.students WHERE student_id = NEW.student_id FOR SHARE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Student does not exist' USING ERRCODE = '23503';
        END IF;
        SELECT enrollment_open INTO accepts_enrollment FROM uslp.course_offerings
        WHERE offering_id = NEW.offering_id FOR SHARE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Course offering does not exist' USING ERRCODE = '23503';
        END IF;
        IF student_status <> 'active' OR NOT accepts_enrollment THEN
            RAISE EXCEPTION 'Enrollment needs an active student and an open offering' USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;


--
-- Name: validate_progression(); Type: FUNCTION; Schema: uslp; Owner: -
--

CREATE FUNCTION uslp.validate_progression() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog', 'uslp'
    AS $$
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


--
-- Name: validate_semester(); Type: FUNCTION; Schema: uslp; Owner: -
--

CREATE FUNCTION uslp.validate_semester() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog', 'uslp'
    AS $$
DECLARE parent_start DATE; parent_end DATE;
BEGIN
    SELECT starts_on, ends_on INTO parent_start, parent_end
    FROM uslp.academic_sessions WHERE academic_session_id = NEW.academic_session_id FOR SHARE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Academic session does not exist' USING ERRCODE = '23503';
    END IF;
    IF NEW.starts_on < parent_start OR NEW.ends_on > parent_end THEN
        RAISE EXCEPTION 'Semester must lie within its academic session' USING ERRCODE = '23514';
    END IF;
    IF TG_OP = 'UPDATE' AND EXISTS (
        SELECT 1 FROM uslp.class_sessions c
        JOIN uslp.course_offerings o ON o.offering_id = c.offering_id
        WHERE o.semester_id = OLD.semester_id
          AND ((c.starts_at AT TIME ZONE 'UTC')::date < NEW.starts_on
            OR (c.ends_at AT TIME ZONE 'UTC')::date > NEW.ends_on)
    ) THEN
        RAISE EXCEPTION 'Semester dates would exclude an existing class' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;


--
-- Name: write_roster_profile(); Type: FUNCTION; Schema: uslp; Owner: -
--

CREATE FUNCTION uslp.write_roster_profile() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog', 'uslp'
    AS $$
DECLARE filled integer := num_nonnulls(NEW.first_name,NEW.last_name,NEW.email,NEW.phone_number,NEW.study_level,NEW.admitted_on);
BEGIN
  IF filled=0 AND TG_OP='INSERT' THEN
    RETURN NULL; -- The existing deferred students_require_profile FK requires a profile before commit.
  END IF;
  IF filled<>6 THEN
    RAISE EXCEPTION 'Supply first name, last name, email, phone number, study level and admission date together.'
      USING ERRCODE='23502';
  END IF;
  -- Avoid nested ON CONFLICT on the same profile when a legacy client updates that profile first.
  IF EXISTS (SELECT 1 FROM uslp.student_profile_details p WHERE p.student_id=NEW.student_number
      AND ROW(p.first_name,p.last_name,p.email,p.phone_number,p.study_level,p.admitted_on)
          IS NOT DISTINCT FROM ROW(NEW.first_name,NEW.last_name,NEW.email,NEW.phone_number,NEW.study_level,NEW.admitted_on)) THEN
    RETURN NULL;
  END IF;
  INSERT INTO uslp.student_profile_details AS p(student_id,first_name,last_name,email,phone_number,study_level,admitted_on)
  VALUES (NEW.student_number,NEW.first_name,NEW.last_name,NEW.email,NEW.phone_number,NEW.study_level,NEW.admitted_on)
  ON CONFLICT(student_id) DO UPDATE SET (first_name,last_name,email,phone_number,study_level,admitted_on)=
     (excluded.first_name,excluded.last_name,excluded.email,excluded.phone_number,excluded.study_level,excluded.admitted_on);
  RETURN NULL;
END $$;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: academic_sessions; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.academic_sessions (
    academic_session_id bigint NOT NULL,
    session_name character varying(60) NOT NULL,
    starts_on date NOT NULL,
    ends_on date NOT NULL,
    CONSTRAINT academic_sessions_date_order CHECK ((ends_on >= starts_on)),
    CONSTRAINT academic_sessions_session_name_check CHECK ((btrim((session_name)::text) <> ''::text))
);


--
-- Name: academic_sessions_academic_session_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.academic_sessions ALTER COLUMN academic_session_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.academic_sessions_academic_session_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: account_invitations; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.account_invitations (
    user_id bigint NOT NULL,
    token_digest character varying(64) NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    issued_by bigint NOT NULL
);


--
-- Name: advising_notes; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.advising_notes (
    id bigint NOT NULL,
    enrollment_id bigint NOT NULL,
    author_id bigint NOT NULL,
    recommendation text NOT NULL,
    follow_up timestamp with time zone,
    state text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT advising_notes_state_check CHECK ((state = ANY (ARRAY['open'::text, 'follow_up'::text, 'resolved'::text])))
);


--
-- Name: advising_notes_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.advising_notes ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.advising_notes_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: assessment_weights; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.assessment_weights (
    assessment_id bigint NOT NULL,
    weight numeric(5,2) NOT NULL,
    changed_by bigint NOT NULL,
    CONSTRAINT assessment_weights_weight_check CHECK (((weight > (0)::numeric) AND (weight <= (100)::numeric)))
);


--
-- Name: assessments; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.assessments (
    assessment_id bigint NOT NULL,
    offering_id bigint NOT NULL,
    title character varying(160) NOT NULL,
    due_on date NOT NULL,
    published boolean DEFAULT false NOT NULL,
    created_at timestamp with time zone DEFAULT clock_timestamp() NOT NULL,
    CONSTRAINT assessments_title_check CHECK ((btrim((title)::text) <> ''::text))
);


--
-- Name: assessments_assessment_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.assessments ALTER COLUMN assessment_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.assessments_assessment_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: attendance; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.attendance (
    attendance_id bigint NOT NULL,
    enrollment_id bigint NOT NULL,
    class_session_id bigint NOT NULL,
    status character varying(10) NOT NULL,
    recorded_by bigint NOT NULL,
    correction_reason text,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT attendance_status_check CHECK (((status)::text = ANY (ARRAY[('present'::character varying)::text, ('late'::character varying)::text, ('absent'::character varying)::text, ('excused'::character varying)::text])))
);


--
-- Name: attendance_attendance_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.attendance ALTER COLUMN attendance_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.attendance_attendance_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: audit_logs; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.audit_logs (
    audit_id bigint NOT NULL,
    actor_user_id bigint,
    database_user text DEFAULT CURRENT_USER NOT NULL,
    table_name text NOT NULL,
    record_key jsonb NOT NULL,
    operation character varying(6) NOT NULL,
    old_data jsonb,
    new_data jsonb,
    occurred_at timestamp with time zone DEFAULT clock_timestamp() NOT NULL,
    CONSTRAINT audit_logs_operation_check CHECK (((operation)::text = ANY (ARRAY[('INSERT'::character varying)::text, ('UPDATE'::character varying)::text, ('DELETE'::character varying)::text])))
);


--
-- Name: audit_logs_audit_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.audit_logs ALTER COLUMN audit_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.audit_logs_audit_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: calendar_entries; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.calendar_entries (
    id bigint NOT NULL,
    semester_id bigint NOT NULL,
    offering_id bigint,
    kind text NOT NULL,
    title text NOT NULL,
    starts_at timestamp with time zone NOT NULL,
    ends_at timestamp with time zone NOT NULL,
    venue text NOT NULL,
    published boolean DEFAULT false NOT NULL,
    cancelled boolean DEFAULT false NOT NULL,
    author_id bigint NOT NULL,
    version integer DEFAULT 1 NOT NULL,
    CONSTRAINT calendar_entries_check CHECK ((ends_at > starts_at)),
    CONSTRAINT calendar_entries_check1 CHECK (((kind <> 'exam'::text) OR ((offering_id IS NOT NULL) AND (btrim(venue) <> ''::text)))),
    CONSTRAINT calendar_entries_kind_check CHECK ((kind = ANY (ARRAY['exam'::text, 'holiday'::text, 'deadline'::text, 'event'::text])))
);


--
-- Name: calendar_entries_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.calendar_entries ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.calendar_entries_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: class_list_entries; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.class_list_entries (
    class_list_id bigint NOT NULL,
    student_id bigint NOT NULL,
    source_row smallint NOT NULL,
    source_code character varying(40) NOT NULL,
    CONSTRAINT class_list_entries_source_code_check CHECK ((btrim((source_code)::text) <> ''::text)),
    CONSTRAINT class_list_entries_source_row_check CHECK ((source_row > 0))
);


--
-- Name: class_lists; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.class_lists (
    class_list_id bigint NOT NULL,
    programme_id bigint NOT NULL,
    class_label character varying(80) NOT NULL,
    semester_label character varying(80) NOT NULL,
    source_filename text NOT NULL,
    source_sha256 character varying(64) NOT NULL,
    imported_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT class_lists_class_label_check CHECK ((btrim((class_label)::text) <> ''::text)),
    CONSTRAINT class_lists_semester_label_check CHECK ((btrim((semester_label)::text) <> ''::text)),
    CONSTRAINT class_lists_source_filename_check CHECK ((btrim(source_filename) <> ''::text)),
    CONSTRAINT class_lists_source_sha256_check CHECK (((source_sha256)::text ~ '^[0-9a-f]{64}$'::text))
);


--
-- Name: class_lists_class_list_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.class_lists ALTER COLUMN class_list_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.class_lists_class_list_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: class_sessions; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.class_sessions (
    class_session_id bigint NOT NULL,
    offering_id bigint NOT NULL,
    starts_at timestamp with time zone NOT NULL,
    ends_at timestamp with time zone NOT NULL,
    topic character varying(180) NOT NULL,
    room character varying(120),
    schedule_version integer DEFAULT 1 NOT NULL,
    cancelled boolean DEFAULT false NOT NULL,
    CONSTRAINT class_sessions_time_order CHECK ((ends_at > starts_at)),
    CONSTRAINT class_sessions_topic_check CHECK ((btrim((topic)::text) <> ''::text))
);


--
-- Name: class_sessions_class_session_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.class_sessions ALTER COLUMN class_session_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.class_sessions_class_session_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: course_offerings; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.course_offerings (
    offering_id bigint NOT NULL,
    course_id bigint NOT NULL,
    semester_id bigint NOT NULL,
    enrollment_open boolean DEFAULT true NOT NULL
);


--
-- Name: course_offerings_offering_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.course_offerings ALTER COLUMN offering_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.course_offerings_offering_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: courses; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.courses (
    course_id bigint NOT NULL,
    department_id bigint NOT NULL,
    course_code character varying(20) NOT NULL,
    course_title character varying(180) NOT NULL,
    credits smallint NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    total_lessons integer NOT NULL,
    CONSTRAINT courses_code_format CHECK ((((course_code)::text = upper(btrim((course_code)::text))) AND ((course_code)::text <> ''::text))),
    CONSTRAINT courses_course_title_check CHECK ((btrim((course_title)::text) <> ''::text)),
    CONSTRAINT courses_credits_check CHECK ((credits > 0)),
    CONSTRAINT courses_total_lessons_check CHECK (((total_lessons >= 1) AND (total_lessons <= 10000)))
);


--
-- Name: courses_course_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.courses ALTER COLUMN course_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.courses_course_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: coursework_backfills; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.coursework_backfills (
    entity_name text NOT NULL,
    entity_key bigint NOT NULL,
    field_name text NOT NULL,
    source_description text NOT NULL
);


--
-- Name: coursework_files; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.coursework_files (
    resource_id bigint,
    submission_id bigint,
    filename character varying(180) NOT NULL,
    contents bytea NOT NULL,
    CONSTRAINT coursework_files_check CHECK ((num_nonnulls(resource_id, submission_id) = 1)),
    CONSTRAINT coursework_files_contents_check CHECK (((octet_length(contents) >= 1) AND (octet_length(contents) <= 5242880)))
);


--
-- Name: deadline_deliveries; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.deadline_deliveries (
    resource_id bigint NOT NULL,
    recipient bigint NOT NULL,
    due_at timestamp with time zone NOT NULL
);


--
-- Name: departments; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.departments (
    department_id bigint NOT NULL,
    department_code character varying(20) NOT NULL,
    department_name character varying(150) NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    CONSTRAINT departments_code_format CHECK ((((department_code)::text = upper(btrim((department_code)::text))) AND ((department_code)::text <> ''::text))),
    CONSTRAINT departments_department_name_check CHECK ((btrim((department_name)::text) <> ''::text))
);


--
-- Name: departments_department_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.departments ALTER COLUMN department_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.departments_department_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: document_history; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.document_history (
    id bigint NOT NULL,
    resource_id bigint,
    submission_id bigint,
    filename text NOT NULL,
    contents bytea NOT NULL,
    uploaded_by bigint,
    uploaded_at timestamp with time zone DEFAULT now() NOT NULL,
    sha256 text NOT NULL
);


--
-- Name: document_history_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.document_history ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.document_history_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: drop_requests; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.drop_requests (
    id bigint NOT NULL,
    enrollment_id bigint NOT NULL,
    requester bigint NOT NULL,
    reason text NOT NULL,
    state text DEFAULT 'pending'::text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    reviewer bigint,
    decision_note text,
    decided_at timestamp with time zone,
    CONSTRAINT drop_requests_check CHECK ((requester <> reviewer)),
    CONSTRAINT drop_requests_state_check CHECK ((state = ANY (ARRAY['pending'::text, 'approved'::text, 'rejected'::text])))
);


--
-- Name: drop_requests_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.drop_requests ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.drop_requests_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: enrollments; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.enrollments (
    enrollment_id bigint NOT NULL,
    student_id bigint NOT NULL,
    offering_id bigint NOT NULL,
    enrolled_on date DEFAULT CURRENT_DATE NOT NULL,
    status character varying(12) DEFAULT 'enrolled'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    lessons_completed integer DEFAULT 0 NOT NULL,
    revision bigint DEFAULT 1 NOT NULL,
    CONSTRAINT enrollments_lessons_completed_check CHECK ((lessons_completed >= 0)),
    CONSTRAINT enrollments_status_check CHECK (((status)::text = ANY (ARRAY[('enrolled'::character varying)::text, ('withdrawn'::character varying)::text, ('completed'::character varying)::text])))
);


--
-- Name: enrollments_enrollment_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.enrollments ALTER COLUMN enrollment_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.enrollments_enrollment_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: exam_clearance; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.exam_clearance (
    id bigint NOT NULL,
    exam_id bigint NOT NULL,
    enrollment_id bigint NOT NULL,
    eligible boolean NOT NULL,
    reason text NOT NULL,
    reviewer bigint NOT NULL,
    decided_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: exam_clearance_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.exam_clearance ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.exam_clearance_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: fee_entries; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.fee_entries (
    id bigint NOT NULL,
    student_id bigint NOT NULL,
    semester_id bigint NOT NULL,
    kind text NOT NULL,
    amount numeric(14,2) NOT NULL,
    currency character varying(3) NOT NULL,
    reference character varying(100) NOT NULL,
    description text NOT NULL,
    reverses_id bigint,
    entered_by bigint NOT NULL,
    recorded_at timestamp with time zone DEFAULT clock_timestamp() NOT NULL,
    CONSTRAINT fee_entries_amount_check CHECK ((amount > (0)::numeric)),
    CONSTRAINT fee_entries_check CHECK (((kind = 'reversal'::text) = (reverses_id IS NOT NULL))),
    CONSTRAINT fee_entries_currency_check CHECK (((currency)::text ~ '^[A-Z]{3}$'::text)),
    CONSTRAINT fee_entries_kind_check CHECK ((kind = ANY (ARRAY['charge'::text, 'payment'::text, 'reversal'::text])))
);


--
-- Name: fee_entries_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.fee_entries ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.fee_entries_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: fee_structures; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.fee_structures (
    id bigint NOT NULL,
    programme_id bigint NOT NULL,
    semester_id bigint NOT NULL,
    category character varying(120) NOT NULL,
    currency character varying(3) NOT NULL,
    amount numeric(14,2) NOT NULL,
    version integer DEFAULT 1 NOT NULL,
    CONSTRAINT fee_structures_amount_check CHECK ((amount > (0)::numeric)),
    CONSTRAINT fee_structures_currency_check CHECK (((currency)::text ~ '^[A-Z]{3}$'::text))
);


--
-- Name: fee_structures_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.fee_structures ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.fee_structures_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: final_results; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.final_results (
    id bigint NOT NULL,
    enrollment_id bigint NOT NULL,
    grade text NOT NULL,
    grade_points numeric(10,4),
    credits smallint NOT NULL,
    passed boolean NOT NULL,
    include_in_gpa boolean NOT NULL,
    rule_reference text NOT NULL,
    author bigint NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    state text DEFAULT 'pending'::text NOT NULL,
    reviewer bigint,
    decision_note text,
    decided_at timestamp with time zone,
    percentage numeric(5,2),
    division text,
    calculation jsonb,
    CONSTRAINT final_results_check CHECK ((author <> reviewer)),
    CONSTRAINT final_results_credits_check CHECK ((credits > 0)),
    CONSTRAINT final_results_grade_points_check CHECK ((grade_points >= (0)::numeric)),
    CONSTRAINT final_results_percentage_check CHECK (((percentage >= (0)::numeric) AND (percentage <= (100)::numeric))),
    CONSTRAINT final_results_state_check CHECK ((state = ANY (ARRAY['pending'::text, 'approved'::text, 'rejected'::text]))),
    CONSTRAINT result_inputs CHECK ((((NOT include_in_gpa) OR (grade_points IS NOT NULL)) AND (((grade = 'S'::text) AND passed AND (percentage IS NULL) AND (NOT include_in_gpa) AND (grade_points IS NULL)) OR ((grade = ANY (ARRAY['A'::text, 'A-'::text, 'B+'::text, 'B'::text, 'B-'::text, 'C+'::text, 'C'::text, 'C-'::text, 'D'::text, 'F'::text])) AND (percentage IS NOT NULL) AND (passed = (percentage >= (40)::numeric)) AND (passed = (grade <> 'F'::text))))))
);


--
-- Name: final_results_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.final_results ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.final_results_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: grades; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.grades (
    grade_id bigint NOT NULL,
    assessment_id bigint NOT NULL,
    enrollment_id bigint NOT NULL,
    offering_id bigint NOT NULL,
    mark_percent numeric(5,2) NOT NULL,
    published boolean DEFAULT false NOT NULL,
    graded_at timestamp with time zone DEFAULT clock_timestamp() NOT NULL,
    graded_by bigint NOT NULL,
    CONSTRAINT grades_mark_percent_check CHECK (((mark_percent >= (0)::numeric) AND (mark_percent <= (100)::numeric)))
);


--
-- Name: grades_grade_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.grades ALTER COLUMN grade_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.grades_grade_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: import_previews; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.import_previews (
    nonce_hash text NOT NULL,
    actor bigint NOT NULL,
    payload_hash text NOT NULL,
    expires_at timestamp with time zone NOT NULL
);


--
-- Name: installments; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.installments (
    id bigint NOT NULL,
    charge_id bigint NOT NULL,
    due_on date NOT NULL,
    amount numeric(14,2) NOT NULL,
    reference text NOT NULL,
    recorded_by bigint NOT NULL,
    CONSTRAINT installments_amount_check CHECK ((amount > (0)::numeric))
);


--
-- Name: installments_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.installments ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.installments_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: lecturers; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.lecturers (
    lecturer_id bigint NOT NULL,
    staff_number character varying(40) NOT NULL,
    user_id bigint,
    department_id bigint NOT NULL,
    first_name character varying(80) NOT NULL,
    last_name character varying(80) NOT NULL,
    email character varying(254) NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    phone_number character varying(16) NOT NULL,
    gender character varying(30) DEFAULT 'Undisclosed'::character varying NOT NULL,
    CONSTRAINT lecturer_sl_phone CHECK (((phone_number)::text ~ '^[+]232[0-9]{8}$'::text)),
    CONSTRAINT lecturers_email_format CHECK (((email)::text ~ '^[^[:space:]@]+@[^[:space:]@]+[.][^[:space:]@]+$'::text)),
    CONSTRAINT lecturers_first_name_check CHECK ((btrim((first_name)::text) <> ''::text)),
    CONSTRAINT lecturers_gender_check CHECK ((btrim((gender)::text) <> ''::text)),
    CONSTRAINT lecturers_last_name_check CHECK ((btrim((last_name)::text) <> ''::text)),
    CONSTRAINT lecturers_phone_number_format CHECK (((phone_number)::text ~ '^[+][1-9][0-9]{6,14}$'::text)),
    CONSTRAINT lecturers_staff_number_check CHECK ((((staff_number)::text = upper(btrim((staff_number)::text))) AND ((staff_number)::text <> ''::text)))
);


--
-- Name: lecturers_lecturer_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.lecturers ALTER COLUMN lecturer_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.lecturers_lecturer_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: notification_reads; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.notification_reads (
    notification_id bigint NOT NULL,
    read_at timestamp with time zone DEFAULT clock_timestamp() NOT NULL
);


--
-- Name: notifications; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.notifications (
    notification_id bigint NOT NULL,
    recipient_user_id bigint NOT NULL,
    title character varying(160) NOT NULL,
    message text NOT NULL,
    created_at timestamp with time zone DEFAULT clock_timestamp() NOT NULL,
    CONSTRAINT notifications_message_check CHECK ((btrim(message) <> ''::text)),
    CONSTRAINT notifications_title_check CHECK ((btrim((title)::text) <> ''::text))
);


--
-- Name: notifications_notification_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.notifications ALTER COLUMN notification_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.notifications_notification_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: operation_history; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.operation_history (
    id bigint NOT NULL,
    actor bigint,
    operation text NOT NULL,
    record_key text,
    happened_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: operation_history_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.operation_history ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.operation_history_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: payment_allocations; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.payment_allocations (
    id bigint NOT NULL,
    payment_id bigint NOT NULL,
    charge_id bigint NOT NULL,
    amount numeric(14,2) NOT NULL,
    recorded_by bigint NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT payment_allocations_amount_check CHECK ((amount > (0)::numeric))
);


--
-- Name: payment_allocations_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.payment_allocations ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.payment_allocations_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: permissions; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.permissions (
    permission_id bigint NOT NULL,
    permission_code character varying(80) NOT NULL,
    description text NOT NULL,
    CONSTRAINT permissions_permission_code_check CHECK ((btrim((permission_code)::text) <> ''::text))
);


--
-- Name: permissions_permission_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.permissions ALTER COLUMN permission_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.permissions_permission_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: phone_codes; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.phone_codes (
    user_id bigint NOT NULL,
    class_session_id bigint NOT NULL,
    token_hash text NOT NULL,
    code_hash text NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    used_at timestamp with time zone
);


--
-- Name: prerequisites; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.prerequisites (
    id bigint NOT NULL,
    course_id bigint NOT NULL,
    required_course bigint NOT NULL,
    reference text NOT NULL,
    CONSTRAINT prerequisites_check CHECK ((course_id <> required_course))
);


--
-- Name: prerequisites_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.prerequisites ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.prerequisites_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: previous_attempts; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.previous_attempts (
    submission_id bigint NOT NULL,
    version integer NOT NULL,
    answer text NOT NULL,
    submitted_at timestamp with time zone NOT NULL,
    filename text,
    contents bytea
);


--
-- Name: programmes; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.programmes (
    programme_id bigint NOT NULL,
    department_id bigint NOT NULL,
    programme_code character varying(20) NOT NULL,
    programme_name character varying(150) NOT NULL,
    duration_years smallint NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    CONSTRAINT programmes_code_format CHECK ((((programme_code)::text = upper(btrim((programme_code)::text))) AND ((programme_code)::text <> ''::text))),
    CONSTRAINT programmes_duration_years_check CHECK ((duration_years > 0)),
    CONSTRAINT programmes_programme_name_check CHECK ((btrim((programme_name)::text) <> ''::text))
);


--
-- Name: programmes_programme_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.programmes ALTER COLUMN programme_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.programmes_programme_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: qr_checkins; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.qr_checkins (
    attendance_id bigint NOT NULL,
    checked_at timestamp with time zone DEFAULT clock_timestamp() NOT NULL
);


--
-- Name: qr_windows; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.qr_windows (
    class_session_id bigint NOT NULL,
    token_hash text NOT NULL,
    present_until timestamp with time zone NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    closed_at timestamp with time zone,
    phone_required boolean DEFAULT false NOT NULL
);


--
-- Name: registration_requests; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.registration_requests (
    id bigint NOT NULL,
    student_id bigint NOT NULL,
    offering_id bigint NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    state text DEFAULT 'pending'::text NOT NULL,
    decided_by bigint,
    decided_at timestamp with time zone,
    reason text,
    CONSTRAINT registration_requests_state_check CHECK ((state = ANY (ARRAY['pending'::text, 'approved'::text, 'rejected'::text, 'cancelled'::text])))
);


--
-- Name: registration_requests_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.registration_requests ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.registration_requests_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: registration_windows; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.registration_windows (
    offering_id bigint NOT NULL,
    opens_at timestamp with time zone NOT NULL,
    closes_at timestamp with time zone NOT NULL,
    capacity integer NOT NULL,
    CONSTRAINT registration_windows_capacity_check CHECK ((capacity > 0)),
    CONSTRAINT registration_windows_check CHECK ((opens_at < closes_at))
);


--
-- Name: reminder_jobs; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.reminder_jobs (
    id bigint NOT NULL,
    offering_id bigint,
    author_id bigint NOT NULL,
    title text NOT NULL,
    message text NOT NULL,
    due_at timestamp with time zone NOT NULL,
    sent_at timestamp with time zone
);


--
-- Name: reminder_jobs_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.reminder_jobs ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.reminder_jobs_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: role_permissions; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.role_permissions (
    role_id bigint NOT NULL,
    permission_id bigint NOT NULL
);


--
-- Name: roles; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.roles (
    role_id bigint NOT NULL,
    role_name character varying(50) NOT NULL,
    description text NOT NULL,
    CONSTRAINT roles_role_name_check CHECK ((btrim((role_name)::text) <> ''::text))
);


--
-- Name: roles_role_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.roles ALTER COLUMN role_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.roles_role_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: semesters; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.semesters (
    semester_id bigint NOT NULL,
    academic_session_id bigint NOT NULL,
    semester_name character varying(60) NOT NULL,
    starts_on date NOT NULL,
    ends_on date NOT NULL,
    CONSTRAINT semesters_date_order CHECK ((ends_on >= starts_on)),
    CONSTRAINT semesters_semester_name_check CHECK ((btrim((semester_name)::text) <> ''::text))
);


--
-- Name: semesters_semester_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.semesters ALTER COLUMN semester_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.semesters_semester_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: student_accounts; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.student_accounts (
    student_id bigint NOT NULL,
    user_id bigint NOT NULL
);


--
-- Name: student_profile_details; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.student_profile_details (
    student_id bigint NOT NULL,
    first_name character varying(80) NOT NULL,
    last_name character varying(80) NOT NULL,
    email character varying(254) NOT NULL,
    study_level smallint NOT NULL,
    admitted_on date NOT NULL,
    phone_number character varying(16) NOT NULL,
    CONSTRAINT profile_sl_phone CHECK (((phone_number)::text ~ '^[+]232[0-9]{8}$'::text)),
    CONSTRAINT student_profile_details_email_format CHECK (((email)::text ~ '^[^[:space:]@]+@[^[:space:]@]+[.][^[:space:]@]+$'::text)),
    CONSTRAINT student_profile_details_first_name_check CHECK ((btrim((first_name)::text) <> ''::text)),
    CONSTRAINT student_profile_details_last_name_check CHECK ((btrim((last_name)::text) <> ''::text)),
    CONSTRAINT student_profile_details_phone_number_format CHECK (((phone_number)::text ~ '^[+][1-9][0-9]{6,14}$'::text)),
    CONSTRAINT student_profile_details_study_level_check CHECK ((study_level > 0))
);


--
-- Name: student_submissions; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.student_submissions (
    id bigint NOT NULL,
    resource_id bigint NOT NULL,
    enrollment_id bigint NOT NULL,
    answer text NOT NULL,
    submitted_at timestamp with time zone DEFAULT clock_timestamp() NOT NULL,
    version integer DEFAULT 1 NOT NULL,
    feedback text
);


--
-- Name: student_submissions_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.student_submissions ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.student_submissions_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: students; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.students (
    student_number bigint NOT NULL,
    student_id character varying(40) NOT NULL,
    programme_id bigint NOT NULL,
    status character varying(15) DEFAULT 'active'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    gender character varying(30) DEFAULT 'Undisclosed'::character varying NOT NULL,
    first_name character varying(80),
    last_name character varying(80),
    email character varying(254),
    phone_number character varying(16),
    study_level smallint,
    admitted_on date,
    CONSTRAINT students_gender_check CHECK ((btrim((gender)::text) <> ''::text)),
    CONSTRAINT students_status_check CHECK (((status)::text = ANY (ARRAY[('active'::character varying)::text, ('inactive'::character varying)::text, ('suspended'::character varying)::text, ('graduated'::character varying)::text]))),
    CONSTRAINT students_student_number_check CHECK ((btrim((student_id)::text) <> ''::text))
);


--
-- Name: students_student_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.students ALTER COLUMN student_number ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.students_student_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: survey_participation; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.survey_participation (
    survey_id bigint NOT NULL,
    user_id bigint NOT NULL
);


--
-- Name: survey_responses; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.survey_responses (
    survey_id bigint,
    ratings integer[] NOT NULL,
    CONSTRAINT survey_responses_ratings_check CHECK (((1 <= ALL (ratings)) AND (5 >= ALL (ratings))))
);


--
-- Name: surveys; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.surveys (
    id bigint NOT NULL,
    offering_id bigint,
    title text NOT NULL,
    questions text[] NOT NULL,
    opens_at timestamp with time zone NOT NULL,
    closes_at timestamp with time zone NOT NULL,
    minimum_responses integer NOT NULL,
    CONSTRAINT surveys_check CHECK ((opens_at < closes_at)),
    CONSTRAINT surveys_minimum_responses_check CHECK ((minimum_responses >= 2))
);


--
-- Name: surveys_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.surveys ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.surveys_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: teaching_assignments; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.teaching_assignments (
    offering_id bigint NOT NULL,
    lecturer_id bigint NOT NULL
);


--
-- Name: teaching_log; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.teaching_log (
    class_session_id bigint NOT NULL,
    lecturer_id bigint NOT NULL,
    arrived_at timestamp with time zone DEFAULT clock_timestamp() NOT NULL,
    departed_at timestamp with time zone,
    explanation text
);


--
-- Name: teaching_resources; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.teaching_resources (
    id bigint NOT NULL,
    kind text NOT NULL,
    offering_id bigint NOT NULL,
    title character varying(160) NOT NULL,
    instructions text NOT NULL,
    due_at timestamp with time zone,
    published boolean DEFAULT false NOT NULL,
    version integer DEFAULT 1 NOT NULL,
    author_id bigint NOT NULL,
    assessment_id bigint,
    max_marks integer,
    allow_resubmit boolean DEFAULT false NOT NULL,
    allow_late boolean DEFAULT false NOT NULL,
    closed boolean DEFAULT false NOT NULL,
    archived boolean DEFAULT false NOT NULL,
    CONSTRAINT teaching_resources_check CHECK (((kind = 'assignment'::text) = (due_at IS NOT NULL))),
    CONSTRAINT teaching_resources_kind_check CHECK ((kind = ANY (ARRAY['assignment'::text, 'material'::text]))),
    CONSTRAINT teaching_resources_max_marks_check CHECK ((max_marks > 0)),
    CONSTRAINT teaching_resources_title_check CHECK ((TRIM(BOTH FROM title) <> ''::text))
);


--
-- Name: teaching_resources_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.teaching_resources ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.teaching_resources_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: teaching_reviews; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.teaching_reviews (
    id bigint NOT NULL,
    class_session_id bigint NOT NULL,
    lecturer_id bigint NOT NULL,
    explanation text NOT NULL,
    state text DEFAULT 'pending'::text NOT NULL,
    reviewer bigint,
    decision_note text,
    decided_at timestamp with time zone,
    CONSTRAINT teaching_reviews_state_check CHECK ((state = ANY (ARRAY['pending'::text, 'approved'::text, 'rejected'::text])))
);


--
-- Name: teaching_reviews_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.teaching_reviews ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.teaching_reviews_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: user_roles; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.user_roles (
    user_id bigint NOT NULL,
    role_id bigint NOT NULL
);


--
-- Name: users; Type: TABLE; Schema: uslp; Owner: -
--

CREATE TABLE uslp.users (
    user_id bigint NOT NULL,
    username character varying(80) NOT NULL,
    password_hash text,
    is_active boolean DEFAULT false NOT NULL,
    failed_login_attempts integer DEFAULT 0 NOT NULL,
    locked_until timestamp with time zone,
    last_login_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    display_name character varying(160),
    login_epoch bigint DEFAULT 0 NOT NULL,
    CONSTRAINT users_active_requires_hash CHECK (((NOT is_active) OR (password_hash IS NOT NULL))),
    CONSTRAINT users_display_name_check CHECK ((btrim((display_name)::text) <> ''::text)),
    CONSTRAINT users_failed_attempts_nonnegative CHECK ((failed_login_attempts >= 0)),
    CONSTRAINT users_hash_format CHECK (((password_hash IS NULL) OR (password_hash ~~ '$argon2id$%'::text))),
    CONSTRAINT users_username_format CHECK ((((username)::text = lower(btrim((username)::text))) AND ((username)::text <> ''::text)))
);


--
-- Name: users_user_id_seq; Type: SEQUENCE; Schema: uslp; Owner: -
--

ALTER TABLE uslp.users ALTER COLUMN user_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME uslp.users_user_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: v_account_status_display; Type: VIEW; Schema: uslp; Owner: -
--

CREATE VIEW uslp.v_account_status_display WITH (security_invoker='true') AS
 SELECT user_id,
    username,
    COALESCE(display_name, username) AS display_name,
        CASE
            WHEN (password_hash IS NULL) THEN 'Password not set'::text
            ELSE 'Password set'::text
        END AS password_state,
    COALESCE((locked_until)::text, 'No lock expiry'::text) AS locked_until,
    COALESCE((last_login_at)::text, 'No recorded login'::text) AS last_login_at
   FROM uslp.users;


--
-- Name: v_all_lecturers; Type: VIEW; Schema: uslp; Owner: -
--

CREATE VIEW uslp.v_all_lecturers AS
 SELECT l.lecturer_id,
    l.staff_number,
    l.first_name,
    l.last_name,
    concat_ws(' '::text, l.first_name, l.last_name) AS full_name,
    l.email,
    l.phone_number,
    d.department_name,
    l.is_active,
    l.gender
   FROM (uslp.lecturers l
     JOIN uslp.departments d USING (department_id));


--
-- Name: v_student_directory; Type: VIEW; Schema: uslp; Owner: -
--

CREATE VIEW uslp.v_student_directory AS
 SELECT s.student_number AS student_id,
    s.student_id AS student_number,
    x.first_name,
    x.last_name,
    x.email,
    x.study_level,
    s.status,
    p.programme_code,
    p.programme_name,
    d.department_code,
    d.department_name,
    concat_ws(' '::text, s.first_name, s.last_name) AS full_name,
    s.gender,
    x.phone_number,
    x.admitted_on
   FROM (((uslp.students s
     JOIN uslp.programmes p ON ((p.programme_id = s.programme_id)))
     LEFT JOIN uslp.departments d ON ((d.department_id = p.department_id)))
     LEFT JOIN uslp.student_profile_details x ON ((x.student_id = s.student_number)));


--
-- Name: v_all_students; Type: VIEW; Schema: uslp; Owner: -
--

CREATE VIEW uslp.v_all_students AS
 SELECT student_id AS student_number,
    student_number AS student_id,
    full_name,
    gender,
    email,
    phone_number,
    programme_name,
    study_level,
    admitted_on,
    status
   FROM uslp.v_student_directory d;


--
-- Name: v_attendance_display; Type: VIEW; Schema: uslp; Owner: -
--

CREATE VIEW uslp.v_attendance_display WITH (security_invoker='true') AS
 SELECT attendance_id,
    enrollment_id,
    class_session_id,
    status,
    recorded_by,
    COALESCE(NULLIF(btrim(correction_reason), ''::text), 'No correction recorded'::text) AS correction_reason,
    created_at,
    updated_at
   FROM uslp.attendance;


--
-- Name: v_attendance_summary; Type: VIEW; Schema: uslp; Owner: -
--

CREATE VIEW uslp.v_attendance_summary AS
 SELECT e.enrollment_id,
    e.student_id,
    e.offering_id,
    count(a.attendance_id) AS marked_classes,
    count(*) FILTER (WHERE ((a.status)::text = 'present'::text)) AS present_count,
    count(*) FILTER (WHERE ((a.status)::text = 'late'::text)) AS late_count,
    count(*) FILTER (WHERE ((a.status)::text = 'absent'::text)) AS absent_count,
    count(*) FILTER (WHERE ((a.status)::text = 'excused'::text)) AS excused_count,
    round(((100.0 * (count(*) FILTER (WHERE ((a.status)::text = ANY (ARRAY[('present'::character varying)::text, ('late'::character varying)::text]))))::numeric) / (NULLIF(count(*) FILTER (WHERE ((a.status)::text = ANY (ARRAY[('present'::character varying)::text, ('late'::character varying)::text, ('absent'::character varying)::text]))), 0))::numeric), 2) AS attendance_percentage
   FROM (uslp.enrollments e
     LEFT JOIN uslp.attendance a ON ((a.enrollment_id = e.enrollment_id)))
  GROUP BY e.enrollment_id, e.student_id, e.offering_id;


--
-- Name: v_audit_display; Type: VIEW; Schema: uslp; Owner: -
--

CREATE VIEW uslp.v_audit_display WITH (security_invoker='true') AS
 SELECT audit_id,
    COALESCE((actor_user_id)::text, 'Actor not recorded'::text) AS actor_user_id,
    database_user,
    table_name,
    record_key,
    operation,
    COALESCE((old_data)::text, 'No previous row'::text) AS old_data,
    COALESCE((new_data)::text, 'No resulting row'::text) AS new_data,
    occurred_at
   FROM uslp.audit_logs;


--
-- Name: v_class_list; Type: VIEW; Schema: uslp; Owner: -
--

CREATE VIEW uslp.v_class_list AS
 SELECT l.class_list_id,
    e.source_row,
    s.student_id AS student_number,
    concat_ws(' '::text, s.first_name, s.last_name) AS full_name,
    s.gender,
    e.source_code,
    l.class_label,
    l.semester_label,
    p.programme_name,
    l.source_filename,
    l.source_sha256
   FROM (((uslp.class_list_entries e
     JOIN uslp.class_lists l ON ((l.class_list_id = e.class_list_id)))
     JOIN uslp.students s ON ((s.student_number = e.student_id)))
     JOIN uslp.programmes p ON ((p.programme_id = l.programme_id)));


--
-- Name: v_dashboard_audit; Type: VIEW; Schema: uslp; Owner: -
--

CREATE VIEW uslp.v_dashboard_audit AS
 SELECT a.audit_id,
    a.occurred_at,
        CASE
            WHEN (a.actor_user_id IS NULL) THEN 'database'::text
            ELSE 'portal_account'::text
        END AS actor_type,
    COALESCE(u.username, ((a.actor_user_id)::text)::character varying, (a.database_user)::character varying) AS account,
    COALESCE(u.display_name, u.username, ((a.actor_user_id)::text)::character varying, (a.database_user)::character varying) AS account_name,
    a.operation,
    a.table_name,
    a.record_key,
    COALESCE(changes.details, '{}'::jsonb) AS changes
   FROM ((uslp.audit_logs a
     LEFT JOIN uslp.users u ON ((u.user_id = a.actor_user_id)))
     LEFT JOIN LATERAL ( SELECT jsonb_object_agg(k.k,
                CASE
                    WHEN (k.k = ANY (ARRAY['status'::text, 'is_active'::text, 'study_level'::text, 'programme_id'::text, 'department_id'::text, 'offering_id'::text, 'course_id'::text, 'semester_id'::text, 'published'::text, 'lessons_completed'::text, 'read_at'::text, 'due_on'::text, 'enrollment_open'::text, 'role_id'::text])) THEN jsonb_strip_nulls(jsonb_build_object('before', (a.old_data -> k.k), 'after', (a.new_data -> k.k)))
                    ELSE '{"changed": true}'::jsonb
                END) AS details
           FROM jsonb_object_keys((COALESCE(a.old_data, '{}'::jsonb) || COALESCE(a.new_data, '{}'::jsonb))) k(k)
          WHERE ((k.k <> ALL (ARRAY['password'::text, 'password_hash'::text, 'token'::text, 'updated_at'::text])) AND ((a.old_data -> k.k) IS DISTINCT FROM (a.new_data -> k.k)))) changes ON (true));


--
-- Name: v_enrollment_details; Type: VIEW; Schema: uslp; Owner: -
--

CREATE VIEW uslp.v_enrollment_details AS
 SELECT e.enrollment_id,
    e.student_id,
    s.student_id AS student_number,
    concat_ws(' '::text, s.first_name, s.last_name) AS student_name,
    o.offering_id,
    c.course_code,
    c.course_title,
    a.session_name,
    t.semester_name,
    e.enrolled_on,
    e.status
   FROM (((((uslp.enrollments e
     JOIN uslp.students s ON ((s.student_number = e.student_id)))
     JOIN uslp.course_offerings o ON ((o.offering_id = e.offering_id)))
     JOIN uslp.courses c ON ((c.course_id = o.course_id)))
     JOIN uslp.semesters t ON ((t.semester_id = o.semester_id)))
     JOIN uslp.academic_sessions a ON ((a.academic_session_id = t.academic_session_id)));


--
-- Name: v_numbered_student_roster; Type: VIEW; Schema: uslp; Owner: -
--

CREATE VIEW uslp.v_numbered_student_roster AS
 SELECT row_number() OVER (ORDER BY student_number) AS roster_number,
    student_number,
    student_id,
    programme_id,
    status,
    created_at,
    updated_at,
    gender,
    first_name,
    last_name,
    email,
    phone_number,
    study_level,
    admitted_on
   FROM uslp.students s;


--
-- Name: v_portal_activity; Type: VIEW; Schema: uslp; Owner: -
--

CREATE VIEW uslp.v_portal_activity AS
 SELECT audit_id,
    occurred_at,
    actor_user_id,
    table_name,
    operation,
        CASE table_name
            WHEN 'students'::text THEN COALESCE((record_key ->> 'student_number'::text), (record_key ->> 'student_id'::text))
            WHEN 'courses'::text THEN (record_key ->> 'course_id'::text)
            WHEN 'enrollments'::text THEN (record_key ->> 'enrollment_id'::text)
            ELSE NULL::text
        END AS record_id
   FROM uslp.audit_logs
  WHERE (table_name = ANY (ARRAY['students'::text, 'courses'::text, 'enrollments'::text]));


--
-- Name: v_students_ordered; Type: VIEW; Schema: uslp; Owner: -
--

CREATE VIEW uslp.v_students_ordered AS
 SELECT row_number() OVER (ORDER BY student_number) AS student_number,
    student_id,
    programme_id,
    status,
    created_at,
    updated_at,
    gender,
    first_name,
    last_name,
    email,
    phone_number,
    study_level,
    admitted_on
   FROM uslp.students
  ORDER BY (row_number() OVER (ORDER BY student_number));


--
-- Name: v_user_permissions; Type: VIEW; Schema: uslp; Owner: -
--

CREATE VIEW uslp.v_user_permissions AS
 SELECT DISTINCT u.user_id,
    u.username,
    p.permission_code
   FROM (((uslp.users u
     JOIN uslp.user_roles ur ON ((ur.user_id = u.user_id)))
     JOIN uslp.role_permissions rp ON ((rp.role_id = ur.role_id)))
     JOIN uslp.permissions p ON ((p.permission_id = rp.permission_id)))
  WHERE (u.is_active AND ((u.locked_until IS NULL) OR (u.locked_until <= CURRENT_TIMESTAMP)));


--
-- Name: applied_updates; Type: TABLE; Schema: uslp_catalogue; Owner: -
--

CREATE TABLE uslp_catalogue.applied_updates (
    update_name text NOT NULL,
    applied_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);


--
-- Name: module_keys; Type: TABLE; Schema: uslp_catalogue; Owner: -
--

CREATE TABLE uslp_catalogue.module_keys (
    module_key character varying(20) NOT NULL,
    course_id bigint NOT NULL
);


--
-- Name: programme_curriculum; Type: TABLE; Schema: uslp_catalogue; Owner: -
--

CREATE TABLE uslp_catalogue.programme_curriculum (
    programme_id bigint NOT NULL,
    study_year smallint NOT NULL,
    semester_in_year smallint NOT NULL,
    "position" smallint NOT NULL,
    item_kind text NOT NULL,
    module_key character varying(20),
    brochure_title text NOT NULL,
    source_file text NOT NULL,
    source_page smallint NOT NULL,
    CONSTRAINT programme_curriculum_check CHECK (((item_kind = 'module'::text) = (module_key IS NOT NULL))),
    CONSTRAINT programme_curriculum_item_kind_check CHECK ((item_kind = ANY (ARRAY['module'::text, 'elective_slot'::text]))),
    CONSTRAINT programme_curriculum_position_check CHECK (("position" > 0)),
    CONSTRAINT programme_curriculum_semester_in_year_check CHECK ((semester_in_year = ANY (ARRAY[1, 2]))),
    CONSTRAINT programme_curriculum_source_page_check CHECK ((source_page > 0)),
    CONSTRAINT programme_curriculum_study_year_check CHECK ((study_year > 0))
);


--
-- Name: v_curriculum; Type: VIEW; Schema: uslp_catalogue; Owner: -
--

CREATE VIEW uslp_catalogue.v_curriculum AS
 SELECT d.department_name,
    p.programme_id,
    p.programme_code,
    p.programme_name,
    p.duration_years,
    x.study_year,
    x.semester_in_year,
    x."position",
    x.item_kind,
    x.module_key,
    c.course_id,
    c.course_code,
    c.course_title,
    c.credits,
    c.total_lessons,
    x.brochure_title,
    x.source_file,
    x.source_page
   FROM ((((uslp_catalogue.programme_curriculum x
     JOIN uslp.programmes p USING (programme_id))
     JOIN uslp.departments d ON ((d.department_id = p.department_id)))
     LEFT JOIN uslp_catalogue.module_keys k USING (module_key))
     LEFT JOIN uslp.courses c USING (course_id));


--
-- Name: v_curriculum_display; Type: VIEW; Schema: uslp_catalogue; Owner: -
--

CREATE VIEW uslp_catalogue.v_curriculum_display WITH (security_invoker='true') AS
 SELECT department_name,
    programme_id,
    programme_code,
    programme_name,
    duration_years,
    study_year,
    semester_in_year,
    "position",
    item_kind,
    COALESCE(module_key, 'Elective slot'::character varying) AS module_key,
    COALESCE((course_id)::text, 'Elective slot'::text) AS course_id,
    COALESCE(course_code, 'Elective slot'::character varying) AS course_code,
    COALESCE(course_title, (brochure_title)::character varying) AS course_title,
    COALESCE((credits)::text, 'Depends on elective'::text) AS credits,
    COALESCE((total_lessons)::text, 'Depends on elective'::text) AS total_lessons,
    brochure_title,
    source_file,
    source_page
   FROM uslp_catalogue.v_curriculum;


--
-- Name: students; Type: VIEW; Schema: uslp_portal; Owner: -
--

CREATE VIEW uslp_portal.students WITH (security_invoker='true') AS
 SELECT student_number AS student_id,
    student_id AS student_number,
    programme_id,
    status,
    created_at,
    updated_at,
    (concat_ws(' '::text, first_name, last_name))::character varying(240) AS full_name,
    gender
   FROM uslp.students;


--
-- Name: academic_sessions academic_sessions_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.academic_sessions
    ADD CONSTRAINT academic_sessions_pkey PRIMARY KEY (academic_session_id);


--
-- Name: academic_sessions academic_sessions_session_name_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.academic_sessions
    ADD CONSTRAINT academic_sessions_session_name_key UNIQUE (session_name);


--
-- Name: account_invitations account_invitations_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.account_invitations
    ADD CONSTRAINT account_invitations_pkey PRIMARY KEY (user_id);


--
-- Name: account_invitations account_invitations_token_digest_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.account_invitations
    ADD CONSTRAINT account_invitations_token_digest_key UNIQUE (token_digest);


--
-- Name: advising_notes advising_notes_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.advising_notes
    ADD CONSTRAINT advising_notes_pkey PRIMARY KEY (id);


--
-- Name: assessment_weights assessment_weights_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.assessment_weights
    ADD CONSTRAINT assessment_weights_pkey PRIMARY KEY (assessment_id);


--
-- Name: assessments assessments_assessment_id_offering_id_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.assessments
    ADD CONSTRAINT assessments_assessment_id_offering_id_key UNIQUE (assessment_id, offering_id);


--
-- Name: assessments assessments_offering_id_title_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.assessments
    ADD CONSTRAINT assessments_offering_id_title_key UNIQUE (offering_id, title);


--
-- Name: assessments assessments_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.assessments
    ADD CONSTRAINT assessments_pkey PRIMARY KEY (assessment_id);


--
-- Name: attendance attendance_enrollment_class_unique; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.attendance
    ADD CONSTRAINT attendance_enrollment_class_unique UNIQUE (enrollment_id, class_session_id);


--
-- Name: attendance attendance_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.attendance
    ADD CONSTRAINT attendance_pkey PRIMARY KEY (attendance_id);


--
-- Name: audit_logs audit_logs_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.audit_logs
    ADD CONSTRAINT audit_logs_pkey PRIMARY KEY (audit_id);


--
-- Name: calendar_entries calendar_entries_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.calendar_entries
    ADD CONSTRAINT calendar_entries_pkey PRIMARY KEY (id);


--
-- Name: class_list_entries class_list_entries_class_list_id_source_code_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.class_list_entries
    ADD CONSTRAINT class_list_entries_class_list_id_source_code_key UNIQUE (class_list_id, source_code);


--
-- Name: class_list_entries class_list_entries_class_list_id_source_row_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.class_list_entries
    ADD CONSTRAINT class_list_entries_class_list_id_source_row_key UNIQUE (class_list_id, source_row);


--
-- Name: class_list_entries class_list_entries_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.class_list_entries
    ADD CONSTRAINT class_list_entries_pkey PRIMARY KEY (class_list_id, student_id);


--
-- Name: class_lists class_lists_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.class_lists
    ADD CONSTRAINT class_lists_pkey PRIMARY KEY (class_list_id);


--
-- Name: class_lists class_lists_source_sha256_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.class_lists
    ADD CONSTRAINT class_lists_source_sha256_key UNIQUE (source_sha256);


--
-- Name: class_sessions class_sessions_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.class_sessions
    ADD CONSTRAINT class_sessions_pkey PRIMARY KEY (class_session_id);


--
-- Name: class_sessions class_sessions_start_unique; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.class_sessions
    ADD CONSTRAINT class_sessions_start_unique UNIQUE (offering_id, starts_at);


--
-- Name: course_offerings course_offerings_course_semester_unique; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.course_offerings
    ADD CONSTRAINT course_offerings_course_semester_unique UNIQUE (course_id, semester_id);


--
-- Name: course_offerings course_offerings_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.course_offerings
    ADD CONSTRAINT course_offerings_pkey PRIMARY KEY (offering_id);


--
-- Name: courses courses_course_code_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.courses
    ADD CONSTRAINT courses_course_code_key UNIQUE (course_code);


--
-- Name: courses courses_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.courses
    ADD CONSTRAINT courses_pkey PRIMARY KEY (course_id);


--
-- Name: coursework_backfills coursework_backfills_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.coursework_backfills
    ADD CONSTRAINT coursework_backfills_pkey PRIMARY KEY (entity_name, entity_key, field_name);


--
-- Name: coursework_files coursework_files_resource_id_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.coursework_files
    ADD CONSTRAINT coursework_files_resource_id_key UNIQUE (resource_id);


--
-- Name: coursework_files coursework_files_submission_id_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.coursework_files
    ADD CONSTRAINT coursework_files_submission_id_key UNIQUE (submission_id);


--
-- Name: deadline_deliveries deadline_deliveries_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.deadline_deliveries
    ADD CONSTRAINT deadline_deliveries_pkey PRIMARY KEY (resource_id, recipient, due_at);


--
-- Name: departments departments_department_code_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.departments
    ADD CONSTRAINT departments_department_code_key UNIQUE (department_code);


--
-- Name: departments departments_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.departments
    ADD CONSTRAINT departments_pkey PRIMARY KEY (department_id);


--
-- Name: document_history document_history_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.document_history
    ADD CONSTRAINT document_history_pkey PRIMARY KEY (id);


--
-- Name: drop_requests drop_requests_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.drop_requests
    ADD CONSTRAINT drop_requests_pkey PRIMARY KEY (id);


--
-- Name: enrollments enrollments_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.enrollments
    ADD CONSTRAINT enrollments_pkey PRIMARY KEY (enrollment_id);


--
-- Name: enrollments enrollments_student_offering_unique; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.enrollments
    ADD CONSTRAINT enrollments_student_offering_unique UNIQUE (student_id, offering_id);


--
-- Name: exam_clearance exam_clearance_exam_id_enrollment_id_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.exam_clearance
    ADD CONSTRAINT exam_clearance_exam_id_enrollment_id_key UNIQUE (exam_id, enrollment_id);


--
-- Name: exam_clearance exam_clearance_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.exam_clearance
    ADD CONSTRAINT exam_clearance_pkey PRIMARY KEY (id);


--
-- Name: fee_entries fee_entries_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.fee_entries
    ADD CONSTRAINT fee_entries_pkey PRIMARY KEY (id);


--
-- Name: fee_entries fee_entries_reference_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.fee_entries
    ADD CONSTRAINT fee_entries_reference_key UNIQUE (reference);


--
-- Name: fee_entries fee_entries_reverses_id_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.fee_entries
    ADD CONSTRAINT fee_entries_reverses_id_key UNIQUE (reverses_id);


--
-- Name: fee_structures fee_structures_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.fee_structures
    ADD CONSTRAINT fee_structures_pkey PRIMARY KEY (id);


--
-- Name: final_results final_results_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.final_results
    ADD CONSTRAINT final_results_pkey PRIMARY KEY (id);


--
-- Name: grades grades_assessment_id_enrollment_id_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.grades
    ADD CONSTRAINT grades_assessment_id_enrollment_id_key UNIQUE (assessment_id, enrollment_id);


--
-- Name: grades grades_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.grades
    ADD CONSTRAINT grades_pkey PRIMARY KEY (grade_id);


--
-- Name: import_previews import_previews_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.import_previews
    ADD CONSTRAINT import_previews_pkey PRIMARY KEY (nonce_hash);


--
-- Name: installments installments_charge_id_due_on_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.installments
    ADD CONSTRAINT installments_charge_id_due_on_key UNIQUE (charge_id, due_on);


--
-- Name: installments installments_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.installments
    ADD CONSTRAINT installments_pkey PRIMARY KEY (id);


--
-- Name: lecturers lecturers_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.lecturers
    ADD CONSTRAINT lecturers_pkey PRIMARY KEY (lecturer_id);


--
-- Name: lecturers lecturers_staff_number_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.lecturers
    ADD CONSTRAINT lecturers_staff_number_key UNIQUE (staff_number);


--
-- Name: lecturers lecturers_user_id_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.lecturers
    ADD CONSTRAINT lecturers_user_id_key UNIQUE (user_id);


--
-- Name: notification_reads notification_reads_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.notification_reads
    ADD CONSTRAINT notification_reads_pkey PRIMARY KEY (notification_id);


--
-- Name: notifications notifications_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.notifications
    ADD CONSTRAINT notifications_pkey PRIMARY KEY (notification_id);


--
-- Name: operation_history operation_history_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.operation_history
    ADD CONSTRAINT operation_history_pkey PRIMARY KEY (id);


--
-- Name: payment_allocations payment_allocations_payment_id_charge_id_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.payment_allocations
    ADD CONSTRAINT payment_allocations_payment_id_charge_id_key UNIQUE (payment_id, charge_id);


--
-- Name: payment_allocations payment_allocations_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.payment_allocations
    ADD CONSTRAINT payment_allocations_pkey PRIMARY KEY (id);


--
-- Name: permissions permissions_permission_code_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.permissions
    ADD CONSTRAINT permissions_permission_code_key UNIQUE (permission_code);


--
-- Name: permissions permissions_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.permissions
    ADD CONSTRAINT permissions_pkey PRIMARY KEY (permission_id);


--
-- Name: phone_codes phone_codes_code_hash_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.phone_codes
    ADD CONSTRAINT phone_codes_code_hash_key UNIQUE (code_hash);


--
-- Name: phone_codes phone_codes_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.phone_codes
    ADD CONSTRAINT phone_codes_pkey PRIMARY KEY (user_id, class_session_id);


--
-- Name: prerequisites prerequisites_course_id_required_course_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.prerequisites
    ADD CONSTRAINT prerequisites_course_id_required_course_key UNIQUE (course_id, required_course);


--
-- Name: prerequisites prerequisites_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.prerequisites
    ADD CONSTRAINT prerequisites_pkey PRIMARY KEY (id);


--
-- Name: previous_attempts previous_attempts_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.previous_attempts
    ADD CONSTRAINT previous_attempts_pkey PRIMARY KEY (submission_id, version);


--
-- Name: programmes programmes_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.programmes
    ADD CONSTRAINT programmes_pkey PRIMARY KEY (programme_id);


--
-- Name: programmes programmes_programme_code_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.programmes
    ADD CONSTRAINT programmes_programme_code_key UNIQUE (programme_code);


--
-- Name: qr_checkins qr_checkins_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.qr_checkins
    ADD CONSTRAINT qr_checkins_pkey PRIMARY KEY (attendance_id);


--
-- Name: qr_windows qr_windows_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.qr_windows
    ADD CONSTRAINT qr_windows_pkey PRIMARY KEY (class_session_id);


--
-- Name: qr_windows qr_windows_token_hash_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.qr_windows
    ADD CONSTRAINT qr_windows_token_hash_key UNIQUE (token_hash);


--
-- Name: registration_requests registration_requests_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.registration_requests
    ADD CONSTRAINT registration_requests_pkey PRIMARY KEY (id);


--
-- Name: registration_windows registration_windows_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.registration_windows
    ADD CONSTRAINT registration_windows_pkey PRIMARY KEY (offering_id);


--
-- Name: reminder_jobs reminder_jobs_author_id_title_due_at_offering_id_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.reminder_jobs
    ADD CONSTRAINT reminder_jobs_author_id_title_due_at_offering_id_key UNIQUE (author_id, title, due_at, offering_id);


--
-- Name: reminder_jobs reminder_jobs_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.reminder_jobs
    ADD CONSTRAINT reminder_jobs_pkey PRIMARY KEY (id);


--
-- Name: role_permissions role_permissions_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.role_permissions
    ADD CONSTRAINT role_permissions_pkey PRIMARY KEY (role_id, permission_id);


--
-- Name: roles roles_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.roles
    ADD CONSTRAINT roles_pkey PRIMARY KEY (role_id);


--
-- Name: roles roles_role_name_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.roles
    ADD CONSTRAINT roles_role_name_key UNIQUE (role_name);


--
-- Name: semesters semesters_name_per_session; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.semesters
    ADD CONSTRAINT semesters_name_per_session UNIQUE (academic_session_id, semester_name);


--
-- Name: semesters semesters_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.semesters
    ADD CONSTRAINT semesters_pkey PRIMARY KEY (semester_id);


--
-- Name: student_accounts student_accounts_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.student_accounts
    ADD CONSTRAINT student_accounts_pkey PRIMARY KEY (student_id);


--
-- Name: student_accounts student_accounts_user_id_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.student_accounts
    ADD CONSTRAINT student_accounts_user_id_key UNIQUE (user_id);


--
-- Name: student_profile_details student_profile_details_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.student_profile_details
    ADD CONSTRAINT student_profile_details_pkey PRIMARY KEY (student_id);


--
-- Name: student_submissions student_submissions_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.student_submissions
    ADD CONSTRAINT student_submissions_pkey PRIMARY KEY (id);


--
-- Name: student_submissions student_submissions_resource_id_enrollment_id_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.student_submissions
    ADD CONSTRAINT student_submissions_resource_id_enrollment_id_key UNIQUE (resource_id, enrollment_id);


--
-- Name: students students_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.students
    ADD CONSTRAINT students_pkey PRIMARY KEY (student_number);


--
-- Name: students students_student_number_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.students
    ADD CONSTRAINT students_student_number_key UNIQUE (student_id);


--
-- Name: survey_participation survey_participation_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.survey_participation
    ADD CONSTRAINT survey_participation_pkey PRIMARY KEY (survey_id, user_id);


--
-- Name: surveys surveys_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.surveys
    ADD CONSTRAINT surveys_pkey PRIMARY KEY (id);


--
-- Name: teaching_assignments teaching_assignments_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.teaching_assignments
    ADD CONSTRAINT teaching_assignments_pkey PRIMARY KEY (offering_id, lecturer_id);


--
-- Name: teaching_log teaching_log_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.teaching_log
    ADD CONSTRAINT teaching_log_pkey PRIMARY KEY (class_session_id, lecturer_id);


--
-- Name: teaching_resources teaching_resources_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.teaching_resources
    ADD CONSTRAINT teaching_resources_pkey PRIMARY KEY (id);


--
-- Name: teaching_reviews teaching_reviews_class_session_id_lecturer_id_key; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.teaching_reviews
    ADD CONSTRAINT teaching_reviews_class_session_id_lecturer_id_key UNIQUE (class_session_id, lecturer_id);


--
-- Name: teaching_reviews teaching_reviews_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.teaching_reviews
    ADD CONSTRAINT teaching_reviews_pkey PRIMARY KEY (id);


--
-- Name: user_roles user_roles_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.user_roles
    ADD CONSTRAINT user_roles_pkey PRIMARY KEY (user_id, role_id);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (user_id);


--
-- Name: users users_username_unique; Type: CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.users
    ADD CONSTRAINT users_username_unique UNIQUE (username);


--
-- Name: applied_updates applied_updates_pkey; Type: CONSTRAINT; Schema: uslp_catalogue; Owner: -
--

ALTER TABLE ONLY uslp_catalogue.applied_updates
    ADD CONSTRAINT applied_updates_pkey PRIMARY KEY (update_name);


--
-- Name: module_keys module_keys_course_id_key; Type: CONSTRAINT; Schema: uslp_catalogue; Owner: -
--

ALTER TABLE ONLY uslp_catalogue.module_keys
    ADD CONSTRAINT module_keys_course_id_key UNIQUE (course_id);


--
-- Name: module_keys module_keys_pkey; Type: CONSTRAINT; Schema: uslp_catalogue; Owner: -
--

ALTER TABLE ONLY uslp_catalogue.module_keys
    ADD CONSTRAINT module_keys_pkey PRIMARY KEY (module_key);


--
-- Name: programme_curriculum programme_curriculum_pkey; Type: CONSTRAINT; Schema: uslp_catalogue; Owner: -
--

ALTER TABLE ONLY uslp_catalogue.programme_curriculum
    ADD CONSTRAINT programme_curriculum_pkey PRIMARY KEY (programme_id, study_year, semester_in_year, "position");


--
-- Name: programme_curriculum programme_curriculum_programme_id_study_year_semester_in_ye_key; Type: CONSTRAINT; Schema: uslp_catalogue; Owner: -
--

ALTER TABLE ONLY uslp_catalogue.programme_curriculum
    ADD CONSTRAINT programme_curriculum_programme_id_study_year_semester_in_ye_key UNIQUE (programme_id, study_year, semester_in_year, module_key);


--
-- Name: current_final; Type: INDEX; Schema: uslp; Owner: -
--

CREATE UNIQUE INDEX current_final ON uslp.final_results USING btree (enrollment_id) WHERE (state <> 'rejected'::text);


--
-- Name: enrollment_offering_grade_key; Type: INDEX; Schema: uslp; Owner: -
--

CREATE UNIQUE INDEX enrollment_offering_grade_key ON uslp.enrollments USING btree (enrollment_id, offering_id);


--
-- Name: fee_structure_period; Type: INDEX; Schema: uslp; Owner: -
--

CREATE UNIQUE INDEX fee_structure_period ON uslp.fee_structures USING btree (programme_id, semester_id, lower(TRIM(BOTH FROM category)), currency);


--
-- Name: idx_attendance_class; Type: INDEX; Schema: uslp; Owner: -
--

CREATE INDEX idx_attendance_class ON uslp.attendance USING btree (class_session_id);


--
-- Name: idx_attendance_recorder; Type: INDEX; Schema: uslp; Owner: -
--

CREATE INDEX idx_attendance_recorder ON uslp.attendance USING btree (recorded_by);


--
-- Name: idx_audit_actor; Type: INDEX; Schema: uslp; Owner: -
--

CREATE INDEX idx_audit_actor ON uslp.audit_logs USING btree (actor_user_id);


--
-- Name: idx_audit_table_time; Type: INDEX; Schema: uslp; Owner: -
--

CREATE INDEX idx_audit_table_time ON uslp.audit_logs USING btree (table_name, occurred_at DESC);


--
-- Name: idx_class_list_entries_student; Type: INDEX; Schema: uslp; Owner: -
--

CREATE INDEX idx_class_list_entries_student ON uslp.class_list_entries USING btree (student_id);


--
-- Name: idx_class_lists_programme; Type: INDEX; Schema: uslp; Owner: -
--

CREATE INDEX idx_class_lists_programme ON uslp.class_lists USING btree (programme_id);


--
-- Name: idx_courses_department; Type: INDEX; Schema: uslp; Owner: -
--

CREATE INDEX idx_courses_department ON uslp.courses USING btree (department_id);


--
-- Name: idx_enrollments_offering; Type: INDEX; Schema: uslp; Owner: -
--

CREATE INDEX idx_enrollments_offering ON uslp.enrollments USING btree (offering_id);


--
-- Name: idx_lecturers_department; Type: INDEX; Schema: uslp; Owner: -
--

CREATE INDEX idx_lecturers_department ON uslp.lecturers USING btree (department_id);


--
-- Name: idx_offerings_semester; Type: INDEX; Schema: uslp; Owner: -
--

CREATE INDEX idx_offerings_semester ON uslp.course_offerings USING btree (semester_id);


--
-- Name: idx_programmes_department; Type: INDEX; Schema: uslp; Owner: -
--

CREATE INDEX idx_programmes_department ON uslp.programmes USING btree (department_id);


--
-- Name: idx_role_permissions_permission; Type: INDEX; Schema: uslp; Owner: -
--

CREATE INDEX idx_role_permissions_permission ON uslp.role_permissions USING btree (permission_id);


--
-- Name: idx_students_programme; Type: INDEX; Schema: uslp; Owner: -
--

CREATE INDEX idx_students_programme ON uslp.students USING btree (programme_id);


--
-- Name: idx_teaching_lecturer; Type: INDEX; Schema: uslp; Owner: -
--

CREATE INDEX idx_teaching_lecturer ON uslp.teaching_assignments USING btree (lecturer_id);


--
-- Name: idx_user_roles_role; Type: INDEX; Schema: uslp; Owner: -
--

CREATE INDEX idx_user_roles_role ON uslp.user_roles USING btree (role_id);


--
-- Name: notifications_recipient_date; Type: INDEX; Schema: uslp; Owner: -
--

CREATE INDEX notifications_recipient_date ON uslp.notifications USING btree (recipient_user_id, created_at DESC, notification_id DESC);


--
-- Name: one_resource_per_assessment; Type: INDEX; Schema: uslp; Owner: -
--

CREATE UNIQUE INDEX one_resource_per_assessment ON uslp.teaching_resources USING btree (assessment_id);


--
-- Name: pending_drop; Type: INDEX; Schema: uslp; Owner: -
--

CREATE UNIQUE INDEX pending_drop ON uslp.drop_requests USING btree (enrollment_id) WHERE (state = 'pending'::text);


--
-- Name: pending_registration; Type: INDEX; Schema: uslp; Owner: -
--

CREATE UNIQUE INDEX pending_registration ON uslp.registration_requests USING btree (student_id, offering_id) WHERE (state = 'pending'::text);


--
-- Name: curriculum_module_idx; Type: INDEX; Schema: uslp_catalogue; Owner: -
--

CREATE INDEX curriculum_module_idx ON uslp_catalogue.programme_curriculum USING btree (module_key);


--
-- Name: enrollments academic_progression; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER academic_progression BEFORE INSERT OR UPDATE OF student_id, offering_id, status ON uslp.enrollments FOR EACH ROW EXECUTE FUNCTION uslp.validate_progression();


--
-- Name: academic_sessions academic_session_dates; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER academic_session_dates BEFORE UPDATE ON uslp.academic_sessions FOR EACH ROW EXECUTE FUNCTION uslp.protect_academic_session_dates();


--
-- Name: attendance attendance_rules; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER attendance_rules BEFORE INSERT OR UPDATE ON uslp.attendance FOR EACH ROW EXECUTE FUNCTION uslp.validate_attendance();


--
-- Name: attendance attendance_updated; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER attendance_updated BEFORE UPDATE ON uslp.attendance FOR EACH ROW EXECUTE FUNCTION uslp.set_updated_at();


--
-- Name: academic_sessions audit_academic_sessions; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_academic_sessions AFTER INSERT OR DELETE OR UPDATE ON uslp.academic_sessions FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('academic_session_id');


--
-- Name: assessments audit_assessments; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_assessments AFTER INSERT OR DELETE OR UPDATE ON uslp.assessments FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('assessment_id');


--
-- Name: attendance audit_attendance; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_attendance AFTER INSERT OR DELETE OR UPDATE ON uslp.attendance FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('attendance_id');


--
-- Name: class_list_entries audit_class_list_entries; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_class_list_entries AFTER INSERT OR DELETE OR UPDATE ON uslp.class_list_entries FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('class_list_id', 'student_id');


--
-- Name: class_lists audit_class_lists; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_class_lists AFTER INSERT OR DELETE OR UPDATE ON uslp.class_lists FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('class_list_id');


--
-- Name: class_sessions audit_class_sessions; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_class_sessions AFTER INSERT OR DELETE OR UPDATE ON uslp.class_sessions FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('class_session_id');


--
-- Name: courses audit_courses; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_courses AFTER INSERT OR DELETE OR UPDATE ON uslp.courses FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('course_id');


--
-- Name: departments audit_departments; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_departments AFTER INSERT OR DELETE OR UPDATE ON uslp.departments FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('department_id');


--
-- Name: enrollments audit_enrollments; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_enrollments AFTER INSERT OR DELETE OR UPDATE ON uslp.enrollments FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('enrollment_id');


--
-- Name: grades audit_grades; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_grades AFTER INSERT OR DELETE OR UPDATE ON uslp.grades FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('grade_id');


--
-- Name: lecturers audit_lecturers; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_lecturers AFTER INSERT OR DELETE OR UPDATE ON uslp.lecturers FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('lecturer_id');


--
-- Name: fee_entries audit_live_module; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_live_module AFTER INSERT OR DELETE OR UPDATE ON uslp.fee_entries FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('id');


--
-- Name: fee_structures audit_live_module; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_live_module AFTER INSERT OR UPDATE ON uslp.fee_structures FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('id');


--
-- Name: student_submissions audit_live_module; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_live_module AFTER INSERT OR DELETE OR UPDATE ON uslp.student_submissions FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('id');


--
-- Name: teaching_resources audit_live_module; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_live_module AFTER INSERT OR DELETE OR UPDATE ON uslp.teaching_resources FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('id');


--
-- Name: notification_reads audit_notification_reads; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_notification_reads AFTER INSERT OR DELETE ON uslp.notification_reads FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('notification_id');


--
-- Name: notifications audit_notifications; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_notifications AFTER INSERT OR DELETE OR UPDATE ON uslp.notifications FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('notification_id');


--
-- Name: course_offerings audit_offerings; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_offerings AFTER INSERT OR DELETE OR UPDATE ON uslp.course_offerings FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('offering_id');


--
-- Name: permissions audit_permissions; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_permissions AFTER INSERT OR DELETE OR UPDATE ON uslp.permissions FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('permission_id');


--
-- Name: programmes audit_programmes; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_programmes AFTER INSERT OR DELETE OR UPDATE ON uslp.programmes FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('programme_id');


--
-- Name: drop_requests audit_records; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_records AFTER INSERT OR DELETE OR UPDATE ON uslp.drop_requests FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('id');


--
-- Name: exam_clearance audit_records; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_records AFTER INSERT OR DELETE OR UPDATE ON uslp.exam_clearance FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('id');


--
-- Name: final_results audit_records; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_records AFTER INSERT OR DELETE OR UPDATE ON uslp.final_results FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('id');


--
-- Name: installments audit_records; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_records AFTER INSERT OR DELETE OR UPDATE ON uslp.installments FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('id');


--
-- Name: payment_allocations audit_records; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_records AFTER INSERT OR DELETE OR UPDATE ON uslp.payment_allocations FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('id');


--
-- Name: prerequisites audit_records; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_records AFTER INSERT OR DELETE OR UPDATE ON uslp.prerequisites FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('id');


--
-- Name: teaching_reviews audit_records; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_records AFTER INSERT OR DELETE OR UPDATE ON uslp.teaching_reviews FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('id');


--
-- Name: role_permissions audit_role_permissions; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_role_permissions AFTER INSERT OR DELETE OR UPDATE ON uslp.role_permissions FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('role_id', 'permission_id');


--
-- Name: roles audit_roles; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_roles AFTER INSERT OR DELETE OR UPDATE ON uslp.roles FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('role_id');


--
-- Name: semesters audit_semesters; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_semesters AFTER INSERT OR DELETE OR UPDATE ON uslp.semesters FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('semester_id');


--
-- Name: student_accounts audit_student_accounts; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_student_accounts AFTER INSERT OR DELETE OR UPDATE ON uslp.student_accounts FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('student_id');


--
-- Name: student_profile_details audit_student_profile_details; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_student_profile_details AFTER INSERT OR DELETE OR UPDATE ON uslp.student_profile_details FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('student_id');


--
-- Name: students audit_students; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_students AFTER INSERT OR DELETE OR UPDATE ON uslp.students FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('student_number');


--
-- Name: teaching_assignments audit_teaching; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_teaching AFTER INSERT OR DELETE OR UPDATE ON uslp.teaching_assignments FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('offering_id', 'lecturer_id');


--
-- Name: user_roles audit_user_roles; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_user_roles AFTER INSERT OR DELETE OR UPDATE ON uslp.user_roles FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('user_id', 'role_id');


--
-- Name: users audit_users; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_users AFTER INSERT OR DELETE OR UPDATE ON uslp.users FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('user_id');


--
-- Name: assessment_weights audit_weight; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER audit_weight AFTER INSERT OR DELETE OR UPDATE ON uslp.assessment_weights FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('assessment_id');


--
-- Name: users auth_changed; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER auth_changed BEFORE UPDATE OF password_hash, is_active ON uslp.users FOR EACH ROW EXECUTE FUNCTION uslp.bump_login_epoch();


--
-- Name: class_sessions class_session_rules; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER class_session_rules BEFORE INSERT OR UPDATE ON uslp.class_sessions FOR EACH ROW EXECUTE FUNCTION uslp.validate_class_session();


--
-- Name: courses courses_updated; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER courses_updated BEFORE UPDATE ON uslp.courses FOR EACH ROW EXECUTE FUNCTION uslp.set_updated_at();


--
-- Name: enrollments enrollment_revision; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER enrollment_revision BEFORE UPDATE ON uslp.enrollments FOR EACH ROW EXECUTE FUNCTION uslp.bump_enrollment_revision();


--
-- Name: enrollments enrollment_rules; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER enrollment_rules BEFORE INSERT OR UPDATE ON uslp.enrollments FOR EACH ROW EXECUTE FUNCTION uslp.validate_enrollment();


--
-- Name: lecturers lecturers_updated; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER lecturers_updated BEFORE UPDATE ON uslp.lecturers FOR EACH ROW EXECUTE FUNCTION uslp.set_updated_at();


--
-- Name: enrollments limit_seats; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER limit_seats BEFORE INSERT OR UPDATE OF status, offering_id ON uslp.enrollments FOR EACH ROW EXECUTE FUNCTION uslp.enforce_seats();


--
-- Name: course_offerings offering_identity; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER offering_identity BEFORE UPDATE ON uslp.course_offerings FOR EACH ROW EXECUTE FUNCTION uslp.protect_offering_identity();


--
-- Name: fee_entries personal_fee_notice; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER personal_fee_notice AFTER INSERT ON uslp.fee_entries FOR EACH ROW EXECUTE FUNCTION uslp.private_activity_notice();


--
-- Name: attendance personal_mark_notice; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER personal_mark_notice AFTER INSERT OR UPDATE OF status ON uslp.attendance FOR EACH ROW EXECUTE FUNCTION uslp.private_activity_notice();


--
-- Name: student_profile_details profile_refreshes_roster; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER profile_refreshes_roster AFTER INSERT OR UPDATE OF first_name, last_name, email, phone_number, study_level, admitted_on ON uslp.student_profile_details FOR EACH ROW EXECUTE FUNCTION uslp.refresh_roster_from_profile();


--
-- Name: class_sessions reserve_exam_time; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER reserve_exam_time BEFORE INSERT OR UPDATE ON uslp.class_sessions FOR EACH ROW EXECUTE FUNCTION uslp.reserve_exam_time();


--
-- Name: user_roles role_changed; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER role_changed AFTER INSERT OR DELETE OR UPDATE ON uslp.user_roles FOR EACH ROW EXECUTE FUNCTION uslp.role_epoch();


--
-- Name: students roster_requires_complete_contacts; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE CONSTRAINT TRIGGER roster_requires_complete_contacts AFTER INSERT OR UPDATE ON uslp.students DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION uslp.check_roster_profile();


--
-- Name: students roster_writes_profile; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER roster_writes_profile AFTER INSERT OR UPDATE OF first_name, last_name, email, phone_number, study_level, admitted_on ON uslp.students FOR EACH ROW EXECUTE FUNCTION uslp.write_roster_profile();


--
-- Name: class_sessions schedule_change; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER schedule_change BEFORE INSERT OR UPDATE ON uslp.class_sessions FOR EACH ROW EXECUTE FUNCTION uslp.check_schedule_change();


--
-- Name: semesters semester_dates; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER semester_dates BEFORE INSERT OR UPDATE ON uslp.semesters FOR EACH ROW EXECUTE FUNCTION uslp.validate_semester();


--
-- Name: students students_updated; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER students_updated BEFORE UPDATE ON uslp.students FOR EACH ROW EXECUTE FUNCTION uslp.set_updated_at();


--
-- Name: users users_updated; Type: TRIGGER; Schema: uslp; Owner: -
--

CREATE TRIGGER users_updated BEFORE UPDATE ON uslp.users FOR EACH ROW EXECUTE FUNCTION uslp.set_updated_at();


--
-- Name: programme_curriculum audit_catalogue_curriculum; Type: TRIGGER; Schema: uslp_catalogue; Owner: -
--

CREATE TRIGGER audit_catalogue_curriculum AFTER INSERT OR DELETE OR UPDATE ON uslp_catalogue.programme_curriculum FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('programme_id', 'study_year', 'semester_in_year', 'position');


--
-- Name: module_keys audit_catalogue_modules; Type: TRIGGER; Schema: uslp_catalogue; Owner: -
--

CREATE TRIGGER audit_catalogue_modules AFTER INSERT OR DELETE OR UPDATE ON uslp_catalogue.module_keys FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('module_key');


--
-- Name: account_invitations account_invitations_issued_by_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.account_invitations
    ADD CONSTRAINT account_invitations_issued_by_fkey FOREIGN KEY (issued_by) REFERENCES uslp.users(user_id);


--
-- Name: account_invitations account_invitations_user_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.account_invitations
    ADD CONSTRAINT account_invitations_user_id_fkey FOREIGN KEY (user_id) REFERENCES uslp.users(user_id);


--
-- Name: advising_notes advising_notes_author_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.advising_notes
    ADD CONSTRAINT advising_notes_author_id_fkey FOREIGN KEY (author_id) REFERENCES uslp.users(user_id);


--
-- Name: advising_notes advising_notes_enrollment_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.advising_notes
    ADD CONSTRAINT advising_notes_enrollment_id_fkey FOREIGN KEY (enrollment_id) REFERENCES uslp.enrollments(enrollment_id);


--
-- Name: assessment_weights assessment_weights_assessment_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.assessment_weights
    ADD CONSTRAINT assessment_weights_assessment_id_fkey FOREIGN KEY (assessment_id) REFERENCES uslp.assessments(assessment_id);


--
-- Name: assessment_weights assessment_weights_changed_by_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.assessment_weights
    ADD CONSTRAINT assessment_weights_changed_by_fkey FOREIGN KEY (changed_by) REFERENCES uslp.users(user_id);


--
-- Name: assessments assessments_offering_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.assessments
    ADD CONSTRAINT assessments_offering_id_fkey FOREIGN KEY (offering_id) REFERENCES uslp.course_offerings(offering_id);


--
-- Name: attendance attendance_class_session_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.attendance
    ADD CONSTRAINT attendance_class_session_id_fkey FOREIGN KEY (class_session_id) REFERENCES uslp.class_sessions(class_session_id) ON DELETE RESTRICT;


--
-- Name: attendance attendance_enrollment_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.attendance
    ADD CONSTRAINT attendance_enrollment_id_fkey FOREIGN KEY (enrollment_id) REFERENCES uslp.enrollments(enrollment_id) ON DELETE RESTRICT;


--
-- Name: attendance attendance_recorded_by_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.attendance
    ADD CONSTRAINT attendance_recorded_by_fkey FOREIGN KEY (recorded_by) REFERENCES uslp.users(user_id) ON DELETE RESTRICT;


--
-- Name: audit_logs audit_logs_actor_user_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.audit_logs
    ADD CONSTRAINT audit_logs_actor_user_id_fkey FOREIGN KEY (actor_user_id) REFERENCES uslp.users(user_id) ON DELETE RESTRICT;


--
-- Name: calendar_entries calendar_entries_author_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.calendar_entries
    ADD CONSTRAINT calendar_entries_author_id_fkey FOREIGN KEY (author_id) REFERENCES uslp.users(user_id);


--
-- Name: calendar_entries calendar_entries_offering_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.calendar_entries
    ADD CONSTRAINT calendar_entries_offering_id_fkey FOREIGN KEY (offering_id) REFERENCES uslp.course_offerings(offering_id);


--
-- Name: calendar_entries calendar_entries_semester_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.calendar_entries
    ADD CONSTRAINT calendar_entries_semester_id_fkey FOREIGN KEY (semester_id) REFERENCES uslp.semesters(semester_id);


--
-- Name: class_list_entries class_list_entries_class_list_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.class_list_entries
    ADD CONSTRAINT class_list_entries_class_list_id_fkey FOREIGN KEY (class_list_id) REFERENCES uslp.class_lists(class_list_id) ON DELETE RESTRICT;


--
-- Name: class_list_entries class_list_entries_student_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.class_list_entries
    ADD CONSTRAINT class_list_entries_student_id_fkey FOREIGN KEY (student_id) REFERENCES uslp.students(student_number) ON DELETE RESTRICT;


--
-- Name: class_lists class_lists_programme_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.class_lists
    ADD CONSTRAINT class_lists_programme_id_fkey FOREIGN KEY (programme_id) REFERENCES uslp.programmes(programme_id) ON DELETE RESTRICT;


--
-- Name: class_sessions class_sessions_offering_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.class_sessions
    ADD CONSTRAINT class_sessions_offering_id_fkey FOREIGN KEY (offering_id) REFERENCES uslp.course_offerings(offering_id) ON DELETE RESTRICT;


--
-- Name: course_offerings course_offerings_course_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.course_offerings
    ADD CONSTRAINT course_offerings_course_id_fkey FOREIGN KEY (course_id) REFERENCES uslp.courses(course_id) ON DELETE RESTRICT;


--
-- Name: course_offerings course_offerings_semester_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.course_offerings
    ADD CONSTRAINT course_offerings_semester_id_fkey FOREIGN KEY (semester_id) REFERENCES uslp.semesters(semester_id) ON DELETE RESTRICT;


--
-- Name: courses courses_department_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.courses
    ADD CONSTRAINT courses_department_id_fkey FOREIGN KEY (department_id) REFERENCES uslp.departments(department_id) ON DELETE RESTRICT;


--
-- Name: coursework_files coursework_files_resource_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.coursework_files
    ADD CONSTRAINT coursework_files_resource_id_fkey FOREIGN KEY (resource_id) REFERENCES uslp.teaching_resources(id);


--
-- Name: coursework_files coursework_files_submission_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.coursework_files
    ADD CONSTRAINT coursework_files_submission_id_fkey FOREIGN KEY (submission_id) REFERENCES uslp.student_submissions(id);


--
-- Name: deadline_deliveries deadline_deliveries_recipient_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.deadline_deliveries
    ADD CONSTRAINT deadline_deliveries_recipient_fkey FOREIGN KEY (recipient) REFERENCES uslp.users(user_id);


--
-- Name: deadline_deliveries deadline_deliveries_resource_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.deadline_deliveries
    ADD CONSTRAINT deadline_deliveries_resource_id_fkey FOREIGN KEY (resource_id) REFERENCES uslp.teaching_resources(id);


--
-- Name: document_history document_history_uploaded_by_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.document_history
    ADD CONSTRAINT document_history_uploaded_by_fkey FOREIGN KEY (uploaded_by) REFERENCES uslp.users(user_id);


--
-- Name: drop_requests drop_requests_enrollment_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.drop_requests
    ADD CONSTRAINT drop_requests_enrollment_id_fkey FOREIGN KEY (enrollment_id) REFERENCES uslp.enrollments(enrollment_id);


--
-- Name: drop_requests drop_requests_requester_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.drop_requests
    ADD CONSTRAINT drop_requests_requester_fkey FOREIGN KEY (requester) REFERENCES uslp.users(user_id);


--
-- Name: drop_requests drop_requests_reviewer_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.drop_requests
    ADD CONSTRAINT drop_requests_reviewer_fkey FOREIGN KEY (reviewer) REFERENCES uslp.users(user_id);


--
-- Name: enrollments enrollments_offering_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.enrollments
    ADD CONSTRAINT enrollments_offering_id_fkey FOREIGN KEY (offering_id) REFERENCES uslp.course_offerings(offering_id) ON DELETE RESTRICT;


--
-- Name: enrollments enrollments_student_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.enrollments
    ADD CONSTRAINT enrollments_student_id_fkey FOREIGN KEY (student_id) REFERENCES uslp.students(student_number) ON DELETE RESTRICT;


--
-- Name: exam_clearance exam_clearance_enrollment_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.exam_clearance
    ADD CONSTRAINT exam_clearance_enrollment_id_fkey FOREIGN KEY (enrollment_id) REFERENCES uslp.enrollments(enrollment_id);


--
-- Name: exam_clearance exam_clearance_exam_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.exam_clearance
    ADD CONSTRAINT exam_clearance_exam_id_fkey FOREIGN KEY (exam_id) REFERENCES uslp.calendar_entries(id);


--
-- Name: exam_clearance exam_clearance_reviewer_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.exam_clearance
    ADD CONSTRAINT exam_clearance_reviewer_fkey FOREIGN KEY (reviewer) REFERENCES uslp.users(user_id);


--
-- Name: fee_entries fee_entries_entered_by_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.fee_entries
    ADD CONSTRAINT fee_entries_entered_by_fkey FOREIGN KEY (entered_by) REFERENCES uslp.users(user_id);


--
-- Name: fee_entries fee_entries_reverses_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.fee_entries
    ADD CONSTRAINT fee_entries_reverses_id_fkey FOREIGN KEY (reverses_id) REFERENCES uslp.fee_entries(id);


--
-- Name: fee_entries fee_entries_semester_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.fee_entries
    ADD CONSTRAINT fee_entries_semester_id_fkey FOREIGN KEY (semester_id) REFERENCES uslp.semesters(semester_id);


--
-- Name: fee_entries fee_entries_student_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.fee_entries
    ADD CONSTRAINT fee_entries_student_id_fkey FOREIGN KEY (student_id) REFERENCES uslp.students(student_number);


--
-- Name: fee_structures fee_structures_programme_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.fee_structures
    ADD CONSTRAINT fee_structures_programme_id_fkey FOREIGN KEY (programme_id) REFERENCES uslp.programmes(programme_id);


--
-- Name: fee_structures fee_structures_semester_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.fee_structures
    ADD CONSTRAINT fee_structures_semester_id_fkey FOREIGN KEY (semester_id) REFERENCES uslp.semesters(semester_id);


--
-- Name: final_results final_results_author_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.final_results
    ADD CONSTRAINT final_results_author_fkey FOREIGN KEY (author) REFERENCES uslp.users(user_id);


--
-- Name: final_results final_results_enrollment_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.final_results
    ADD CONSTRAINT final_results_enrollment_id_fkey FOREIGN KEY (enrollment_id) REFERENCES uslp.enrollments(enrollment_id);


--
-- Name: final_results final_results_reviewer_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.final_results
    ADD CONSTRAINT final_results_reviewer_fkey FOREIGN KEY (reviewer) REFERENCES uslp.users(user_id);


--
-- Name: grades grades_assessment_id_offering_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.grades
    ADD CONSTRAINT grades_assessment_id_offering_id_fkey FOREIGN KEY (assessment_id, offering_id) REFERENCES uslp.assessments(assessment_id, offering_id);


--
-- Name: grades grades_enrollment_id_offering_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.grades
    ADD CONSTRAINT grades_enrollment_id_offering_id_fkey FOREIGN KEY (enrollment_id, offering_id) REFERENCES uslp.enrollments(enrollment_id, offering_id);


--
-- Name: grades grades_graded_by_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.grades
    ADD CONSTRAINT grades_graded_by_fkey FOREIGN KEY (graded_by) REFERENCES uslp.users(user_id);


--
-- Name: import_previews import_previews_actor_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.import_previews
    ADD CONSTRAINT import_previews_actor_fkey FOREIGN KEY (actor) REFERENCES uslp.users(user_id);


--
-- Name: installments installments_charge_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.installments
    ADD CONSTRAINT installments_charge_id_fkey FOREIGN KEY (charge_id) REFERENCES uslp.fee_entries(id);


--
-- Name: installments installments_recorded_by_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.installments
    ADD CONSTRAINT installments_recorded_by_fkey FOREIGN KEY (recorded_by) REFERENCES uslp.users(user_id);


--
-- Name: lecturers lecturers_department_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.lecturers
    ADD CONSTRAINT lecturers_department_id_fkey FOREIGN KEY (department_id) REFERENCES uslp.departments(department_id) ON DELETE RESTRICT;


--
-- Name: lecturers lecturers_user_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.lecturers
    ADD CONSTRAINT lecturers_user_id_fkey FOREIGN KEY (user_id) REFERENCES uslp.users(user_id) ON DELETE RESTRICT;


--
-- Name: notification_reads notification_reads_notification_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.notification_reads
    ADD CONSTRAINT notification_reads_notification_id_fkey FOREIGN KEY (notification_id) REFERENCES uslp.notifications(notification_id) ON DELETE CASCADE;


--
-- Name: notifications notifications_recipient_user_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.notifications
    ADD CONSTRAINT notifications_recipient_user_id_fkey FOREIGN KEY (recipient_user_id) REFERENCES uslp.users(user_id);


--
-- Name: operation_history operation_history_actor_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.operation_history
    ADD CONSTRAINT operation_history_actor_fkey FOREIGN KEY (actor) REFERENCES uslp.users(user_id);


--
-- Name: payment_allocations payment_allocations_charge_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.payment_allocations
    ADD CONSTRAINT payment_allocations_charge_id_fkey FOREIGN KEY (charge_id) REFERENCES uslp.fee_entries(id);


--
-- Name: payment_allocations payment_allocations_payment_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.payment_allocations
    ADD CONSTRAINT payment_allocations_payment_id_fkey FOREIGN KEY (payment_id) REFERENCES uslp.fee_entries(id);


--
-- Name: payment_allocations payment_allocations_recorded_by_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.payment_allocations
    ADD CONSTRAINT payment_allocations_recorded_by_fkey FOREIGN KEY (recorded_by) REFERENCES uslp.users(user_id);


--
-- Name: phone_codes phone_codes_class_session_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.phone_codes
    ADD CONSTRAINT phone_codes_class_session_id_fkey FOREIGN KEY (class_session_id) REFERENCES uslp.qr_windows(class_session_id);


--
-- Name: phone_codes phone_codes_user_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.phone_codes
    ADD CONSTRAINT phone_codes_user_id_fkey FOREIGN KEY (user_id) REFERENCES uslp.users(user_id);


--
-- Name: prerequisites prerequisites_course_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.prerequisites
    ADD CONSTRAINT prerequisites_course_id_fkey FOREIGN KEY (course_id) REFERENCES uslp.courses(course_id);


--
-- Name: prerequisites prerequisites_required_course_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.prerequisites
    ADD CONSTRAINT prerequisites_required_course_fkey FOREIGN KEY (required_course) REFERENCES uslp.courses(course_id);


--
-- Name: previous_attempts previous_attempts_submission_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.previous_attempts
    ADD CONSTRAINT previous_attempts_submission_id_fkey FOREIGN KEY (submission_id) REFERENCES uslp.student_submissions(id);


--
-- Name: programmes programmes_department_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.programmes
    ADD CONSTRAINT programmes_department_id_fkey FOREIGN KEY (department_id) REFERENCES uslp.departments(department_id) ON DELETE RESTRICT;


--
-- Name: qr_checkins qr_checkins_attendance_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.qr_checkins
    ADD CONSTRAINT qr_checkins_attendance_id_fkey FOREIGN KEY (attendance_id) REFERENCES uslp.attendance(attendance_id);


--
-- Name: qr_windows qr_windows_class_session_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.qr_windows
    ADD CONSTRAINT qr_windows_class_session_id_fkey FOREIGN KEY (class_session_id) REFERENCES uslp.class_sessions(class_session_id);


--
-- Name: registration_requests registration_requests_decided_by_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.registration_requests
    ADD CONSTRAINT registration_requests_decided_by_fkey FOREIGN KEY (decided_by) REFERENCES uslp.users(user_id);


--
-- Name: registration_requests registration_requests_offering_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.registration_requests
    ADD CONSTRAINT registration_requests_offering_id_fkey FOREIGN KEY (offering_id) REFERENCES uslp.course_offerings(offering_id);


--
-- Name: registration_requests registration_requests_student_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.registration_requests
    ADD CONSTRAINT registration_requests_student_id_fkey FOREIGN KEY (student_id) REFERENCES uslp.students(student_number);


--
-- Name: registration_windows registration_windows_offering_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.registration_windows
    ADD CONSTRAINT registration_windows_offering_id_fkey FOREIGN KEY (offering_id) REFERENCES uslp.course_offerings(offering_id);


--
-- Name: reminder_jobs reminder_jobs_author_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.reminder_jobs
    ADD CONSTRAINT reminder_jobs_author_id_fkey FOREIGN KEY (author_id) REFERENCES uslp.users(user_id);


--
-- Name: reminder_jobs reminder_jobs_offering_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.reminder_jobs
    ADD CONSTRAINT reminder_jobs_offering_id_fkey FOREIGN KEY (offering_id) REFERENCES uslp.course_offerings(offering_id);


--
-- Name: role_permissions role_permissions_permission_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.role_permissions
    ADD CONSTRAINT role_permissions_permission_id_fkey FOREIGN KEY (permission_id) REFERENCES uslp.permissions(permission_id) ON DELETE RESTRICT;


--
-- Name: role_permissions role_permissions_role_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.role_permissions
    ADD CONSTRAINT role_permissions_role_id_fkey FOREIGN KEY (role_id) REFERENCES uslp.roles(role_id) ON DELETE RESTRICT;


--
-- Name: semesters semesters_academic_session_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.semesters
    ADD CONSTRAINT semesters_academic_session_id_fkey FOREIGN KEY (academic_session_id) REFERENCES uslp.academic_sessions(academic_session_id) ON DELETE RESTRICT;


--
-- Name: student_accounts student_accounts_student_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.student_accounts
    ADD CONSTRAINT student_accounts_student_id_fkey FOREIGN KEY (student_id) REFERENCES uslp.students(student_number) ON DELETE RESTRICT;


--
-- Name: student_accounts student_accounts_user_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.student_accounts
    ADD CONSTRAINT student_accounts_user_id_fkey FOREIGN KEY (user_id) REFERENCES uslp.users(user_id) ON DELETE RESTRICT;


--
-- Name: student_profile_details student_profile_details_student_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.student_profile_details
    ADD CONSTRAINT student_profile_details_student_id_fkey FOREIGN KEY (student_id) REFERENCES uslp.students(student_number) ON DELETE CASCADE;


--
-- Name: student_submissions student_submissions_enrollment_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.student_submissions
    ADD CONSTRAINT student_submissions_enrollment_id_fkey FOREIGN KEY (enrollment_id) REFERENCES uslp.enrollments(enrollment_id);


--
-- Name: student_submissions student_submissions_resource_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.student_submissions
    ADD CONSTRAINT student_submissions_resource_id_fkey FOREIGN KEY (resource_id) REFERENCES uslp.teaching_resources(id);


--
-- Name: students students_programme_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.students
    ADD CONSTRAINT students_programme_id_fkey FOREIGN KEY (programme_id) REFERENCES uslp.programmes(programme_id) ON DELETE RESTRICT;


--
-- Name: students students_require_profile; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.students
    ADD CONSTRAINT students_require_profile FOREIGN KEY (student_number) REFERENCES uslp.student_profile_details(student_id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: survey_participation survey_participation_survey_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.survey_participation
    ADD CONSTRAINT survey_participation_survey_id_fkey FOREIGN KEY (survey_id) REFERENCES uslp.surveys(id);


--
-- Name: survey_participation survey_participation_user_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.survey_participation
    ADD CONSTRAINT survey_participation_user_id_fkey FOREIGN KEY (user_id) REFERENCES uslp.users(user_id);


--
-- Name: survey_responses survey_responses_survey_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.survey_responses
    ADD CONSTRAINT survey_responses_survey_id_fkey FOREIGN KEY (survey_id) REFERENCES uslp.surveys(id);


--
-- Name: surveys surveys_offering_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.surveys
    ADD CONSTRAINT surveys_offering_id_fkey FOREIGN KEY (offering_id) REFERENCES uslp.course_offerings(offering_id);


--
-- Name: teaching_assignments teaching_assignments_lecturer_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.teaching_assignments
    ADD CONSTRAINT teaching_assignments_lecturer_id_fkey FOREIGN KEY (lecturer_id) REFERENCES uslp.lecturers(lecturer_id) ON DELETE RESTRICT;


--
-- Name: teaching_assignments teaching_assignments_offering_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.teaching_assignments
    ADD CONSTRAINT teaching_assignments_offering_id_fkey FOREIGN KEY (offering_id) REFERENCES uslp.course_offerings(offering_id) ON DELETE RESTRICT;


--
-- Name: teaching_log teaching_log_class_session_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.teaching_log
    ADD CONSTRAINT teaching_log_class_session_id_fkey FOREIGN KEY (class_session_id) REFERENCES uslp.class_sessions(class_session_id);


--
-- Name: teaching_log teaching_log_lecturer_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.teaching_log
    ADD CONSTRAINT teaching_log_lecturer_id_fkey FOREIGN KEY (lecturer_id) REFERENCES uslp.lecturers(lecturer_id);


--
-- Name: teaching_resources teaching_resources_assessment_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.teaching_resources
    ADD CONSTRAINT teaching_resources_assessment_id_fkey FOREIGN KEY (assessment_id) REFERENCES uslp.assessments(assessment_id);


--
-- Name: teaching_resources teaching_resources_author_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.teaching_resources
    ADD CONSTRAINT teaching_resources_author_id_fkey FOREIGN KEY (author_id) REFERENCES uslp.users(user_id);


--
-- Name: teaching_resources teaching_resources_offering_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.teaching_resources
    ADD CONSTRAINT teaching_resources_offering_id_fkey FOREIGN KEY (offering_id) REFERENCES uslp.course_offerings(offering_id);


--
-- Name: teaching_reviews teaching_reviews_class_session_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.teaching_reviews
    ADD CONSTRAINT teaching_reviews_class_session_id_fkey FOREIGN KEY (class_session_id) REFERENCES uslp.class_sessions(class_session_id);


--
-- Name: teaching_reviews teaching_reviews_lecturer_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.teaching_reviews
    ADD CONSTRAINT teaching_reviews_lecturer_id_fkey FOREIGN KEY (lecturer_id) REFERENCES uslp.lecturers(lecturer_id);


--
-- Name: teaching_reviews teaching_reviews_reviewer_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.teaching_reviews
    ADD CONSTRAINT teaching_reviews_reviewer_fkey FOREIGN KEY (reviewer) REFERENCES uslp.users(user_id);


--
-- Name: user_roles user_roles_role_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.user_roles
    ADD CONSTRAINT user_roles_role_id_fkey FOREIGN KEY (role_id) REFERENCES uslp.roles(role_id) ON DELETE RESTRICT;


--
-- Name: user_roles user_roles_user_id_fkey; Type: FK CONSTRAINT; Schema: uslp; Owner: -
--

ALTER TABLE ONLY uslp.user_roles
    ADD CONSTRAINT user_roles_user_id_fkey FOREIGN KEY (user_id) REFERENCES uslp.users(user_id) ON DELETE RESTRICT;


--
-- Name: module_keys module_keys_course_id_fkey; Type: FK CONSTRAINT; Schema: uslp_catalogue; Owner: -
--

ALTER TABLE ONLY uslp_catalogue.module_keys
    ADD CONSTRAINT module_keys_course_id_fkey FOREIGN KEY (course_id) REFERENCES uslp.courses(course_id) ON DELETE RESTRICT;


--
-- Name: programme_curriculum programme_curriculum_module_key_fkey; Type: FK CONSTRAINT; Schema: uslp_catalogue; Owner: -
--

ALTER TABLE ONLY uslp_catalogue.programme_curriculum
    ADD CONSTRAINT programme_curriculum_module_key_fkey FOREIGN KEY (module_key) REFERENCES uslp_catalogue.module_keys(module_key) ON DELETE RESTRICT;


--
-- Name: programme_curriculum programme_curriculum_programme_id_fkey; Type: FK CONSTRAINT; Schema: uslp_catalogue; Owner: -
--

ALTER TABLE ONLY uslp_catalogue.programme_curriculum
    ADD CONSTRAINT programme_curriculum_programme_id_fkey FOREIGN KEY (programme_id) REFERENCES uslp.programmes(programme_id) ON DELETE RESTRICT;


--
-- PostgreSQL database dump complete
--


RESET search_path; RESET check_function_bodies; RESET row_security; RESET client_min_messages; COMMIT;
