# Group Three • Release 26 | Installation and frontend handover

Built for the supplied Group3 (8) Release 25 checkout. This is a local candidate. It leaves your team network, accounts, existing student IDs, assignment records and official grading rules in place. Apply to your existing database only on the host. The optional rehearsal script is kept compatible for groups who already use it.

## Host • VS Code PowerShell

Save install_uslp26.py in Downloads. Open the existing project directory beside main.py. Save editor changes and stop the host. Resolve any Git conflicts first. Keep a verified private database backup outside the repo. Run one line at a time. Stop at the first failure.

```powershell
git status
python -m backend.check_release
python -m backend.secure_backup "$HOME\USLP-Backups"
python "$HOME\Downloads\install_uslp26.py" --check
python "$HOME\Downloads\install_uslp26.py" --apply
python -m unittest discover -s tests
python -m backend.upgrade26
python -m backend.check_release
ipconfig
$address = Read-Host "Backend laptop IPv4 address"
python -m backend.host_gui --host $address --port 8765
```

If the browser renamed the file, adjust the path. The first check_release verifies the existing R24 foundation. It may still print Release 24 after the upgrade. The new check is a live sign-in followed by a Release 26 read. The installer checks all target files before writing and saves changed originals under your home folder. It does not run SQL. The owner command uses the saved connection, asks for the exact displayed database name and the PostgreSQL owner login. It applies 26_team.sql and grants together in one transaction. Never run the SQL alone. No second database or new service account is required. No additional pip package is needed on a working Release 25 machine.

The patch adds three tables (academic_classes, class_memberships, team_events), extends reminder_jobs, and adds triggers, indexes and a restricted function. A 58-table core will now have 61 core tables plus the existing catalogue. Earlier assessment counts, diagrams and reports remain historical. The old exam-only 05_tests.sql expects 58 before the new upgrade. Do not run it on the team database. Recheck 06_inventory.sql and include the updated design before submitting. If rolling back after a successful migration, stop the host, preserve new writes and coordinate recovery of matching code and database from verified backups. Do not drop the tables. Old delivery code could send a cancelled job.

## Two-computer acceptance

Leave the host running. In another terminal use the actual profile path printed by the host. Give each teammate that public profile and the updated Git project. Keep PostgreSQL credentials, private keys and uploads on the host. Frontend users install only frontend/requirements.txt. No migration on teammate computers.

```powershell
python .\check_team26.py --login
```

If the saved profile is outdated, explicitly select the current file.

```powershell
python .\check_team26.py "$HOME\Downloads\portal-team.json" --login
python .\main.py --profile "$HOME\Downloads\portal-team.json"
```

A TCP timeout means check the actual adapter IP, port, host process and permitted private network route. A certificate error requires the current profile and correct clocks. A 503 means inspect the host PostgreSQL connection and grants. Keep TLS verification on. Repeat on both computers with authorised accounts. Verify a roster update from the other machine after refresh. Test physical QR scanning with a trusted HTTPS phone origin, one valid check-in and a rejected repeat. Login success alone cannot establish synchronisation.

## Staff GUI

Open Academic tools → Class allocation. Live staff with class read permissions see the directory. Use New class, select programme and semester, enter name and capacity. Select a row → View students → Add student. Transfer requires another active class in the same programme and semester and a reason. Remove ends membership and retains history. Archive is limited to empty classes. Class allocation does not automatically enrol someone in modules. QR check-in still needs a valid offering enrolment. Existing imported class_lists retain source evidence and are not silently converted. New classes start empty. Use the confirmed roster for allocations.

Only class management is newly wired in the GUI. The other new actions are available through the authenticated API for frontend integration. UI controls must check portal.actions and refresh after successful changes. Use the existing background task approach, preserve typed values on errors and never replay an uncertain write automatically.

## Request and response conventions

