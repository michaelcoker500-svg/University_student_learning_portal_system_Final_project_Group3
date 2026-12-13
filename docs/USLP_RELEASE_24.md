# University Student Learning Portal | Group Three
## Release 24 • Installation, verification and handover
12 December 2026

**Use this update inside the existing VS Code repository.** It extends the shared PostgreSQL host and the PyQt6 client. The one-file installer and the update ZIP contain identical changes. Choose one. The ZIP is for comparing and merging individual files, and does not include a full app, database backup, passwords, student list or private keys.

### 1. Backend laptop

Start with the current Group Three project including Release 23 and the integrated frontend. Stop the host and save open files. Keep everyone out during the upgrade. In VS Code open the folder containing main.py, backend, frontend and tests. Choose Terminal → New Terminal. Use PowerShell and the Python interpreter that already runs the portal.

Run one command at a time. Stop on the first error.

```powershell
git status
python -m backend.check_database
```

Verify the database name. If Git reports unmerged paths, resolve those before applying this update. If the project has newer edits in a target file, the installer stops and names it. Save the ZIP outside your repository and compare those files side by side in VS Code. Keep your teammates' changes. Do not force overwrite them. No additional Git branch is required.

Back up the actual database before upgrading. Save the backup passphrase separately, outside Git. The backup prompts for a new passphrase of at least 16 characters, confirmation and the PostgreSQL owner password. Passwords may be invisible while typed. Check that it prints a new .enc file. Use the existing pgAdmin custom backup procedure if the PostgreSQL command line tools are unavailable. Never restore the old uploaded dump over the current database.

```powershell
python -m backend.secure_backup "$HOME\USLP-Backups"
```

Download install_uslp24.py to Downloads. If your browser renamed it, correct the path below. Run from the project root.

```powershell
python "$HOME\Downloads\install_uslp24.py" --check
python "$HOME\Downloads\install_uslp24.py" --apply
python -m backend.upgrade_live
python -m backend.check_release
```

The installer backs up changed source files beside the repository. It checks the uploaded baseline and accepts files already updated. It never touches Git settings or runs SQL. The upgrade command runs the existing live upgrade and the new migration in the same database transaction. Enter the PostgreSQL owner when prompted, usually postgres. A successful check prints “Release 24 database checks passed”. The number of records can differ from the backup.

If dependencies are missing use the existing interpreter with `python -m pip install -r backend/requirements.txt -r frontend/requirements.txt`. Do not create a second service login or reinstall PostgreSQL. The migration requires the existing numbered roster, gradebook and earlier live modules. It is not a fresh-database bootstrap.

### 2. Start and share

For a host-only test run `python -m backend.host_gui`. For team use stop that instance first. Use your usual VS Code team launch configuration with its existing network settings, or run the following with the host's actual team-reachable IPv4 address. Only run one host.

```powershell
$address = Read-Host "Enter this laptop's team network IPv4 address"
python -m backend.host_gui --host $address --port 8765
```

Keep that process open. A localhost profile only works on the host. Privately share the generated portal-team.json for the correct address, and compare its origin with the backend developer. Keep connection.json, server.key, owner passwords, dumps, passphrases, local settings and invitation codes out of Git. Preserve the team's existing HTTPS phone configuration if in use. A desktop profile does not configure mobile trust.

**Frontend developer** – Pull the reviewed commit from the same branch. No local PostgreSQL or host setup is required. Install frontend requirements on the first run. Use the shared profile. In PowerShell, if it is in Downloads, run

```powershell
python -m pip install -r frontend/requirements.txt
python main.py --profile "$HOME\Downloads\portal-team.json"
```

The backend host must be reachable. Use a live account. Preview mode intentionally hides these services. Sign out and in again after a permission or host change. Use the existing portal client, current snapshot actions and the companion USLP24_API.md. Never put SQL access in the UI.

### 3. Where to go in the GUI

