# Release 23 · API supplement

Use the existing HTTPS base and JSON client. GET /health is public. For desktop operations send Authorization Bearer from login and Content-Type application/json. Use snapshot.actions to discover available operations. These are additive. The existing docs/LIVE-API.md describes the previous routes. Dates use ISO timestamps with UTC offsets. Numeric identifiers are JSON integers. The first two handler arguments are injected by the service.

| POST route | JSON fields in Python signature notation | Response |
|---|---|---|
| /academic_progress | {} | items with mean_published_percent, lessons_completed and counts |
| /add_recommendation | enrollment_id, recommendation, state, follow_up=None | id |
| /admin_health | {} | postgres_version, database_bytes, server_time, due_jobs |
| /admin_summary | {} | active_students, active_lecturers, active_courses, active_enrollments, pending_requests |
| /advising_history | limit=100, offset=0 | items of recommendations |
| /available_surveys | limit=100, offset=0 | items of survey questions |
| /calendar_events | semester_id, limit=100, offset=0, kind=None | items of visible events |
| /cancel_calendar_event | id, version | id, version, title, offering_id, published |
| /cancel_registration | id | id, state |
| /change_password | current_password, new_password | sign_in_again |
| /configure_assignment | assignment_id, version, allow_resubmit, allow_late, closed | id, version |
| /confirm_import | kind, data, confirmation | kind, imported |
| /create_survey | title, questions, opens_at, closes_at, minimum_responses, offering_id=None | id |
| /decide_registration | id, decision, reason | id, state and enrollment_id on approval |
| /export_csv | kind | kind, count, csv |
| /finance_report | semester_id | items of charges, payments and balance by currency |
| /lecturer_check_in | class_session_id | teaching log row |
| /lecturer_check_out | class_session_id, explanation=None | teaching log row |
| /link_assignment | assignment_id, version, max_marks, assessment_id=None | id, version, assessment_id |
| /list_exams | semester_id, limit=100, offset=0 | items of visible exams |
| /my_registrations | limit=100, offset=0 | items with decisions |
| /notification_summary | {} | total, unread |
| /preview_import | kind, data | total, sample, errors and confirmation if valid |
| /publish_calendar_event | id, version | id, version, published |
| /registration_options | limit=100, offset=0 | items of open offerings with seats |
| /registration_queue | limit=100, offset=0 | items of pending requests |
| /request_registration | offering_id | id, state |
| /resubmit_work | id, version, answer, file=None | id, version |
| /save_calendar_event | semester_id, kind, title, starts_at, ends_at, venue='', offering_id=None | id, version, published |
| /save_submission_grade | id, version, points, assessment_version | id, saved |
| /schedule_announcement | offering_id, title, message, due_at | id, due_at |
| /schedule_exam | semester_id, offering_id, title, starts_at, ends_at, venue | id, version, published |
| /search_portal | query, limit=50, offset=0 | items of kind, id and title |
| /set_registration_window | offering_id, opens_at, closes_at, capacity | window row |
| /submission_history | id | previous attempts with answer and filename |
| /submission_report | assignment_id | id, eligible, submitted, outstanding, reviewed |
| /submit_survey | id, ratings | accepted |
| /survey_summary | id | items of per-question aggregates |
| /teaching_history | limit=100, offset=0 | items of assigned classes and times |

## Examples and sequencing

Examples use fictional IDs. Replace them with values from the response. Errors return an error field. 400 invalid input, 401 sign-in required, 403 denied, 404 missing, 409 stale or unavailable record, 413 oversized and 503 database/service unavailable. A scoped record may appear unavailable. Never assume a 409 means success.

| POST action | Request | Illustrative response |
|---|---|---|
| set_registration_window | `{"offering_id":42,"opens_at":"2027-01-01T00:00:00Z","closes_at":"2027-02-01T00:00:00Z","capacity":40}` | Window with opening and closing timestamps and capacity |
| request_registration | `{"offering_id":42}` | `{"id":18,"state":"pending"}` |
| decide_registration | `{"id":18,"decision":"approve","reason":"Eligibility checked"}` | `{"id":18,"state":"approved","enrollment_id":91}` |
| schedule_exam | `{"semester_id":3,"offering_id":42,"title":"Final","venue":"Room 3","starts_at":"2027-04-03T09:00:00Z","ends_at":"2027-04-03T11:00:00Z"}` | `{"id":9,"version":1,"published":false}` |
| publish_calendar_event | `{"id":9,"version":1}` | `{"id":9,"version":2,"published":true}` |
| notification_summary | `{}` | `{"total":12,"unread":1}` |
| link_assignment | `{"assignment_id":5,"version":1,"max_marks":50}` | `{"id":5,"version":2,"assessment_id":7}` |
| save_submission_grade | `{"id":16,"version":1,"points":45,"assessment_version":"CURRENT_SHEET_HASH"}` | `{"id":7,"saved":1}` |
| submit_survey | `{"id":3,"ratings":[4,5]}` | `{"accepted":true}` |
| submit_qr_attendance | `{"token":"PERSONALCODE"}` | `{"attendance_id":79,"status":"present"}` |

### Contract details

* Registration review accepts approve or reject. For withdrawals retain withdraw_enrollment. Calendar kinds are event, deadline, holiday and exam. Publish checks exams against existing bookings. Changes to assignments of rooms or students after publication require rechecking. Cancel and recreate to replace events.
* Course announcement delivery includes administrators, assigned lecturers and enrolled students. Student recommendations use open, follow_up or resolved and contain no private staff notes. Survey questions are strings. Each rating is an integer from 1 through 5. Choose minimum_responses of at least two. Search covers visible resources, classes and notification titles. Use academic_records for students, courses and enrolments.
* create_resource and update_resource accept PDF attachments. submit_work and resubmit_work accept PDF or DOCX. Send file as {"filename":"answer.pdf","base64":"..."} with 5 MiB maximum decoded bytes. Supply a nonempty answer or a short attachment description. Resubmission replaces the current answer and file. Send the complete file again. Previous answers are retained. Default late and resubmission permissions are off. Configure booleans explicitly. Link to an existing draft assessment using assessment_id or omit it to create one. Linked titles and deadlines cannot be changed independently. Read assessment_sheet.version before saving points, refresh the sheet after each save, then publish_results. Stored marks are percentages to two decimal places. No institutional GPA, grade bands or rankings are inferred.
* The optional GET /attendance/verify page reads the fragment from the QR URL. The browser posts username, password and QR token to the same path with its exact configured Origin. The response has code and expires_at. It contains no desktop session token. Desktop submit_qr_attendance uses the personal code. A shared QR token cannot complete a phone-required session.
* Import data is a CSV string with a header and 1–200 rows. Maximum 250,000 characters and 512 KiB per JSON request. Use the exact field names below. Preview and confirm send identical kind and data. The confirmation is account-bound, valid for ten minutes, single-use. The preview checks structure, primary identifiers and basic relationships. The database applies remaining constraints at confirmation and rolls back the entire batch on failure. Raw grades cannot be imported. Export summaries support students, courses and enrollments.

- students — `number,programme,first_name,last_name,email,study_level,admitted_on,gender,phone_number`
- lecturers — `staff_number,first_name,last_name,department_id,email,phone_number,gender`
- courses — `code,title,department,credits,lessons`
- enrollments — `student,offering`
