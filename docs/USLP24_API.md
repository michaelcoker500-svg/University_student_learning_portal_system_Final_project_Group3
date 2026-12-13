# USLP 24 | Frontend integration and API reference
Use the existing frontend.portal_client.Portal. The desktop sends HTTPS JSON to POST /<action>. Call login then use the session bearer token. GET /health is public. POST /login and /activate_invitation precede sign-in. /attendance/verify is for the configured mobile origin only. Use the current snapshot to gate features and the server to enforce access. The service keeps API version 1. A healthy service alone does not confirm a successful dashboard query.

Pass named JSON fields only. A default after = means the field may be omitted. Use positive integer IDs from the relevant response and preserve version values. Use ISO dates, timezone-aware timestamps, decimal strings for entered financial amounts and weights, JSON booleans and a reason for decisions. Status 200 returns a JSON object. Typical error bodies have an error string. Treat 400 as validation, 401 as expired session, 403 as forbidden, 404 as unavailable, 409 as conflicting data, 413 as too large and 503 as service/database failure. Refresh before repeating an unconfirmed write.

## New operations

Academic lists return an items array. Request up to 200 records with limit and offset. A missing weighted_percent means a result is still pending. A blank grade point or GPA is not zero. A payment receipt is a single object. Previous file returns filename and base64. A successful mutation returns id and applicable state, version or result fields. The existing gradebook now also returns approved with enrollment_id, grade, earned and percentage for the institution or own scope.

| Action | JSON fields | Scope or usage |
|---|---|---|
| `/previous_file` | `submission_id, version` | Scoped submission history reader |
| `/list_prerequisites` | `limit=100, offset=0` | Signed-in user |
| `/my_drops` | `limit=100, offset=0` | Linked student only |
| `/drop_queue` | `limit=100, offset=0` | Staff with enrolment view and update |
| `/weight_sheet` | `limit=100, offset=0` | Assigned active lecturer or institutional grades permission |
| `/result_candidates` | `limit=100, offset=0` | Assigned active lecturer or institutional grades permission |
| `/result_queue` | `limit=100, offset=0` | Institutional grades staff. Reviewers must be independent. |
| `/transcript` | `limit=100, offset=0` | Own or institutional grade records |
| `/credit_summary` | `limit=100, offset=0` | Own or institutional grade records |
| `/performance_report` | `limit=100, offset=0` | Institutional grades staff. Reviewers must be independent. |
| `/exam_roster` | `limit=100, offset=0` | Staff with academics.manage |
| `/my_clearances` | `limit=100, offset=0` | Linked student only |
| `/survey_directory` | `limit=100, offset=0` | Staff with academics.manage |
| `/payment_receipt` | `payment_id` | Own ledger or finance manager |
| `/payment_schedule` | `limit=100, offset=0` | Own ledger or finance manager |
| `/teaching_report` | `limit=100, offset=0` | Staff with academics.manage |
| `/archived_resources` | `limit=100, offset=0` | Academic manager or assigned lecturer |
| `/edit_calendar_draft` | `id, version, title, starts_at, ends_at, venue` | Staff with academics.manage |
| `/add_prerequisite` | `course_id, required_course, reference` | Staff with academics.manage |
| `/remove_prerequisite` | `id` | Staff with academics.manage |
| `/request_drop` | `enrollment_id, reason` | Linked student only |
| `/decide_drop` | `id, decision, reason` | Staff with enrolment view and update |
| `/set_weight` | `assessment_id, weight` | Assigned active lecturer or institutional grades permission |
| `/propose_result` | `enrollment_id, percentage, rule_reference, grade_points=null, include_in_gpa=false` | Assigned active lecturer or institutional grades permission |
| `/propose_pass` | `enrollment_id, rule_reference, reason` | Institutional grades staff. Reviewers must be independent. |
| `/decide_result` | `id, decision, reason` | Institutional grades staff. Reviewers must be independent. |
| `/set_clearance` | `exam_id, enrollment_id, eligible, reason` | Staff with academics.manage |
| `/allocate_payment` | `payment_id, charge_id, amount` | Finance manager |
| `/add_installment` | `charge_id, due_on, amount, reference` | Finance manager |
| `/explain_teaching` | `class_session_id, explanation` | Assigned lecturer with attendance.record |
| `/review_teaching` | `id, decision, reason` | Staff with academics.manage |
| `/archive_resource` | `id, version` | Academic manager or assigned lecturer |
| `/restore_resource` | `id, version` | Academic manager or assigned lecturer |

## Example exchange

