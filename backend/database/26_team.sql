-- Run inside the upgrade26 transaction only. Imported class_lists retain their provenance.
CREATE TABLE IF NOT EXISTS uslp.academic_classes(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 programme_id bigint NOT NULL REFERENCES uslp.programmes,
 semester_id bigint NOT NULL REFERENCES uslp.semesters,
 name varchar(80) NOT NULL CHECK(btrim(name)<>''),
 capacity integer NOT NULL CHECK(capacity BETWEEN 1 AND 10000),
 archived boolean NOT NULL DEFAULT false, version integer NOT NULL DEFAULT 1,
 UNIQUE(id,semester_id));
CREATE UNIQUE INDEX IF NOT EXISTS academic_classes_label ON uslp.academic_classes(programme_id,semester_id,lower(name));
CREATE TABLE IF NOT EXISTS uslp.class_memberships(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 class_id bigint NOT NULL,semester_id bigint NOT NULL,
 student_id bigint NOT NULL REFERENCES uslp.students(student_number),
 joined_at timestamptz NOT NULL DEFAULT clock_timestamp(),joined_by bigint NOT NULL REFERENCES uslp.users,
 left_at timestamptz,left_by bigint REFERENCES uslp.users,reason text,
 FOREIGN KEY(class_id,semester_id) REFERENCES uslp.academic_classes(id,semester_id),
 CHECK((left_at IS NULL AND left_by IS NULL AND reason IS NULL) OR
 (left_at IS NOT NULL AND left_by IS NOT NULL AND reason IS NOT NULL AND btrim(reason)<>'')));
CREATE UNIQUE INDEX IF NOT EXISTS one_class_per_term ON uslp.class_memberships(student_id,semester_id) WHERE left_at IS NULL;
CREATE INDEX IF NOT EXISTS members_by_class ON uslp.class_memberships(class_id,left_at);
CREATE OR REPLACE FUNCTION uslp.guard_membership26() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE g uslp.academic_classes;
BEGIN
 SELECT * INTO STRICT g FROM uslp.academic_classes WHERE id=NEW.class_id FOR UPDATE;
 IF g.archived OR NOT EXISTS(SELECT FROM uslp.students WHERE student_number=NEW.student_id AND status='active' AND programme_id=g.programme_id FOR SHARE)
 OR (SELECT count(*) FROM uslp.class_memberships WHERE class_id=g.id AND left_at IS NULL)>=g.capacity
 THEN RAISE EXCEPTION 'Class full or student ineligible' USING ERRCODE='23514'; END IF;
 RETURN NEW;
END $$;
CREATE OR REPLACE TRIGGER guard_membership BEFORE INSERT ON uslp.class_memberships FOR EACH ROW EXECUTE FUNCTION uslp.guard_membership26();
CREATE OR REPLACE TRIGGER class_changes AFTER INSERT OR UPDATE ON uslp.academic_classes FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('id');
CREATE OR REPLACE TRIGGER member_changes AFTER INSERT OR UPDATE ON uslp.class_memberships FOR EACH ROW EXECUTE FUNCTION uslp.audit_change('id');
ALTER TABLE uslp.reminder_jobs ADD COLUMN IF NOT EXISTS revision integer NOT NULL DEFAULT 1,
 ADD COLUMN IF NOT EXISTS delivered_count integer, ADD COLUMN IF NOT EXISTS cancelled_at timestamptz, ADD COLUMN IF NOT EXISTS failure text;
CREATE TABLE IF NOT EXISTS uslp.team_events(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, actor bigint NOT NULL REFERENCES uslp.users,
 action text NOT NULL, details jsonb NOT NULL, happened_at timestamptz NOT NULL DEFAULT clock_timestamp());
