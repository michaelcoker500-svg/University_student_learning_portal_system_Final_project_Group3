# Group Three | Database Systems • DCOMP 114

This is the PostgreSQL submission folder for the University Student Learning Portal in OOP 1. Keep it in the same repository as main.py, backend, frontend and tests. The desktop uses PyQt6. The Python service checks roles and handles database work through SQLAlchemy and psycopg. Students and lecturers connect to the service. Only the host needs PostgreSQL.

**Start with the practice build.** It creates a separate database named `uslp_group3_exam`. It never resets an existing database. Use the SQL in this folder for the exercise. Earlier scripts in backend/database describe different releases and must not be run as another installation sequence.

## 1. Quick start on the backend laptop

1. Extract the package. If using the add-on, copy only the folder named database_submission into the existing project. In VS Code, open the folder where you see main.py, backend, frontend, tests and database_submission side by side. Use the Python interpreter that runs your project. There is no requirement to create a new branch or virtual environment.
2. Check that local PostgreSQL is running. The automatic build requires version 16 or newer and was tested on version 16.2. Use a local server you control with the postgres owner account and permission to create a database and temporary roles. Do not use a shared university production server for practice.
3. In VS Code choose Terminal → New Terminal → PowerShell. Run each line separately. Stop at the first error.

```powershell
Get-Location
Test-Path .\backend\records24.py
Test-Path .\database_submission\build_exam.py
python --version
python -m pip install -r .\backend\requirements.txt -r .\frontend\requirements.txt
python .\database_submission\build_exam.py
```

Both path checks must print True. If the first is False, check your folder and project version. For a standalone rehearsal, open the complete supplied project copy in another folder. Keep newer group files intact.

Press Enter for port 5432 and owner postgres if correct, then enter the PostgreSQL owner password. Hidden typing is normal. Wait for **Exam build complete**. Refresh Databases in pgAdmin. This runs all nine SQL scripts, including the rollback exercises, in the correct order. You only need to build once. The exam database holds four fictional students. The separate roster in your normal database stays as it was.

4. For each practice session run this command on the host.

```powershell
python .\database_submission\rehearse.py
```

Enter the local port, owner and PostgreSQL password. Choose and repeat a temporary portal password of 12–256 characters. In the login window enter **exam.admin** and that new password. Keep the terminal open and close the application normally when done. The launcher starts a loopback HTTPS service on a free port, uses the exam database only, grants access to a temporary service login and passes a temporary profile to main.py. It uses the existing R24 grant and migration helpers. On normal exit the login is removed and exam.admin is disabled. No PostgreSQL password goes in Git or into the GUI.

5. In pgAdmin select uslp_group3_exam → Query Tool. Open 03_queries.sql. Highlight a complete query and press the Execute triangle. Follow PRESENTATION.md. Use the unmodified fixture for scripts 04, 05 and 07. The scripts use known sample IDs. Avoid adding registrations to those sample IDs before rehearsing.

### If something fails

- A build that finds an existing database stops. Inspect it with 06_inventory.sql. For a successful earlier build use rehearse.py directly. If a build failed partway, identify the failing script and inspect the target before continuing. A fresh isolated PostgreSQL instance is another option. There is no automatic reset.
- If practice was forcibly stopped, ensure all practice processes have ended. In the exam database only, have the local owner inspect exam.admin and any leftover generated uslp_exam_ roles. Disable the affected temporary account, clear its hash and have the owner review generated login grants before removing a role. Do not delete existing team accounts. A crash can bypass cleanup.
- A missing backend module usually means the wrong parent folder or a different release. Connection refused means check the local PostgreSQL service and port. A login failure at the owner prompt requires the PostgreSQL password. A login failure in the application uses the practice password.
- This rehearsal is for one computer. Keep the established shared host and connection profiles for normal team use. Do not send your exam owner credentials to teammates.

## 2. Manual pgAdmin alternative

Choose either the automatic build or this sequence. Never run both on the same database. Run 00 alone against postgres with auto-commit enabled. Refresh Databases, then **open a new Query Tool connected to uslp_group3_exam**. Run each subsequent file there in the order below, as the same local owner. Use a fresh Query Tool for each file. If a transaction fails, stop, run ROLLBACK if needed and inspect the first error.

