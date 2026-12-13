# Group Three | Individual SQL and application rehearsal

The individual presentation accounts for **40 marks**. Each member should practise writing queries and explaining the results without reading a prewritten script. Use the prepared SQL to check your work. Demonstrate on the fictional exam database only.

## 1. Verify the target

In pgAdmin open a Query Tool under uslp_group3_exam. Execute the following and confirm the database name. Keep the actual student roster off the projector.

```sql
SELECT current_database(), current_user;
SELECT count(*) FROM uslp.students;
```

The initial total is four. Open Physical_Model.pdf. Trace one student through the registration, offering, course and semester. Explain why the course alone cannot identify the class.

## 2. Search across tables

```sql
SELECT s.student_id, c.course_code, c.course_title, e.status
FROM uslp.students AS s
JOIN uslp.enrollments AS e ON e.student_id = s.student_number
JOIN uslp.course_offerings AS o ON o.offering_id = e.offering_id
JOIN uslp.courses AS c ON c.course_id = o.course_id
WHERE s.student_id = 'SL-001'
ORDER BY c.course_code;
```

Expect DCOMP114 and PROG211. Point out the difference between the official text ID and the internal numeric key. Switch to SL-004 and explain why no course rows appear. Show queries 3 and 4 in 03_queries.sql to find an empty offering and an unregistered student.

## 3. Prove create, read, update and delete through the GUI

Use the practice launcher in README.md. Sign in as exam.admin and open Students. Add a fictional student with official ID LAB-55, first name Alie, surname Demo, a listed gender, Software Engineering, level or semester 2, admission date 2025-09-03, email alie.demo@example.org and local phone digits 76001111 if +232 is already displayed. Keep this learner unenrolled. Run the following in pgAdmin after each save.

```sql
SELECT row_number() OVER (ORDER BY student_number) AS position,
       student_number, student_id, first_name, last_name
FROM uslp.students ORDER BY student_number;
```

The fifth visible row is LAB-55. Edit Demo to Revised, then verify the result. Delete only LAB-55 in the GUI and confirm the table has four rows again. A gap in internal IDs is expected after deletion. A table scan has no guaranteed display order without ORDER BY.

## 4. Show how a transaction protects data

Run 04_transactions.sql in complete sections. Explain the difference between a permanent commit, a rollback to a savepoint and cancellation of the entire transaction. The practice department is deleted at the end. The final block should show attendance changing from absent to excused, the logged previous and revised values and the original absent status after rollback. If a demonstration is interrupted inside a transaction, execute ROLLBACK before continuing. Inspect LABX before rerunning a committed section.

## 5. Demonstrate advanced PostgreSQL

- Open 01_schema.sql and search for CREATE FUNCTION uslp.enroll_student, CREATE PROCEDURE uslp.correct_attendance and CREATE FUNCTION uslp.validate_attendance. Explain which returns a key, which is called with CALL and which is invoked automatically.
- Run query 5 in 03_queries.sql. Explain why zero marked classes gives no percentage. Use query 6 to calculate 78 and 74 from complete results. Explain why the third registration is excluded.
- Run query 7 and identify the actual plan on your laptop. PostgreSQL can choose a sequential scan for a small table. Do not force a plan.
- Run 05_tests.sql and read the Messages tab. Explain one unique violation, one foreign key violation and one business-rule violation. Each expected error is handled in its own block.
- Run 07_normalization.sql and explain why course title belongs with course ID. EXCEPT ALL in both directions also reveals differences in duplicates.
- Finish with 06_inventory.sql. Confirm the key inventory and show zero profile mismatches.

## 6. Evidence to add before submission

Capture your actual pgAdmin query and result grid for the search, aggregate and inventory. Capture a PASS message, a rollback and the GUI edit alongside the matching SQL row. Hide passwords, profile paths and personal data. Add your group identification and genuine contributions to the Word report. Re-export the PDF and retain the physical model appendix. Include the separate SQL scripts alongside the report.

For each group member record name, student ID, real responsibility, contribution evidence, query practised and question answered. Use real Git history or the team's records. Give each person a turn writing and executing SQL. Confirm presentation date, attendance and formal all-black clothing before leaving for campus.
