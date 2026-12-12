# Release 25 API mapping

Source inventory at 15f045c. Frontend references are literal name matches, including menu definitions. Dynamic dispatch can serve actions without a literal caller. Confirm availability using the signed-in snapshot and enforce scope on the host. The backend signature includes internal connection and actor parameters which the client omits. See USLP24_API.md for payload semantics.

Public GET health and POST login and activate_invitation precede the authenticated JSON action protocol. Logout ends the session. Mobile attendance verification uses the configured phone origin. Live contract checks await host access.

| Action | Dispatch module | Handler signature | Frontend references |
|---|---|---|---|
| change_password | backend.portal_service | `current_password, new_password` | academic_services |
| academic_progress | backend.academic_ops | `(c, w)` | academic_services, live_modules, portal, reports_analytics |
| academic_records | backend.academic_reads | `(conn, who, resource, query='', id=None, limit=50, offset=0)` | integrations, lecturer_dashboard |
| add_course | backend.portal_data | `(conn, who, code, title, department, credits, lessons)` | portal, preview |
| add_department | backend.portal_data | `(conn, who, code, name)` | portal, preview |
| add_enrollment | backend.portal_data | `(conn, who, student, offering)` | portal, preview |
| add_installment | backend.academic_ops | `(c, w, charge_id, due_on, amount, reference)` | academic_services |
| add_lecturer | backend.lecturer_api | `(conn, who, staff_number, first_name, last_name, department_id, email, phone_number, gender)` | integrations |
| add_prerequisite | backend.academic_ops | `(c, w, course_id, required_course, reference)` | academic_services |
| add_recommendation | backend.academic_ops | `(c, w, enrollment_id, recommendation, state, follow_up=None)` | academic_services |
| add_semester | backend.portal_data | `(conn, who, name, year, start, end)` | portal, preview |
| add_student | backend.portal_data | `(conn, who, number, name=None, programme=None, *, first_name=None, last_name=None, email, study_level, admitted_on, gender=None, phone_number)` | portal, preview |
| add_year | backend.portal_data | `(conn, who, name, start, end)` | portal, preview |
| admin_health | backend.academic_ops | `(c, w)` | academic_services |
| admin_summary | backend.academic_ops | `(c, w)` | academic_services |
| advising_history | backend.academic_ops | `(c, w, limit=100, offset=0)` | academic_services |
| allocate_payment | backend.academic_ops | `(c, w, payment_id, charge_id, amount)` | academic_services |
| archive_resource | backend.academic_ops | `(c, w, id, version)` | academic_services |
| archived_resources | backend.academic_ops | `(c, w, limit=100, offset=0)` | academic_services |
| assessment_sheet | backend.gradebook | `(conn, who, assessment_id)` | academic_services, gradebook |
| assign_lecturer | backend.portal_data | `(conn, who, lecturer, offering)` | portal, preview |
| attendance_changes | backend.attendance | `(conn, who, attendance_id, limit=100, offset=0)` | academic_services, integrations |
| attendance_eligible | backend.attendance | `(conn, who, class_session_id, limit=100, offset=0)` | integrations |
| attendance_offerings | backend.attendance | `(conn, who, filters=None, limit=100, offset=0)` | qr_dialog |
| attendance_register | backend.attendance | `(conn, who, filters=None, status=None, limit=100, offset=0)` | integrations |
| attendance_reports | backend.attendance | `(conn, who, group_by='offering', filters=None, limit=100, offset=0)` | integrations, reports_analytics |
| attendance_sessions | backend.attendance | `(conn, who, filters=None, limit=100, offset=0)` | integrations, qr_dialog |
| attendance_snapshot | backend.attendance | `(conn, who, class_session_id=None, limit=50)` | integrations |
| audit_log | backend.portal_data | `(conn, who, limit=50, offset=0)` | portal, portal_client |
| available_surveys | backend.academic_ops | `(c, w, limit=100, offset=0)` | academic_services |
| calendar_events | backend.academic_ops | `(c, w, semester_id, limit=100, offset=0, kind=None)` | academic_services |
| cancel_calendar_event | backend.academic_ops | `(c, w, id, version)` | academic_services |
| cancel_registration | backend.academic_ops | `(c, w, id)` | academic_services |
| change_schedule | backend.live_modules | `(conn, who, id, version, topic=None, starts_at=None, ends_at=None, room=None, cancelled=False)` | live_modules |
| close_qr_session | backend.qr_attendance | `(conn, who, class_session_id)` | qr_dialog, qr_portal |
| complete_lesson | backend.portal_data | `(conn, who, id, expected)` | portal, preview |
| configure_assignment | backend.academic_ops | `(c, w, assignment_id, version, allow_resubmit, allow_late, closed)` | academic_services |
| confirm_import | backend.academic_ops | `(c, w, kind, data, confirmation)` | academic_services |
| correct_attendance | backend.attendance | `(conn, who, attendance_id, status, reason, version)` | integrations |
| create_assessment | backend.gradebook | `(conn, who, offering_id, title, due_on)` | gradebook |
| create_class_session | backend.attendance | `(conn, who, offering_id, starts_at, ends_at, topic)` | integrations, portal, qr_dialog |
| create_resource | backend.live_modules | `(conn, who, kind, offering_id, title, instructions, published=False, due_at=None, file=None)` | live_modules |
| create_survey | backend.academic_ops | `(c, w, title, questions, opens_at, closes_at, minimum_responses, offering_id=None)` | academic_services |
| credit_summary | backend.academic_ops | `(c, w, limit=100, offset=0)` | academic_progress, academic_services |
| deactivate_student | backend.portal_data | `(conn, who, id)` | portal, preview |
| decide_drop | backend.academic_ops | `(c, w, id, decision, reason)` | academic_services |
| decide_registration | backend.academic_ops | `(c, w, id, decision, reason)` | academic_services |
| decide_result | backend.academic_ops | `(c, w, id, decision, reason)` | academic_services |
| delete_course | backend.portal_data | `(conn, who, id)` | portal, preview |
| delete_enrollment | backend.portal_data | `(conn, who, id)` | portal, preview |
| delete_student | backend.portal_data | `(conn, who, id)` | portal, preview |
| download_coursework | backend.live_modules | `(conn, who, kind, id)` | live_modules |
| drop_queue | backend.academic_ops | `(c, w, limit=100, offset=0)` | academic_services |
| edit_calendar_draft | backend.academic_ops | `(c, w, id, version, title, starts_at, ends_at, venue)` | academic_services |
| edit_course | backend.portal_data | `(conn, who, id, code, title, department, credits, lessons, version)` | portal, preview |
| edit_lecturer | backend.lecturer_api | `(conn, who, id, version, staff_number, first_name, last_name, department_id, email, phone_number, gender, is_active)` | integrations |
| edit_student | backend.portal_data | `(conn, who, id, name=None, programme=None, version=None, *, first_name=None, last_name=None, gender=None, email, study_level, admitted_on, phone_number)` | portal, preview |
| exam_roster | backend.academic_ops | `(c, w, limit=100, offset=0)` | academic_services |
| explain_teaching | backend.academic_ops | `(c, w, class_session_id, explanation)` | academic_services |
| export_csv | backend.academic_ops | `(c, w, kind)` | academic_services, reports_analytics |
| fee_balances | backend.live_modules | `(conn, who, limit=100, offset=0)` | live_modules |
| fee_options | backend.live_modules | `(conn, who)` | live_modules |
| finance_report | backend.academic_ops | `(c, w, semester_id)` | academic_services |
| get_lecturer | backend.lecturer_api | `(conn, who, id)` | integrations, portal |
| gradebook | backend.gradebook | `(conn, who)` | academic_progress, academic_services, gradebook, lecturer_dashboard, portal, reports_analytics, user_management |
| invite_account | backend.live_modules | `(conn, who, role, profile_id, username)` | live_modules |
| lecturer_check_in | backend.academic_ops | `(c, w, class_session_id)` | qr_dialog |
| lecturer_check_out | backend.academic_ops | `(c, w, class_session_id, explanation=None)` | qr_dialog |
| link_assignment | backend.academic_ops | `(c, w, assignment_id, version, max_marks, assessment_id=None)` | academic_services |
| list_accounts | backend.live_modules | `(conn, who, limit=100, offset=0)` | live_modules, portal |
| list_exams | backend.academic_ops | `(c, w, semester_id, limit=100, offset=0)` | academic_services |
| list_fee_structures | backend.live_modules | `(conn, who, limit=100, offset=0)` | live_modules |
| list_fees | backend.live_modules | `(conn, who, limit=100, offset=0)` | live_modules, reports_analytics |
| list_lecturers | backend.lecturer_api | `(conn, who)` | integrations, portal, reports_analytics |
| list_prerequisites | backend.academic_ops | `(c, w, limit=100, offset=0)` | academic_services |
| list_resources | backend.live_modules | `(conn, who, kind, limit=100, offset=0)` | live_modules, reports_analytics |
| list_role_permissions | backend.live_modules | `(conn, who, limit=100, offset=0)` | live_modules |
| list_submissions | backend.live_modules | `(conn, who, limit=100, offset=0)` | live_modules, reports_analytics |
| list_timetable | backend.live_modules | `(conn, who, limit=100, offset=0)` | live_modules, reports_analytics |
| mark_notifications_read | backend.academic_reads | `(conn, who, id=None, all=False)` | integrations |
| my_clearances | backend.academic_ops | `(c, w, limit=100, offset=0)` | academic_services |
| my_drops | backend.academic_ops | `(c, w, limit=100, offset=0)` | academic_services |
| my_registrations | backend.academic_ops | `(c, w, limit=100, offset=0)` | academic_services |
| notification_summary | backend.academic_ops | `(c, w)` | academic_services |
| notifications | backend.academic_reads | `(conn, who, limit=50, offset=0)` | integrations, lecturer_dashboard, live_modules, portal, user_management |
| offer_course | backend.portal_data | `(conn, who, course, semester)` | portal, preview |
| open_qr_session | backend.qr_attendance | `(conn, who, class_session_id, present_minutes, token_minutes)` | portal, qr_dialog, qr_portal |
| payment_receipt | backend.academic_ops | `(c, w, payment_id)` | academic_services |
| payment_schedule | backend.academic_ops | `(c, w, limit=100, offset=0)` | academic_services |
| performance_report | backend.academic_ops | `(c, w, limit=100, offset=0)` | academic_services |
| preview_import | backend.academic_ops | `(c, w, kind, data)` | academic_services |
| previous_file | backend.academic_ops | `(c, w, submission_id, version)` | academic_services |
| propose_pass | backend.academic_ops | `(c, w, enrollment_id, rule_reference, reason)` | academic_services |
| propose_result | backend.academic_ops | `(c, w, enrollment_id, percentage, rule_reference, grade_points=None, include_in_gpa=False)` | academic_services |
| publish_calendar_event | backend.academic_ops | `(c, w, id, version)` | academic_services |
| publish_results | backend.gradebook | `(conn, who, assessment_id, version)` | gradebook |
| reactivate_student | backend.portal_data | `(conn, who, id)` | portal |
| record_attendance | backend.attendance | `(conn, who, class_session_id, marks)` | integrations |
| record_fee | backend.live_modules | `(conn, who, student_id, semester_id, kind, amount, currency, reference, description)` | live_modules |
| refresh_qr_token | backend.qr_attendance | `(conn, who, class_session_id, token_minutes)` | qr_dialog, qr_portal |
| registration_options | backend.academic_ops | `(c, w, limit=100, offset=0)` | academic_services |
| registration_queue | backend.academic_ops | `(c, w, limit=100, offset=0)` | academic_services |
| remove_prerequisite | backend.academic_ops | `(c, w, id)` | academic_services |
| request_drop | backend.academic_ops | `(c, w, enrollment_id, reason)` | academic_services |
| request_registration | backend.academic_ops | `(c, w, offering_id)` | academic_services |
| restore_resource | backend.academic_ops | `(c, w, id, version)` | academic_services |
| resubmit_work | backend.academic_ops | `(c, w, id, version, answer, file=None)` | academic_services |
| result_candidates | backend.academic_ops | `(c, w, limit=100, offset=0)` | academic_services |
| result_queue | backend.academic_ops | `(c, w, limit=100, offset=0)` | academic_services |
| reverse_fee | backend.live_modules | `(conn, who, id, reference, reason)` | live_modules |
| review_teaching | backend.academic_ops | `(c, w, id, decision, reason)` | academic_services |
| review_work | backend.live_modules | `(conn, who, id, version, feedback)` | live_modules |
| save_calendar_event | backend.academic_ops | `(c, w, semester_id, kind, title, starts_at, ends_at, venue='', offering_id=None)` | academic_services |
| save_fee_structure | backend.live_modules | `(conn, who, category, amount, currency, programme_id=None, semester_id=None, id=None, version=None)` | live_modules |
| save_marks | backend.gradebook | `(conn, who, assessment_id, version, marks)` | gradebook |
| save_submission_grade | backend.academic_ops | `(c, w, id, version, points, assessment_version)` | academic_services |
| schedule_announcement | backend.academic_ops | `(c, w, offering_id, title, message, due_at)` | academic_services |
| schedule_class | backend.live_modules | `(conn, who, offering_id, topic, starts_at, ends_at, room)` | live_modules |
| schedule_exam | backend.academic_ops | `(c, w, semester_id, offering_id, title, starts_at, ends_at, venue)` | academic_services |
| search_portal | backend.academic_ops | `(c, w, query, limit=50, offset=0)` | academic_services, portal |
| send_notification | backend.academic_reads | `(conn, who, recipient_id, title, message)` | academic_services |
| set_account_active | backend.live_modules | `(conn, who, id, version, active)` | live_modules |
| set_clearance | backend.academic_ops | `(c, w, exam_id, enrollment_id, eligible, reason)` | academic_services |
| set_registration_window | backend.academic_ops | `(c, w, offering_id, opens_at, closes_at, capacity)` | academic_services |
| set_weight | backend.academic_ops | `(c, w, assessment_id, weight)` | academic_services |
| snapshot | backend.portal_data | `(conn, who)` | academic_progress, integrations, lecturer_dashboard, portal, portal_client, preview, reports_analytics |
| student_attendance_history | backend.attendance | `(conn, who, student_id, filters=None, limit=100, offset=0)` | integrations |
| student_gender_options | backend.portal_data | `(conn, who)` | portal, preview |
| submission_history | backend.academic_ops | `(c, w, id)` | academic_services |
| submission_report | backend.academic_ops | `(c, w, assignment_id)` | academic_services |
| submit_qr_attendance | backend.qr_attendance | `(conn, who, token)` | portal, qr_dialog, qr_portal |
| submit_survey | backend.academic_ops | `(c, w, id, ratings)` | academic_services |
| submit_work | backend.live_modules | `(conn, who, assignment_id, answer, file=None)` | live_modules |
| survey_directory | backend.academic_ops | `(c, w, limit=100, offset=0)` | academic_services |
| survey_summary | backend.academic_ops | `(c, w, id)` | academic_services |
| teaching_history | backend.academic_ops | `(c, w, limit=100, offset=0)` | academic_services |
| teaching_offerings | backend.live_modules | `(conn, who)` | live_modules |
| teaching_report | backend.academic_ops | `(c, w, limit=100, offset=0)` | academic_services |
| transcript | backend.academic_ops | `(c, w, limit=100, offset=0)` | academic_progress, academic_services |
| update_resource | backend.live_modules | `(conn, who, id, version, kind, title, instructions, published, due_at=None, file=None)` | live_modules |
| weight_sheet | backend.academic_ops | `(c, w, limit=100, offset=0)` | academic_services |
| withdraw_enrollment | backend.portal_data | `(conn, who, id)` | portal, preview |
