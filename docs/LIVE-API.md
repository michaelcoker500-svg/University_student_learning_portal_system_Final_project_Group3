# Group Three · Live portal handover

## What changed

The uploaded backup has a numeric internal key in uslp.students.student_number and a text official ID in uslp.students.student_id. The compatibility view reverses the column labels. Older writes targeted a combined name, and a join mixed the two key types. The service now writes the complete profile atomically and uses the correct internal key for enrolments, linked accounts and profiles. The desktop starts with ascending numeric roster positions. Do not reset the identity sequence to the number of students.

The combined host launcher checks the directory and uses the current HTTPS connection profile. A saved client profile may still point to a previous address. The database service grants now cover lecturer changes and the new operations. See START-LIVE.md for installation and user steps.

The upgrade adds teaching resources, student submissions, coursework files, fee structures, ledger entries and single-use account invitations. Existing class sessions gain room, cancellation and revision fields. It uses the existing attendance, QR, grades, academic terms, roles, enrolments and audit structures. A schedule conflict check applies to the offering, lecturer and room. Classes with QR or attendance history cannot be rescheduled.

## Connection contract

Use frontend.portal_client.Portal with the host-issued profile. The base URL is https://HOST_IP:8765. GET /health checks the database directory and returns `{"status":"ok","api_version":1}`. All operations below use POST with a JSON object and Content-Type application/json. Supply Authorization Bearer followed by the session token for every action except login and activate_invitation. Login returns a token valid for up to eight hours. Logout and service restart invalidate sessions. The QR field token belongs in the request body and is separate from the login token.

Fields shown with defaults can be omitted at transport level. The server still requires complete student details for new records. Send programme as its integer identifier, first_name, last_name, gender, email, phone_number, study_level and admitted_on with number. On edit supply id and the latest version from the snapshot. Dates use YYYY-MM-DD. Session and deadline timestamps require a UTC offset. IDs use JSON integers. Do not convert version values. Snapshot returns user, actions, lookups, students, courses and enrollments. Use the relevant actions and role checks when rendering controls. All changes are rechecked on the service.

Common errors return an error string, for example `{"error":"Attendance already recorded. Check your history."}`. Status 400 indicates invalid inputs, 401 requires sign-in, 403 indicates denied access, 404 an unavailable operation or record, 409 a conflict, 413 an oversized request and 503 a service or database problem. After a timeout refresh before retrying a write.

## Current endpoint inventory

### Session and directory

| HTTPS action | JSON fields |
|---|---|
| `POST /login` | `username, password` |
| `POST /activate_invitation` | `username, activation_code, password` |
| `POST /snapshot` | `{}` |
| `POST /audit_log` | `limit=50, offset=0` |
| `POST /student_gender_options` | `{}` |
| `POST /logout` | `{}` |

### Roster, lecturers, courses and enrolments

| HTTPS action | JSON fields |
|---|---|
| `POST /add_student` | `number, name=null, programme=null, first_name=null, last_name=null, email, study_level, admitted_on, gender=null, phone_number` |
| `POST /edit_student` | `id, name=null, programme=null, version=null, first_name=null, last_name=null, gender=null, email, study_level, admitted_on, phone_number` |
| `POST /deactivate_student` | `id` |
| `POST /reactivate_student` | `id` |
| `POST /delete_student` | `id` |
| `POST /add_course` | `code, title, department, credits, lessons` |
| `POST /edit_course` | `id, code, title, department, credits, lessons, version` |
| `POST /delete_course` | `id` |
| `POST /offer_course` | `course, semester` |
| `POST /assign_lecturer` | `lecturer, offering` |
| `POST /add_department` | `code, name` |
| `POST /add_year` | `name, start, end` |
| `POST /add_semester` | `name, year, start, end` |
| `POST /add_enrollment` | `student, offering` |
| `POST /complete_lesson` | `id, expected` |
| `POST /withdraw_enrollment` | `id` |
| `POST /delete_enrollment` | `id` |
| `POST /list_lecturers` | `{}` |
| `POST /get_lecturer` | `id` |
| `POST /add_lecturer` | `staff_number, first_name, last_name, department_id, email, phone_number, gender` |
| `POST /edit_lecturer` | `id, version, staff_number, first_name, last_name, department_id, email, phone_number, gender, is_active` |

### Academic searches and notifications

| HTTPS action | JSON fields |
|---|---|
| `POST /academic_records` | `resource, query="", id=null, limit=50, offset=0` |
| `POST /notifications` | `limit=50, offset=0` |
| `POST /mark_notifications_read` | `id=null, all=false` |
| `POST /send_notification` | `recipient_id, title, message` |

### Attendance and corrections

| HTTPS action | JSON fields |
|---|---|
| `POST /attendance_offerings` | `filters=null, limit=100, offset=0` |
| `POST /attendance_sessions` | `filters=null, limit=100, offset=0` |
| `POST /attendance_eligible` | `class_session_id, limit=100, offset=0` |
| `POST /attendance_register` | `filters=null, status=null, limit=100, offset=0` |
| `POST /student_attendance_history` | `student_id, filters=null, limit=100, offset=0` |
| `POST /attendance_reports` | `group_by="offering", filters=null, limit=100, offset=0` |
| `POST /attendance_snapshot` | `class_session_id=null, limit=50` |
| `POST /attendance_changes` | `attendance_id, limit=100, offset=0` |
| `POST /create_class_session` | `offering_id, starts_at, ends_at, topic` |
| `POST /record_attendance` | `class_session_id, marks` |
| `POST /correct_attendance` | `attendance_id, status, reason, version` |