These are illustrative IDs. Select the intended live records from the API. Never submit a test award on real records.

1. POST /weight_sheet with `{"limit":50,"offset":0}`. A row includes assessment_id, offering_id, course_code, semester_name, title, published and weight. POST /set_weight with `{"assessment_id":41,"weight":"40"}` returns `{"id":41,"weight":"40"}`. Set remaining approved weights separately.
2. POST /result_candidates with `{}`. A sample row is `{"enrollment_id":88,"student_number":"T-01","course_code":"QA","offering_id":34,"semester_name":"Semester 1","assessments":2,"published_marks":2,"total_weight":"100.00","weighted_percent":"78.00"}`.
3. POST /propose_result with `{"enrollment_id":88,"percentage":"78.00","rule_reference":"Training only","include_in_gpa":false}`. The response looks like `{"id":9,"grade":"A-","percentage":"78.00","division":"Distinction","state":"pending"}`. The server recalculates from published marks. For an authorised included attempt, enter grade_points and set include_in_gpa to true.
4. A different authorised reviewer loads /result_queue and sends /decide_result with `{"id":9,"decision":"approve","reason":"Checked marks and approved rules"}`. Reply `{"id":9,"state":"approved"}`. The alternative decision is reject. Use the same decision vocabulary for drops and teaching reviews.
5. POST /transcript and /credit_summary with `{}`. Use the returned semester totals. A student without approvals receives `{"items":[]}`. Use /gradebook approved entries to join an award to an enrolment by enrollment_id.
6. Existing /send_notification takes `{"recipient_id":42,"title":"Office hours","message":"Please check the timetable."}` and returns an id. It is now advertised for permitted staff. /notifications returns items and unread. Use the selected account ID, never a lecturer or student primary key.

## Other POST actions

This inventory was generated from the supplied service registrations. Presence here does not imply that every account may invoke the action. See the earlier release documentation for detailed record formats.