CREATE INDEX IF NOT EXISTS team_events_time ON uslp.team_events(happened_at DESC,id DESC);
-- Higher risk role changes only through this constrained function.
CREATE OR REPLACE FUNCTION uslp.change_access26(target bigint, role_label text, perm text, enabled boolean)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE uid bigint:=current_setting('uslp.actor_user_id',true)::bigint; rid bigint; pid bigint;
BEGIN
 IF NOT EXISTS(SELECT FROM uslp.users u JOIN uslp.user_roles USING(user_id) JOIN uslp.roles USING(role_id)
 JOIN uslp.role_permissions USING(role_id) JOIN uslp.permissions USING(permission_id)
 WHERE user_id=uid AND u.is_active AND role_name='Super Administrator' AND permission_code='roles.manage')
 OR role_label IS NULL OR role_label NOT IN ('Administrator','Registrar') OR enabled IS NULL THEN RETURN false; END IF;
 PERFORM pg_advisory_xact_lock(hashtext('uslp.access26'));
 SELECT role_id INTO STRICT rid FROM uslp.roles WHERE role_name=role_label;
 IF perm IS NULL THEN
  IF target IS NULL OR uid=target THEN RETURN false; END IF;
  PERFORM 1 FROM uslp.users WHERE user_id=target AND is_active FOR UPDATE;
  IF NOT FOUND OR EXISTS(SELECT FROM uslp.user_roles JOIN uslp.roles USING(role_id) WHERE user_id=target AND role_name NOT IN ('Administrator','Registrar'))
  OR EXISTS(SELECT FROM uslp.student_accounts WHERE user_id=target) OR EXISTS(SELECT FROM uslp.lecturers WHERE user_id=target)
  THEN RETURN false; END IF;
  IF enabled THEN INSERT INTO uslp.user_roles(user_id,role_id) VALUES(target,rid) ON CONFLICT DO NOTHING;
  ELSE DELETE FROM uslp.user_roles WHERE user_id=target AND role_id=rid AND EXISTS(SELECT FROM uslp.user_roles WHERE user_id=target AND role_id<>rid); END IF;
  RETURN FOUND;
 END IF;
 IF perm NOT IN ('finance.manage','notifications.send','academics.manage','courses.manage','attendance.record','attendance.correct','students.create','students.update','enrollments.create','enrollments.update') THEN RETURN false; END IF;
 SELECT permission_id INTO pid FROM uslp.permissions WHERE permission_code=perm;
 IF pid IS NULL THEN RETURN false; END IF;
 IF enabled THEN INSERT INTO uslp.role_permissions(role_id,permission_id) VALUES(rid,pid) ON CONFLICT DO NOTHING;
 ELSE DELETE FROM uslp.role_permissions WHERE permission_id=pid AND role_id=rid; END IF;
 IF NOT FOUND THEN RETURN false; END IF;
 UPDATE uslp.users SET login_epoch=login_epoch+1 WHERE user_id IN(SELECT user_id FROM uslp.user_roles WHERE role_id=rid);
 RETURN true;
END $$;
REVOKE ALL ON FUNCTION uslp.change_access26(bigint,text,text,boolean) FROM PUBLIC;
INSERT INTO uslp.permissions(permission_code,description) VALUES('audit.export','Export bounded activity CSV') ON CONFLICT(permission_code) DO NOTHING;
CREATE OR REPLACE FUNCTION uslp.delivery_log26() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
 INSERT INTO uslp.team_events(actor,action,details)
 VALUES(coalesce(nullif(current_setting('uslp.actor_user_id',true),'')::bigint,NEW.author_id),'announcement',
 jsonb_build_object('job_id',NEW.id,'version',NEW.revision,'due_at',NEW.due_at,
 'state',CASE WHEN NEW.sent_at IS NOT NULL THEN 'sent' WHEN NEW.cancelled_at IS NOT NULL THEN 'cancelled'
 WHEN NEW.failure IS NOT NULL THEN 'blocked' ELSE 'scheduled' END,
 'sent',NEW.delivered_count,'source',CASE WHEN nullif(current_setting('uslp.actor_user_id',true),'') IS NULL THEN 'worker' ELSE 'user' END));
 RETURN NEW;
END $$;
CREATE OR REPLACE TRIGGER delivery_log26 AFTER INSERT OR UPDATE ON uslp.reminder_jobs FOR EACH ROW EXECUTE FUNCTION uslp.delivery_log26();
