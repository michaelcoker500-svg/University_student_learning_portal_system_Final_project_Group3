-- Group Three | Additive database integrity update AFTER Release 24.
-- Use the intended database as its owner. Never apply to an unknown version.
BEGIN;
SET LOCAL lock_timeout='5s';
DO $$
DECLARE rec record;
BEGIN
 IF to_regclass('uslp.final_results') IS NULL OR to_regclass('uslp.student_profile_details') IS NULL THEN
  RAISE EXCEPTION 'Release 24 required';
 END IF;
 LOCK TABLE uslp.coursework_files,uslp.survey_responses,uslp.surveys IN ACCESS EXCLUSIVE MODE;
 IF EXISTS (SELECT FROM uslp.surveys WHERE coalesce(array_ndims(questions),0)<>1
  OR array_lower(questions,1)<>1 OR EXISTS (SELECT FROM unnest(questions) q WHERE q IS NULL OR btrim(q)=''))
 THEN RAISE EXCEPTION 'Review empty or malformed question lists before upgrading'; END IF;
 IF EXISTS (SELECT FROM uslp.survey_responses r LEFT JOIN uslp.surveys s ON s.id=r.survey_id
  WHERE s.id IS NULL OR coalesce(array_ndims(r.ratings),0)<>1 OR array_lower(r.ratings,1)<>1 OR cardinality(r.ratings)<>cardinality(s.questions) OR array_position(r.ratings,NULL) IS NOT NULL)
 THEN RAISE EXCEPTION 'Review orphan or incomplete survey responses before upgrading'; END IF;
 FOR rec IN SELECT * FROM (VALUES ('coursework_files','file_id'),('survey_responses','response_id')) t(tbl,col) LOOP
  IF NOT EXISTS(SELECT FROM pg_constraint WHERE conrelid=format('uslp.%I',rec.tbl)::regclass AND contype='p') THEN
   EXECUTE format('ALTER TABLE uslp.%I ADD COLUMN %I bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY',rec.tbl,rec.col);
  ELSIF NOT EXISTS (SELECT FROM pg_constraint k JOIN pg_attribute a ON k.conrelid=a.attrelid AND k.conkey=ARRAY[a.attnum]
    WHERE k.conrelid=format('uslp.%I',rec.tbl)::regclass AND k.contype='p' AND a.attname=rec.col) THEN
   RAISE EXCEPTION 'Unexpected primary key on %',rec.tbl;
  END IF;
 END LOOP;
END $$;
ALTER TABLE uslp.survey_responses ALTER COLUMN survey_id SET NOT NULL;
CREATE INDEX IF NOT EXISTS idx_survey_responses_survey ON uslp.survey_responses(survey_id);
CREATE OR REPLACE FUNCTION uslp.verify_rating_count() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,uslp,pg_temp AS $$
DECLARE n integer;
BEGIN
 IF TG_TABLE_NAME='surveys' THEN
  IF coalesce(array_ndims(NEW.questions),0)<>1 OR array_lower(NEW.questions,1)<>1 OR EXISTS(SELECT FROM unnest(NEW.questions) q WHERE q IS NULL OR btrim(q)='') THEN
   RAISE EXCEPTION 'Nonempty questions required' USING ERRCODE='23514';
  END IF;
  IF TG_OP='UPDATE' AND NEW.questions IS DISTINCT FROM OLD.questions AND EXISTS(SELECT FROM survey_responses WHERE survey_id=OLD.id) THEN
   RAISE EXCEPTION 'Answered questions must be preserved' USING ERRCODE='23514';
  END IF;
 ELSE
  SELECT cardinality(questions) INTO n FROM surveys WHERE id=NEW.survey_id FOR SHARE;
  IF n IS NULL OR cardinality(NEW.ratings)<>n OR coalesce(array_ndims(NEW.ratings),0)<>1 OR array_lower(NEW.ratings,1)<>1 OR array_position(NEW.ratings,NULL) IS NOT NULL THEN
   RAISE EXCEPTION 'One valid rating per question required' USING ERRCODE='23514';
  END IF;
 END IF;
 RETURN NEW;
END $$;
-- Row locking inside the function requires privileges beyond the service's SELECT.
-- Use the owner only for this constrained trigger, and hide it from public callers.
ALTER FUNCTION uslp.verify_rating_count() SECURITY DEFINER;
REVOKE ALL ON FUNCTION uslp.verify_rating_count() FROM PUBLIC;
CREATE OR REPLACE TRIGGER check_answer_shape BEFORE INSERT OR UPDATE ON uslp.survey_responses
 FOR EACH ROW EXECUTE FUNCTION uslp.verify_rating_count();
CREATE OR REPLACE TRIGGER protect_question_list BEFORE INSERT OR UPDATE OF questions ON uslp.surveys
 FOR EACH ROW EXECUTE FUNCTION uslp.verify_rating_count();
-- Relational projections for design analysis. No direct access granted to client users.
CREATE OR REPLACE VIEW uslp.v_question_item WITH (security_invoker=true) AS
 SELECT id AS survey_id, pos AS question_no,questions[pos] AS question FROM uslp.surveys
 CROSS JOIN LATERAL generate_subscripts(questions,1) pos;
CREATE OR REPLACE VIEW uslp.v_response_item WITH (security_invoker=true) AS
 SELECT response_id,pos AS question_no,ratings[pos] AS rating FROM uslp.survey_responses
 CROSS JOIN LATERAL generate_subscripts(ratings,1) pos;
CREATE OR REPLACE VIEW uslp.v_grade_fact WITH (security_invoker=true) AS
 SELECT grade_id,assessment_id,enrollment_id,mark_percent,published,graded_at,graded_by FROM uslp.grades;
COMMIT;