| Person | In Academic tools | Expected outcome |
|---|---|---|
| Assigned lecturer | Gradebook | Create every assessment first, record real marks and publish when ready. |
| Lecturer or authorised staff | Results and credits → Assessment weights | Select each assessment and set its approved percentage. Enter 0 to remove a weight. Use offering IDs to distinguish terms. |
| Lecturer or authorised staff | Results and credits → Calculate course results | Check the number of published marks and total weight. Select an eligible enrolment and choose Propose result. Supply the policy reference. Leave points blank and inclusion off unless authorised. |
| Independent reviewer | Results and credits → Review proposed results | Inspect the calculation, grade, programme rules, repeat decision and points. Approve or reject with a reason. Approval completes the enrolment and notifies its student. The author cannot approve their own result. |
| Student | Academic Progress → Approved results or Credits and GPA | View released results only. Refresh after a new publication. The back button returns to the dashboard. Click a column title to fit the text. |
| Staff | Results and credits → Course performance | Approved results, percentage mean, passes and failures by term and course. |
| Student and staff | Registration | View prerequisites or request a drop. Staff review pending drops. Direct and self-service enrolment check passed prerequisites. Set a requirement only when prerequisite history has been recorded. |
| Academic staff | Calendar and exams | Select an unpublished draft to edit title, times or venue. Publish separately. Review exam eligibility with a reason. Students see eligibility only for their own published exams. |
| Lecturer and academic staff | Calendar and exams | Submit an explanation for an assigned class already started. Staff review it in the teaching report. |
| Account manager | User accounts → select a user → More actions | Send a private notification if permitted. Course publication continues to broadcast a general notice, with course details restricted to its audience. |
| Lecturer or authorised staff | Materials or assignments → More actions | Archive a resource. Reports and data → Archived coursework restores a draft. Review and publish it separately. |
| Submission reader | Submissions → More actions → Previous attempts | Select a prior attempt to save its file privately if present. |
| Academic staff | Reports and data → Survey directory | Open the selected survey summary. Closing time and minimum-response rules remain in force. |
| Authorised finance staff | Finance ledger → More actions | Select a charge to add an instalment, or a payment to view its receipt or allocate it by charge ID. Reversed payments no longer offset charges. |
| Student | Reports and data → Charges and instalments | Check own balances and instalments. Select a payment in the ledger for a receipt. A repeated charge balance is not a second charge. |

On supported screens, Save page as PDF exports the current visible result page only. Keep downloads private. A portal PDF is an uncertified copy. A ledger receipt records an entry, it does not collect money.

### 4. Grading decisions

This build implements the detailed bands supplied by the project team as a **provisional** scale. The detailed A− band takes precedence over the shorter summary. No Freetown handbook approval was supplied. Confirm policy with the registry before releasing real results.

| Percentage after rounding | Letter | Division |
|---|---|---|
| 80–100 | A | Distinction |
| 75–79.99 | A− | Distinction |
| 70–74.99 | B+ | Merit |
| 65–69.99 | B | Merit |
| 60–64.99 | B− | Merit |
| 55–59.99 | C+ | Pass |
| 50–54.99 | C | Pass |
| 45–49.99 | C− | Pass |
| 40–44.99 | D | Pass |
| Below 40 | F | Fail |
| Special pass | S | Requires a documented pass-only decision and independent review. Excluded from GPA. |

The service multiplies every published percentage by its assigned weight, sums and divides by 100. It requires all marks and weights and exactly 100% total. It rounds half up to two decimals before applying the band. No automatic weighting is assumed. For example, 90 at 40% and 70 at 60% produce 78% and A−. Missing marks stay pending. An assessment average is not a final result.

A pending or approved result locks the offering's assessment set and weights. Reject pending results to correct their proposals. Approval is consequential. Finish outstanding submissions, attendance and editing first. No general-purpose rewrite of approved grades is included. Resolve a pending drop before proposing a result.

Semester GPA = sum of approved included grade points × course credits divided by included credits. CGPA uses the running totals, not a mean of semester GPAs. Empty denominators stay blank. Indicators can be partial when some results have been excluded. Grade points and repeat inclusion must be documented and entered by an authorised user. No automatic letter-to-point conversion is assumed. Earned credits count the first approved pass once per course. Registered credits come from enrolment records. Review these choices, including rounding and repeat treatment, before official use.

### 5. Optional database owner operations