Use portal.request(action, **fields) over the existing HTTPS connection. Authenticated HTTP uses POST /action with a Bearer session token and JSON object body. The signature table below lists actual field names. Omit defaults, serialize Python None as JSON null and booleans as JSON true/false. Lists return items and next_offset, null on the last page. Default limit 100, maximum 200. IDs are positive internal integers. term_id means semester_id. start is inclusive and end exclusive, with ISO timestamps and offsets. Unknown fields fail validation. Errors use an error string. Expect 400 for input, 401 for sign-in, 403 for denied actions, 404 for unknown actions, 409 for lost updates or unavailable scoped records, and 503 for server/database problems. Some database constraints also return 400. Refresh before retrying a write.

Illustrative JSON with fictional IDs:

```json
{"name":"BSEM A","programme_id":1,"term_id":2,"capacity":35}
```

POST /create_class returns an object such as `{"id":7,"version":1}`. Capacity is required. Use list_classes for members, available seats and versions. get_class_details takes `{"class_id":7}`. Registration staff need students.view and enrollments.view. Academic management controls class changes. Enrolment create and update control membership changes. Use class_students to obtain membership_id and version. The membership ID is its immutable version because each transfer ends one row and creates another. A stale or ended membership is rejected. The student_id for add_class_student is the numeric key from eligible_class_students. Never use roster position. Programme and term cannot be changed by editing a class.

- POST /add_class_student accepts `{"class_id":7,"student_id":12,"version":1}`. The version comes from the class. Example result `{"id":43,"student_id":12,"version":43,"state":"active"}`.
- POST /transfer_class_student accepts `{"membership_id":43,"destination_class_id":8,"version":43,"reason":"Approved timetable change"}`. Returns the new membership ID, previous_membership, student_id, version and state. A failed transfer rolls back the removal. Batch allocation accepts 1 to 100 distinct IDs atomically. Students use my_classes for their own history. Class membership history can block hard deletion. Deactivate historical records instead.
- Access changes require Super Administrator plus roles.manage. Read get_user_roles.version or list_roles.version (the sorted permission ID array). Send the exact version back. update_role_permissions takes the full desired permission_ids array. Only Administrator and Registrar assignments on eligible active staff accounts can change. The restricted function refuses self-assignment, Super Administrator modifications, account types linked to students or lecturers, and removal of the last role. Editable grants are limited to finance.manage, notifications.send, academics.manage, courses.manage, attendance.record, attendance.correct, students.create, students.update, enrollments.create and enrollments.update. Existing owner-only recovery is retained. Role changes invalidate affected sessions. Do not create a new super user through SQL shortcuts.
- Teaching document_id means teaching resource ID. version_id is the document_history ID. Only authorised course managers or assigned teaching staff can read versions. download_document_version returns filename and base64. restore_document_version uses expected_version from the resource and sets the same resource to an unpublished draft with an incremented version. The earlier files remain in history. Republish intentionally. Student restore_submission_version creates a new attempt under existing resubmission, feedback, deadline, grading and ownership rules. It is a submission, not an unpublished draft.
- Audit readers see redacted operation fields and can filter by operation and time. operation_details uses operation_id. team_history contains supplemental events. Existing audit_log provides row changes. export_activity_report requires audit.view plus audit.export, an initially unassigned owner-controlled grant. CSV export requires both timestamps and at most 1,000 events. Only committed events are reported. Failed request forensics are outside this release.
- QR history is scoped to staff or assigned lecturers. qr_checkin_report includes non-scanners with missing_qr and the recorded attendance status. qr_session_summary counts present, late, absent, excused, QR and non-QR marks. Students see their own student_qr_history. Missing check-in does not imply absence. The database holds the current window per session. Rejected scan attempts and previous token rotations are not reconstructed.
- Use existing schedule_announcement. Retrieve pending, overdue, sent, blocked or cancelled jobs. Edit/cancel requires the job revision returned as version. Only authors with ongoing offering access or authorised academic managers can manage these. retry_notification only requeues blocked jobs. Delivery is atomic within PostgreSQL. The current audience is active administrators, assigned lecturers and enrolled student accounts. deadline_delivery_history returns job events from installation onward. notification_delivery_summary returns state and delivered_count for successfully inserted portal messages. Null means unknown or not sent. No email/SMS receipts are implied. Underlying database errors defer the batch for another attempt.

