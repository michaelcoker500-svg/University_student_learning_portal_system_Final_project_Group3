-- Run in the Query Tool connected to the live portal database. Metadata only.
SELECT n.nspname AS schema_name, c.relname AS relation, 'column' AS kind,
       a.attname::text AS name, format_type(a.atttypid,a.atttypmod) AS definition
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
JOIN pg_attribute a ON a.attrelid=c.oid
WHERE n.nspname IN ('uslp','uslp_portal') AND c.relkind IN ('r','p','v','m')
  AND a.attnum>0 AND NOT a.attisdropped
UNION ALL
SELECT n.nspname,c.relname,'constraint',k.conname,pg_get_constraintdef(k.oid)
FROM pg_constraint k JOIN pg_class c ON c.oid=k.conrelid JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname IN ('uslp','uslp_portal')
UNION ALL
SELECT schemaname,tablename,'index',indexname,indexdef FROM pg_indexes WHERE schemaname IN ('uslp','uslp_portal')
UNION ALL
SELECT n.nspname,c.relname,'trigger',t.tgname,pg_get_triggerdef(t.oid)
FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE NOT t.tgisinternal AND n.nspname IN ('uslp','uslp_portal')
ORDER BY 1,2,3,4;