| Action | JSON fields |
|---|---|
| `/academic_progress` | POST an empty object |
| `/academic_records` | `resource, query='', id=null, limit=50, offset=0` |
| `/activate_invitation` | `username, activation_code, password` |
| `/add_course` | `code, title, department, credits, lessons` |
| `/add_department` | `code, name` |
| `/add_enrollment` | `student, offering` |
| `/add_lecturer` | `staff_number, first_name, last_name, department_id, email, phone_number, gender` |
| `/add_recommendation` | `enrollment_id, recommendation, state, follow_up=null` |
| `/add_semester` | `name, year, start, end` |
| `/add_student` | `number, name=null, programme=null, first_name=null, last_name=null, email, study_level, admitted_on, gender=null, phone_number` |
| `/add_year` | `name, start, end` |
| `/admin_health` | POST an empty object |
| `/admin_summary` | POST an empty object |
| `/advising_history` | `limit=100, offset=0` |
| `/assessment_sheet` | `assessment_id` |
| `/assign_lecturer` | `lecturer, offering` |
| `/attendance/verify` | `username, password, token` |
| `/attendance_changes` | `attendance_id, limit=100, offset=0` |
| `/attendance_eligible` | `class_session_id, limit=100, offset=0` |
| `/attendance_offerings` | `filters=null, limit=100, offset=0` |
| `/attendance_register` | `filters=null, status=null, limit=100, offset=0` |
| `/attendance_reports` | `group_by='offering', filters=null, limit=100, offset=0` |
| `/attendance_sessions` | `filters=null, limit=100, offset=0` |
| `/attendance_snapshot` | `class_session_id=null, limit=50` |
| `/audit_log` | `limit=50, offset=0` |
| `/available_surveys` | `limit=100, offset=0` |
| `/calendar_events` | `semester_id, limit=100, offset=0, kind=null` |
| `/cancel_calendar_event` | `id, version` |
| `/cancel_registration` | `id` |
| `/change_password` | `current_password, new_password` |
| `/change_schedule` | `id, version, topic=null, starts_at=null, ends_at=null, room=null, cancelled=false` |
| `/close_qr_session` | `class_session_id` |
| `/complete_lesson` | `id, expected` |
| `/configure_assignment` | `assignment_id, version, allow_resubmit, allow_late, closed` |
| `/confirm_import` | `kind, data, confirmation` |
| `/correct_attendance` | `attendance_id, status, reason, version` |
| `/create_assessment` | `offering_id, title, due_on` |
| `/create_class_session` | `offering_id, starts_at, ends_at, topic` |
| `/create_resource` | `kind, offering_id, title, instructions, published=false, due_at=null, file=null` |
| `/create_survey` | `title, questions, opens_at, closes_at, minimum_responses, offering_id=null` |
| `/deactivate_student` | `id` |
| `/decide_registration` | `id, decision, reason` |
| `/delete_course` | `id` |
| `/delete_enrollment` | `id` |
| `/delete_student` | `id` |
| `/download_coursework` | `kind, id` |
| `/edit_course` | `id, code, title, department, credits, lessons, version` |
| `/edit_lecturer` | `id, version, staff_number, first_name, last_name, department_id, email, phone_number, gender, is_active` |
| `/edit_student` | `id, name=null, programme=null, version=null, first_name=null, last_name=null, gender=null, email, study_level, admitted_on, phone_number` |
| `/export_csv` | `kind` |
| `/fee_balances` | `limit=100, offset=0` |
| `/fee_options` | POST an empty object |
| `/finance_report` | `semester_id` |
| `/get_lecturer` | `id` |
| `/gradebook` | POST an empty object |
| `/invite_account` | `role, profile_id, username` |
| `/lecturer_check_in` | `class_session_id` |
| `/lecturer_check_out` | `class_session_id, explanation=null` |
| `/link_assignment` | `assignment_id, version, max_marks, assessment_id=null` |
| `/list_accounts` | `limit=100, offset=0` |
| `/list_exams` | `semester_id, limit=100, offset=0` |
| `/list_fee_structures` | `limit=100, offset=0` |
| `/list_fees` | `limit=100, offset=0` |
| `/list_lecturers` | POST an empty object |
| `/list_resources` | `kind, limit=100, offset=0` |
| `/list_role_permissions` | `limit=100, offset=0` |
| `/list_submissions` | `limit=100, offset=0` |
| `/list_timetable` | `limit=100, offset=0` |
| `/login` | `username, password` |
| `/logout` | POST an empty object |
| `/mark_notifications_read` | `id=null, all=false` |
| `/my_registrations` | `limit=100, offset=0` |
| `/notification_summary` | POST an empty object |
| `/notifications` | `limit=50, offset=0` |
| `/offer_course` | `course, semester` |
| `/open_qr_session` | `class_session_id, present_minutes, token_minutes` |
| `/preview_import` | `kind, data` |
| `/publish_calendar_event` | `id, version` |
| `/publish_results` | `assessment_id, version` |
| `/reactivate_student` | `id` |
| `/record_attendance` | `class_session_id, marks` |
| `/record_fee` | `student_id, semester_id, kind, amount, currency, reference, description` |
| `/refresh_qr_token` | `class_session_id, token_minutes` |
| `/registration_options` | `limit=100, offset=0` |
| `/registration_queue` | `limit=100, offset=0` |
| `/request_registration` | `offering_id` |
| `/resubmit_work` | `id, version, answer, file=null` |
| `/reverse_fee` | `id, reference, reason` |
| `/review_work` | `id, version, feedback` |
| `/save_calendar_event` | `semester_id, kind, title, starts_at, ends_at, venue='', offering_id=null` |
| `/save_fee_structure` | `category, amount, currency, programme_id=null, semester_id=null, id=null, version=null` |
| `/save_marks` | `assessment_id, version, marks` |
| `/save_submission_grade` | `id, version, points, assessment_version` |
| `/schedule_announcement` | `offering_id, title, message, due_at` |
| `/schedule_class` | `offering_id, topic, starts_at, ends_at, room` |
| `/schedule_exam` | `semester_id, offering_id, title, starts_at, ends_at, venue` |
| `/search_portal` | `query, limit=50, offset=0` |
| `/send_notification` | `recipient_id, title, message` |
| `/set_account_active` | `id, version, active` |
| `/set_registration_window` | `offering_id, opens_at, closes_at, capacity` |
| `/snapshot` | POST an empty object |
| `/student_attendance_history` | `student_id, filters=null, limit=100, offset=0` |
| `/student_gender_options` | POST an empty object |
| `/submission_history` | `id` |
| `/submission_report` | `assignment_id` |
| `/submit_qr_attendance` | `token` |
| `/submit_survey` | `id, ratings` |
| `/submit_work` | `assignment_id, answer, file=null` |
| `/survey_summary` | `id` |
| `/teaching_history` | `limit=100, offset=0` |
| `/teaching_offerings` | POST an empty object |
| `/update_resource` | `id, version, kind, title, instructions, published, due_at=null, file=null` |
| `/withdraw_enrollment` | `id` |
