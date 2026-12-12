-- Read-only examples. Run a selected block with F5 in the rehearsal database.
-- 1. Directory. Number positions separately from immutable keys.
SELECT row_number() OVER (ORDER BY s.student_number) AS position,
       s.student_id AS official_id,d.full_name,p.programme_code,s.status
FROM uslp.students s JOIN uslp.v_student_directory d ON d.student_id=s.student_number
JOIN uslp.programmes p ON p.programme_id=s.programme_id
ORDER BY s.student_number;

-- 2. Lookup by official ID across the registration bridge.
SELECT s.student_id, c.course_code, c.course_title, t.semester_name, e.status
FROM uslp.students s JOIN uslp.enrollments e ON e.student_id=s.student_number
JOIN uslp.course_offerings o USING(offering_id)
JOIN uslp.courses c USING(course_id) JOIN uslp.semesters t USING(semester_id)
WHERE s.student_id='SL-001' ORDER BY c.course_code;

-- 3. LEFT JOIN keeps empty offerings. COUNT(*) would count an unmatched row.
SELECT c.course_code, count(e.enrollment_id) AS registered
FROM uslp.course_offerings o JOIN uslp.courses c USING(course_id)
LEFT JOIN uslp.enrollments e ON e.offering_id=o.offering_id AND e.status='enrolled'
GROUP BY o.offering_id,c.course_code ORDER BY registered DESC,c.course_code;

-- 4. Anti-join. Find students without current enrolments.
SELECT s.student_id FROM uslp.students s WHERE NOT EXISTS
 (SELECT 1 FROM uslp.enrollments e WHERE e.student_id=s.student_number AND e.status='enrolled')
ORDER BY 1;

-- 5. View. Unmarked classes must not turn into 0% attendance.
SELECT e.enrollment_id, s.student_id AS official_id, a.marked_classes,
       a.present_count,a.late_count,a.absent_count,a.attendance_percentage
FROM uslp.v_attendance_summary a JOIN uslp.enrollments e USING(enrollment_id)
JOIN uslp.students s ON s.student_number=e.student_id ORDER BY 1;

-- 6. Complete, published assessments only. This is a calculation, not an approved result.
SELECT s.student_id AS official_id, c.course_code,
       round(sum(g.mark_percent*w.weight)/100,2) AS weighted_mark
FROM uslp.enrollments e JOIN uslp.students s ON s.student_number=e.student_id
JOIN uslp.course_offerings o USING(offering_id) JOIN uslp.courses c USING(course_id)
JOIN uslp.assessments a USING(offering_id)
LEFT JOIN uslp.assessment_weights w USING(assessment_id)
LEFT JOIN uslp.grades g ON g.enrollment_id=e.enrollment_id AND g.assessment_id=a.assessment_id
 AND a.published AND g.published
GROUP BY e.enrollment_id,s.student_id,c.course_code
HAVING count(g.grade_id)=count(*) AND count(w.weight)=count(*) AND sum(w.weight)=100 ORDER BY 1;

-- 7. Look at a real plan. On a small table a sequential scan may be cheaper.
SELECT indexname,indexdef FROM pg_indexes WHERE schemaname='uslp' AND tablename='attendance';
EXPLAIN (ANALYZE,BUFFERS) SELECT status FROM uslp.attendance WHERE class_session_id=1;
-- 8. Inspect the most recent operations without exposing full row payloads.
SELECT audit_id,table_name,operation,occurred_at FROM uslp.audit_logs ORDER BY occurred_at DESC,audit_id DESC LIMIT 6;
