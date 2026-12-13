BEGIN;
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
COMMIT;
