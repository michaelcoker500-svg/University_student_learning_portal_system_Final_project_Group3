# DCOMP 114 | Database assessment review

**Review date** 12 December 2026. Score predictions would be misleading. The lecturer awards the marks.

The baseline is Group Three's supplied project archive (7) with the Release 24 update and a private copy of the supplied database backup. The test environment was Linux with PostgreSQL 16.2 and offscreen Qt. Results apply to those copies. The latest Windows checkout, the actual GitHub branch, attendance at the presentation and the deployed service are unverified.

## Requirements mapped to evidence

| Criterion | Existing evidence and gaps | Evidence now available | Remaining group check |
|---|---|---|---|
| Implementation • 30 | PostgreSQL entities, constraints, real records and historical setup scripts existed. Reproducing the whole upgraded database independently was difficult. Two core tables lacked primary keys. | 00–02 build and populate an isolated schema including 01b. 03–05 demonstrate CRUD and invalid cases. 06 checks inventory. Dictionary.md and the model cover keys, types and relationships. | Build once on the actual host. Use 06 to compare the team database. Review the normalisation exceptions below. |
| Advanced features • 15 | The service database had routines, indexes, views and triggers. The group needed a repeatable demonstration of actual effects and recovery. | Scripts 03–05 exercise an index plan, the attendance view, a scalar enrolment function, a procedure, audit rows, rollback, savepoint and commit. The schema file contains executable definitions. | Each member should write a query from memory and explain a transaction. |
| Integration • 10 | Working client/service code requires a compatible database and host credentials. An API health check alone cannot verify a write. | The rehearsal uses the original portal, PyQt6, HTTPS, SQLAlchemy, psycopg and PostgreSQL. Fresh_run.txt includes a persistent edit verified independently, retrieval and deletion. Portal.png shows the test roster. | Repeat the form test on Windows. Verify actual group host reachability if demonstrating from a second laptop. |
| Report • 5 | The archive had operational guides and API documents. It needed a single report connecting the objectives, model, design decisions, SQL, problems, resolutions and observed results. | Database_Report.docx and Database_Report.pdf, diagram appendix, script files, backend result screenshots and test outputs. | Add the correct member names, IDs, contributions, lecturer and any required cover details. Verify the report in your own words and add local pgAdmin captures. |
| Individual demonstration • 40 | A repository cannot prove individual participation or live SQL ability. | PRESENTATION.md gives a run order, live SQL, questions and expected results. | Every member must prepare, attend, dress as required and demonstrate individual work. |

## Design checks

- Data requirements, business rules, relationships and candidate keys are explained in the report. Model.svg shows 100 FK connections over 61 physical tables. The main uslp schema accounts for 58 of those tables and 97 foreign keys. The three catalogue tables are auxiliary. The portal's students compatibility view is counted separately.
- The original R24 copy had 56 primary keys in the 58 core tables. The tested patch adds identity keys to coursework_files and survey_responses. File ownership still requires exactly one resource or submission link. The response key identifies a response without adding a respondent identity.
- 07_normalization.sql takes a repeating registration list through 1NF, 2NF and 3NF and tests both directions of a lossless join. The normalised relations in the exercise are temporary. Actual registration already separates students, programmes, offerings, courses and enrolments.
- **Residual risk for strict physical 3NF.** A second contact copy, offering ID on grades, and array-based surveys remain for compatibility. A projected view does not eliminate stored dependencies. For a strict physical redesign, plan one canonical contact source with a compatibility view, move survey items and ratings to keyed child rows, and replace the redundant grade offering with equivalent cross-offering checks. Preserve privacy and historical results. Prove old and new reads agree and retest all writes before changing the team service. Avoid claiming that every physical relation is in 3NF.
- An empty offering, one missing mark, an unregistered student and an unmarked class are intentional test cases. Do not populate them with invented marks. Official academic policy is separate from the illustrative percentages.
- Administrative, audit, file, invitation and access tables are internal. The brief requires meaningful Python integration. It does not require 58 direct edit screens or database access on every teammate's PC.

## Test record

| Record | Interpretation |
|---|---|
| Fresh_run.txt | SQL executed in order using psql with stop-on-error. Includes fixture reads, EXPLAIN, SQL tests, catalogue counts, HTTPS student operations and offscreen PyQt6 verification. Timing, sequence values and plans may vary. |
| Build_run.txt | Selected messages from a second clean instance built via build_exam.py. Attempting a second build was refused. |
| Upgrade_run.txt | Private restored copy only. R24 and the integrity patch each applied twice. Temporary credentials, role links and examples were confined to the disposable test instance. No private records are shipped. |
| Unit_tests.txt | The existing project's 104 Python tests passed. Repeat with python -m unittest discover -s tests. These are separate from the SQL tests. |

In the restored trial the administrator could create, edit and remove a test student. The authenticated student received an extra unread notification after assignment publication. The lecturer and administrator could retrieve the submission. An old document remained readable after resubmission. A room edit propagated to the student's timetable. QR rotation rejected an old token, accepted the replacement once and rejected reuse. The test checked service behaviour, without a physical camera. A student was denied staff-only teaching reporting and result proposal. A proposed mark reached the transcript only after approval. Other tests covered survey submission, clearance, payment allocation and reversal, resources and account controls. These are selected scenarios, not exhaustive acceptance testing.

## Before submitting

- Confirm the same OOP 1 group, education topic, project name and repository. Include actual members and individual contributions. Respect course rules on attribution and outside assistance. Only submit work the group understands and can defend.
- Keep the full Python project and this unpacked folder in one GitHub repository. Include the physical model, database creation, tables, fictional samples, SQL queries, advanced definitions, integration, testing results and README. Check the remote files on the assessed branch. Give the lecturer access in line with the OOP 1 instructions.
- The separate OOP 1 deliverables, including its written report, OOP principles and DPG evidence, need their own review. This report covers Database Systems only.
- The database brief specifies Week 11. Confirm the exact date and the weighting discrepancy with the lecturer. The cover gives 30% while the marking page gives 35%. The rubric totals 100 marks either way.
- All members must attend. Follow the formal all-black dress rule, including no jeans, T-shirts or sleeveless clothing. The brief warns of disqualification and loss of all marks for dress violations or absence without a valid reason. Communicate any valid absence to the lecturer in advance.
