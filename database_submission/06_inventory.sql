-- Read only. Compare with each target, including the configured host in pgAdmin.
SELECT current_database() AS database, current_setting('server_version') AS server_version;
SELECT schemaname, count(*) AS tables FROM pg_tables WHERE schemaname IN ('uslp','uslp_catalogue') GROUP BY 1 ORDER BY 1;
SELECT count(*) FILTER (WHERE contype='p') AS primary_keys,
 count(*) FILTER (WHERE contype='f') AS foreign_keys,
 count(*) FILTER (WHERE contype='u') AS unique_constraints,
 count(*) FILTER (WHERE contype='c') AS checks
FROM pg_constraint WHERE connamespace='uslp'::regnamespace;
SELECT tablename AS missing_primary_key FROM pg_tables WHERE schemaname='uslp'
 AND NOT EXISTS (SELECT FROM pg_constraint WHERE contype='p'
 AND conrelid=format('uslp.%I',tablename)::regclass);
SELECT (SELECT count(*) FROM pg_views WHERE schemaname='uslp') AS views,
 (SELECT count(*) FROM pg_indexes WHERE schemaname='uslp') AS indexes,
 (SELECT count(*) FROM pg_proc WHERE pronamespace='uslp'::regnamespace AND prokind='f') AS functions,
 (SELECT count(*) FROM pg_proc WHERE pronamespace='uslp'::regnamespace AND prokind='p') AS procedures,
 (SELECT count(*) FROM pg_trigger WHERE NOT tgisinternal AND tgrelid IN
   (SELECT oid FROM pg_class WHERE relnamespace='uslp'::regnamespace)) AS triggers;
SELECT count(*) AS inconsistent_student_profiles FROM uslp.students s
LEFT JOIN uslp.student_profile_details p ON s.student_number=p.student_id
WHERE p.student_id IS NULL OR (s.first_name,s.last_name,s.email,s.phone_number,s.admitted_on,s.study_level)
 IS DISTINCT FROM (p.first_name,p.last_name,p.email,p.phone_number,p.admitted_on,p.study_level);