| File | What to check |
|---|---|
| 00_database.sql | Creates the exam database once. |
| 01_schema.sql | Creates the consolidated empty Release 24 schemas. |
| 01b_integrity.sql | Adds two primary keys, one index, validation triggers and three analysis views. |
| 02_sample.sql | Loads synthetic accounts, catalogue, students, registrations, attendance and grades. Accounts start disabled. |
| 03_queries.sql | Eight query examples including reports and an index plan. |
| 04_transactions.sql | Insert and clean up LABX. Observe the temporary attendance correction, then its rollback. |
| 05_tests.sql | Read the PASS messages. Any exception is a failure. |
| 06_inventory.sql | Read-only counts. Check 58 uslp tables, 58 primary keys, no missing key rows and zero profile mismatches. |
| 07_normalization.sql | Temporary decomposition and reconstruction. Four registrations and five grades. |

The course fixture deliberately includes an empty offering, a learner without a registration, an unmarked session and incomplete assessment work. Absence of a result differs from a zero. Contact values are for practice only. Several optional modules start empty. The companion logs show further checks on a private restoration.

## 3. Existing team database • separate, optional owner update

**You can complete the rehearsal without changing the live database.** The ZIP alone cannot update PostgreSQL. Only the additional 01b file is a candidate for the existing R24 database. Never apply 00, 01_schema, 02, 04, 05 or 07 there.

1. On the configured host run `python -m backend.check_database` and `python -m backend.check_release` from the project root. Confirm the target and the Release 24 checks. If these fail, resolve that version difference first.
2. Run 06_inventory.sql read-only in pgAdmin on that same target. The expected starting point in the tested copy was 58 core tables with missing primary keys on coursework_files and survey_responses. Compare the types with Dictionary.md. If your schema has different keys, other missing tables or custom changes, review those differences first.
3. Arrange a maintenance window, stop the team host, and create an encrypted backup outside the repository with `python -m backend.secure_backup "$HOME\USLP-Backups"` or use pgAdmin Backup with Custom format and secured storage. Verify recovery on a private copy. Keep the recovery credential separate.
4. Test 01b_integrity.sql on the restored R24 copy. It adds file_id and response_id identity primary keys, requires a survey reference, validates nonempty questions and answers, protects answered surveys and adds an index plus row-based views. It takes exclusive locks and can rewrite the two tables. Existing records are kept. The new IDs may follow an arbitrary order. It grants no new frontend access. Check custom clients relying on positional SELECT * output.
5. Only after validating the copy, run **01b_integrity.sql alone** as the database owner on the correct team database. If an exception occurs, roll back and investigate. Never skip the safeguards. Confirm COMMIT. Re-run 06_inventory and the release checks. Normal R24 installations should still have 58 core tables, now with 58 primary keys. Index and CHECK counts may differ by PostgreSQL release and prior migrations.
6. Restart your regular team host. Test login, a temporary student edit, assignment submission and a two-question survey with authorised test accounts. On failure stop writes and investigate. A committed migration cannot be undone with a later ROLLBACK. Use the verified recovery copy under owner supervision if necessary. Preserve subsequent writes.

## 4. Submission and evidence

Read [AUDIT.md](AUDIT.md), [PRESENTATION.md](PRESENTATION.md), [Database_Report.pdf](Database_Report.pdf), [Physical_Model.pdf](Physical_Model.pdf) and [Dictionary.md](Dictionary.md). Model.svg is the complete diagram, Model.dot its editable source. In the diagrams a composite FK line begins at its first part. The dictionary lists every column in the constraint. See the SQL for defaults and complete function bodies.

On the tested release the frontend and backend modules already existed. This folder extends the database submission without replacing the original app. In your existing root README.md, place the following near the top once.

> **DCOMP 114 submission** — See [database setup, SQL, tests and OOP 1 integration](database_submission/README.md), [report](database_submission/Database_Report.pdf) and [physical model](database_submission/Physical_Model.pdf). Use the separate practice database for the demonstration. The historical live setup is for an already configured team host.

Open the existing repository's terminal and check the branch. Reconcile any unmerged paths first. Keep the group's original source, including R24, in the same repository. Verify that all required source files have already been included. Stage only the intended documentation and submission files. Other previously staged changes will also be committed, so inspect the full list.

```powershell
git status
git branch --show-current
python -m unittest discover -s tests
git add -- README.md database_submission
git diff --cached --stat
git diff --cached --name-only
```

After checking the files and group contributions, commit and push to your team's agreed branch.

```powershell
git commit -m "Document database design and add tested PostgreSQL assessment build"
git push origin HEAD
```

Verify the actual submission branch on GitHub. If the lecturer expects main, merge through the group's usual review process. Keep the private database dump, local profiles, passwords, real student data, certificates and uploaded documents out of the repository. Share the one repository and ensure the assessor can access it.