### QR attendance

| HTTPS action | JSON fields |
|---|---|
| `POST /open_qr_session` | `class_session_id, present_minutes, token_minutes` |
| `POST /refresh_qr_token` | `class_session_id, token_minutes` |
| `POST /submit_qr_attendance` | `token` |
| `POST /close_qr_session` | `class_session_id` |

### Assessment and gradebook

| HTTPS action | JSON fields |
|---|---|
| `POST /gradebook` | `{}` |
| `POST /assessment_sheet` | `assessment_id` |
| `POST /create_assessment` | `offering_id, title, due_on` |
| `POST /save_marks` | `assessment_id, version, marks` |
| `POST /publish_results` | `assessment_id, version` |

### New live operations

| HTTPS action | JSON fields |
|---|---|
| `POST /invite_account` | `role, profile_id, username` |
| `POST /schedule_class` | `offering_id, topic, starts_at, ends_at, room` |
| `POST /change_schedule` | `id, version, topic, starts_at, ends_at, room, cancelled=false` |
| `POST /teaching_offerings` | `{}` |
| `POST /fee_options` | `{}` |
| `POST /review_work` | `id, version, feedback` |
| `POST /list_resources` | `kind, limit=100, offset=0` |
| `POST /list_submissions` | `limit=100, offset=0` |
| `POST /create_resource` | `kind, offering_id, title, instructions, published=false, due_at=null, file=null` |
| `POST /update_resource` | `id, version, kind, title, instructions, published, due_at=null, file=null` |
| `POST /submit_work` | `assignment_id, answer, file=null` |
| `POST /download_coursework` | `kind, id` |
| `POST /list_timetable` | `limit=100, offset=0` |
| `POST /list_fees` | `limit=100, offset=0` |
| `POST /record_fee` | `student_id, semester_id, kind, amount, currency, reference, description` |
| `POST /reverse_fee` | `id, reference, reason` |
| `POST /list_accounts` | `limit=100, offset=0` |
| `POST /list_role_permissions` | `limit=100, offset=0` |
| `POST /set_account_active` | `id, version, active` |
| `POST /fee_balances` | `limit=100, offset=0` |
| `POST /list_fee_structures` | `limit=100, offset=0` |
| `POST /save_fee_structure` | `category, amount, currency, programme_id=null, semester_id=null, id=null, version=null` |

## Workflow examples

The IDs below illustrate the payloads. Use identifiers returned by the running service.

| Operation | Request body | Typical response |
|---|---|---|
| POST /list_resources | `{"kind":"assignment","offset":0,"limit":100}` | `{"items":[]}` when none are visible |
| POST /create_resource | `{"kind":"material","offering_id":17,"title":"Week one","instructions":"Read chapter one","published":true}` | `{"id":5,"version":1}` |
| POST /open_qr_session | `{"class_session_id":19,"present_minutes":5,"token_minutes":10}` | `{"token":"<43-character code>","expires_at":"2026-12-11T12:10:00+00:00"}` |
| POST /submit_qr_attendance | `{"token":"<current code>"}` | `{"attendance_id":32,"status":"present"}` |
| POST /close_qr_session | `{"class_session_id":19}` | `{"absent_added":2}` |
| POST /record_fee | `{"student_id":32,"semester_id":2,"kind":"charge","amount":"50.00","currency":"SLE","reference":"FEE-0001","description":"Lab fee"}` | `{"id":7}` |

Assignments require a due_at timestamp. Files are optional objects with filename and base64 strings, up to 5 MiB decoded. A student can submit once for an active enrolment before the deadline. Teaching staff can post feedback. Marks and publication remain in Gradebook. Read the current assessment sheet before saving or publishing. Each marks entry needs enrollment_id and mark_percent from 0 to 100. Publication exposes the saved marks to the linked students. Attendance corrections need a reason and the mark's current version. Refreshing the QR invalidates the previous code. Close attendance records absent marks for eligible students still unmarked.

## Verified scope

- An isolated PostgreSQL 16 restore contained 50 students, 13 lecturers and 91 courses. The SQL checks returned zero mismatched directory rows, missing profiles, mismatched attendance offerings or duplicate attendance marks. Initial host setup reused the existing group administrator. Running the upgrade twice with a fresh service login succeeded.
- Local HTTPS and offscreen PyQt6 tests covered administrator, lecturer and student sign-in, a numeric 1–50 roster, row 51 on insert, two-client synchronisation, SQL-side updates, student deletion, stale edits, lecturer changes, course assignment, enrolment, withdrawal and lesson progress.
- Tests covered the lecturer dashboard, class overlap rejection, cancellation, a Qt-generated QR decoded through OpenCV, enrolment rejection, QR rotation, student check-in, duplicate rejection and closing. The tests also covered file upload and download, published resources, private submissions, feedback, grading, publication, progress reload, invitation activation, fee posting, balances, reversal and access denials. Temporary test records and logins stayed in disposable databases.
- The supplied 83 project tests passed. Run `python -m unittest discover -s tests` after installing the dependencies. Keep verify_sync.py for isolated database tests because it creates and removes a temporary student and leaves audit records.

## Boundaries

The host laptop, Wi-Fi route and physical webcam still need a local check. The live dialogs cover the operations above. Some preview-only controls, official GPA calculations, transcript certification, automated billing, payment processing and university-wide role editing are outside this release. The manual ledger requires explicit finance.manage permission to post. A fee structure never automatically bills students. The original requirements documents describe proposals. This inventory describes the implemented routes.