## Verification and delivery

See TEAM26_TESTS.txt. Verified on an isolated PostgreSQL restore, including a race for one seat and five loopback sign-ins. No test modified the live laptop. Validate the actual network, real phone, cross-user privacy and owner-approved role policy before deployment. Check any historical data, especially if a student changes programme while assigned to a class. No official grading policy changed.

After review stage the source files listed by the installer, not the installer or ZIP. Inspect git diff --cached --stat and git status. Keep private backups and host profiles outside Git. Commit and push to the agreed integration branch. The ZIP review folder contains the same files for comparison, not a whole application.


## All new authenticated operations

|Action|Fields in Python signature order|Type|
|---|---|---|
| POST /access_catalogue | `{}` | Read |
| POST /activity_summary | `start=None, end=None, operation=None, limit=100, offset=0` | Read |
| POST /add_class_student | `class_id, student_id, version` | Change |
| POST /archive_class | `id, version` | Change |
| POST /assign_user_role | `user_id, role_id, version, reason` | Change |
| POST /bulk_allocate_students | `class_id, student_ids` | Change |
| POST /cancel_scheduled_announcement | `job_id, version, reason` | Change |
| POST /class_history | `student_id, limit=100, offset=0` | Read |
| POST /class_statistics | `class_id` | Read |
| POST /class_students | `class_id, limit=100, offset=0` | Read |
| POST /create_class | `programme_id, term_id, name, capacity` | Change |
| POST /deadline_delivery_history | `job_id, limit=100, offset=0` | Read |
| POST /document_history | `document_id, limit=100, offset=0` | Read |
| POST /document_version_details | `document_id, version_id` | Read |
| POST /download_document_version | `document_id, version_id` | Read |
| POST /edit_class | `class_id, version, name, capacity` | Change |
| POST /edit_scheduled_announcement | `job_id, version, due_at, title, message` | Change |
| POST /eligible_class_students | `class_id, limit=100, offset=0, query=''` | Read |
| POST /export_activity_report | `start, end, operation=None, format='csv'` | Read |
| POST /get_class_details | `class_id` | Read |
| POST /get_user_roles | `user_id` | Read |
| POST /list_classes | `limit=100, offset=0, term_id=None, query=''` | Read |
| POST /list_permissions | `limit=100, offset=0` | Read |
| POST /list_roles | `limit=100, offset=0` | Read |
| POST /list_scheduled_announcements | `offering_id=None, state=None, limit=100, offset=0` | Read |
| POST /my_classes | `limit=100, offset=0` | Read |
| POST /notification_delivery_summary | `job_id` | Read |
| POST /operation_details | `operation_id` | Read |
| POST /operation_history | `limit=100, offset=0, start=None, end=None, operation=None` | Read |
| POST /qr_attendance_history | `offering_id=None, start=None, end=None, limit=100, offset=0` | Read |
| POST /qr_checkin_report | `class_session_id, missing_only=False, limit=100, offset=0` | Read |
| POST /qr_session_history | `limit=100, offset=0` | Read |
| POST /qr_session_summary | `class_session_id` | Read |
| POST /remove_class_student | `membership_id, version, reason` | Change |
| POST /remove_user_role | `user_id, role_id, version, reason` | Change |
| POST /restore_document_version | `document_id, version_id, expected_version, reason` | Change |
| POST /restore_submission_version | `submission_id, version, previous_version, reason` | Change |
| POST /retry_notification | `job_id, version` | Change |
| POST /role_change_history | `user_id=None, role_id=None, limit=100, offset=0` | Read |
| POST /student_qr_history | `student_id=None, limit=100, offset=0` | Read |
| POST /team_history | `limit=100, offset=0` | Read |
| POST /team_status | `{}` | Read |
| POST /transfer_class_student | `membership_id, destination_class_id, version, reason` | Change |
| POST /update_role_permissions | `role_id, permission_ids, version, reason` | Change |