The uploaded database showed no role with finance.manage. No permission is added automatically. Only if approved for **every account in the named role**, grant or revoke it on the host. Choose the authorised staff role. The command shows how many accounts it affects and requests confirmation. Run only the intended command.

```powershell
python -m backend.host_access grant Administrator finance.manage
```

To undo that specific grant, run `python -m backend.host_access revoke Administrator finance.manage`. The same commands accept notifications.send. The checked administrator already had notification access. Role changes invalidate affected sessions.

For account recovery only, verify the person's identity in person, then run `python -m backend.host_access reset USERNAME` with the correct portal username. The tool prompts privately. It handles existing active accounts and leaves invitation activation separate. Have the account owner change their password privately. This is not self-service recovery.

### 6. Verification and GitHub handover

104 automated tests passed in the combined environment. The integration run used an isolated PostgreSQL 16 restore of the supplied backup with temporary test records and credentials. It applied the upgrade twice. The restore had 48 students, 13 lecturers, 91 courses, 105 offerings, 8 enrolments, one assessment and zero grade rows before testing. No test records are included in the package.

Verified student creation, edit, ascending roster order and deletion, private notification, assignment unread increment, lecturer and administrator submission retrieval, prior document retrieval, room change, QR refresh, duplicate rejection, teaching review, exam draft editing and eligibility, independent academic review, student transcript over HTTPS in headless PyQt, sample GPA, course prerequisite cycle prevention, drop approval, finance allocation, reversal, archive and draft restoration. The suite also checks PDF creation and grade boundaries. Your Windows laptop, GitHub branch, physical phone and network still need a local smoke test.

1. Sign in as staff and check current roster, courses and schedule. Do not renumber primary keys. For a consecutive pgAdmin view use the query below.
2. Test with dedicated test profiles on a separate database before releasing real marks. Confirm that a different student cannot access the test transcript and the wrong lecturer cannot modify the course.
3. Use two devices on the team network. Confirm the student's assignment submission appears in the assigned lecturer's list. Verify the bell, room, timetable and QR workflow. A physical phone requires the configured trusted mobile origin.
4. Run `python -m unittest discover -s tests` on the combined project. Check Git status, inspect differences and stage only the listed files. Review staged content before pushing.

```sql
SELECT row_number() OVER (ORDER BY student_number) AS roster_position,
       student_id AS official_student_id, first_name, last_name
FROM uslp.students
ORDER BY student_number;
```

The roster position is for display. The stored numeric key may have gaps after deletions. Existing relationships remain intact.

### 7. Limits and recovery

Roll back source using the printed sibling backup and changed.json. It lists changed files including any newly created ones. Compare before replacing files, especially if further edits exist. Stop the host first. If migration fails, inspect the error and database name before retrying. Do not drop tables or restore over a database containing newer work. Restore an encrypted backup into a separate database for validation with the existing backup guide.

External dependencies remain for campus policy, payment processing, hosted phone HTTPS, malware scanning, automated backup scheduling and real-device acceptance. This update does not implement MFA, self-service password recovery, unrestricted role editing, historical transcript import, rankings, automated standing or graduation decisions, referral and appointment management, blanket institutional exports, retention holds or a disaster-recovery service. Exam drafts support editing, publication and clearance, without a separate moderation board. The project still needs institutional and operational review before production use.

The earlier frontend gap report describes Release 23. Use this release note and USLP24_API.md for the new operations.

## 8. Files for review

This update contains 14 files. The installer and backups do not belong in Git. Verify the current branch before committing. If unrelated files are already staged, separate them before committing this release.

```powershell
git status -sb
git add -- backend/academic_ops.py backend/check_release.py backend/database/24_records.sql backend/gradebook.py backend/host_access.py backend/live_modules.py backend/portal_service.py backend/records24.py backend/upgrade_live.py docs/USLP24_API.md docs/USLP_RELEASE_24.md frontend/academic_progress.py frontend/academic_services.py tests/test_records24.py
git diff --cached --stat
git diff --cached --check
git diff --cached
```

After reviewing the diff and testing, commit and push to your intended current branch.

```powershell
git commit -m "Integrate reviewed results, registration, exams, finance and academic tools"
git push origin HEAD
```

If Git reports a divergence, stop and reconcile with your team. Do not force push.
