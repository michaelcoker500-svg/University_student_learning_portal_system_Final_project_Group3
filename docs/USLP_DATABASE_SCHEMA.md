# Release 23 · Database changes

Run backend.upgrade_live on the existing numbered roster database. It reads database/20_live_modules.sql and database/23_academic_operations.sql within one owner transaction, then grants the configured runtime role access. Never reset internal student keys. The base students.student_number is the numeric foreign key. Display student_number through uslp_portal.students for the official student identifier.

| New uslp table | Purpose |
|---|---|
| registration_windows | Per-offering opening time, closing time and capacity |
| registration_requests | Student and offering, decision, reason, timestamps. One pending request per pair |
| calendar_entries | Versioned semester or offering events and exams. Draft until publication |
| teaching_log | Per assigned lecturer and class check-in/out |
| phone_codes | Hashed personal code, QR hash, user, session, expiry and consumption |
| reminder_jobs | Course audience, author, message, due and sent timestamps |
| operation_history | Actor, action, record key and timestamp for selected operations |
| document_history | Uploaded binary versions, hash, timestamp and uploader for new uploads |
| previous_attempts | Answer and file before each permitted resubmission |
| deadline_deliveries | Deduplication by student account, assignment and deadline |
| advising_notes | Student-visible recommendations by enrolment and author |
| surveys | Rating questions, dates, audience and response threshold |
| survey_participation | One entry per survey and account |
| survey_responses | Ratings with survey ID, separate from participation |
| import_previews | Short-lived confirmation digest, actor and file digest |

Existing users gains login_epoch. QR windows gain phone_required. Teaching resources gain assessment_id, max_marks, allow_resubmit, allow_late and closed. Triggers invalidate logins on account changes, enforce configured capacity for enrolments, and issue personal attendance and fee notifications. Existing enrolments, grades, attendance and notifications remain authoritative. Source migration contains exact types, indexes and foreign keys.

No backfill invents academic data or historic uploads. Existing attachment formats can still be downloaded. New uploads use a narrower file policy. No automatic purge is enabled. Restoring an older source tree alone will not remove database triggers. Use coordinated rollback.
