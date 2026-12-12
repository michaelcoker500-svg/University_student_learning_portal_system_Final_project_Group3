# USLP frontend API mapping

Status describes the reviewed source. Mock-tested means a controlled call or field binding was exercised. No live testing. The existing desktop profile provides the host. Refer to LIVE-API.md and USLP_API_DOCUMENTATION.md for field definitions.

| Frontend module | Backend endpoint/operation | HTTP method | Status |
|---|---|---|---|
| academic_services | /academic_progress | POST | Connected in code |
| lecturer_dashboard, integrations | /academic_records | POST | Connected in code |
| portal | /activate_invitation | POST | Connected in code |
| portal | /add_course | POST | Connected in code |
| portal | /add_department | POST | Connected in code |
| portal | /add_enrollment | POST | Connected in code |
| integrations | /add_lecturer | POST | Connected in code |
| academic_services | /add_recommendation | POST | Connected in code |
| portal | /add_semester | POST | Connected in code |
| portal | /add_student | POST | Connected in code |
| portal | /add_year | POST | Connected in code |
| academic_services | /admin_health | POST | Connected in code |
| academic_services | /admin_summary | POST | Connected in code |
| academic_services | /advising_history | POST | Connected in code |
| gradebook, academic_services | /assessment_sheet | POST | Connected in code |
| portal | /assign_lecturer | POST | Connected in code |
| academic_services, integrations | /attendance_changes | POST | Connected in code |
| integrations | /attendance_eligible | POST | Connected in code |
| qr_dialog | /attendance_offerings | POST | Connected in code |
| integrations | /attendance_register | POST | Connected in code |
| reports_analytics, integrations | /attendance_reports | POST | Connected in code |
| qr_dialog, integrations | /attendance_sessions | POST | Connected in code |
| integrations | /attendance_snapshot | POST | Connected in code |
| portal, portal_client | /audit_log | POST | Connected in code |
| academic_services | /available_surveys | POST | Connected in code |
| academic_services | /calendar_events | POST | Connected in code |
| academic_services | /cancel_calendar_event | POST | Mock-tested |
| academic_services | /cancel_registration | POST | Mock-tested |
| academic_services | /change_password | POST | Connected in code |
| live_modules | /change_schedule | POST | Connected in code |
| qr_dialog, qr_portal | /close_qr_session | POST | Connected in code |
| portal | /complete_lesson | POST | Connected in code |
| academic_services | /configure_assignment | POST | Connected in code |
| academic_services | /confirm_import | POST | Connected in code |
| integrations | /correct_attendance | POST | Connected in code |
| gradebook | /create_assessment | POST | Connected in code |
| portal, qr_dialog, integrations | /create_class_session | POST | Connected in code |
| live_modules | /create_resource | POST | Connected in code |
| academic_services | /create_survey | POST | Connected in code |
| portal | /deactivate_student | POST | Connected in code |
| academic_services | /decide_registration | POST | Connected in code |
| portal | /delete_course | POST | Connected in code |
| portal | /delete_enrollment | POST | Connected in code |
| portal | /delete_student | POST | Connected in code |
| live_modules | /download_coursework | POST | Connected in code |
| portal | /edit_course | POST | Connected in code |
| integrations | /edit_lecturer | POST | Connected in code |
| portal | /edit_student | POST | Connected in code |
| academic_services | /export_csv | POST | Connected in code |
| live_modules | /fee_balances | POST | Connected in code |
| live_modules | /fee_options | POST | Connected in code |
| academic_services | /finance_report | POST | Connected in code |
| portal, integrations | /get_lecturer | POST | Connected in code |
| gradebook, portal, lecturer_dashboard, academic_progress, reports_analytics | /gradebook | POST | Connected in code |
| portal_client | /health | GET | Connected in code |
| live_modules | /invite_account | POST | Connected in code |
| qr_dialog | /lecturer_check_in | POST | Connected in code |
| qr_dialog | /lecturer_check_out | POST | Connected in code |
| academic_services | /link_assignment | POST | Connected in code |
| live_modules, portal | /list_accounts | POST | Connected in code |
| academic_services | /list_exams | POST | Connected in code |
| live_modules | /list_fee_structures | POST | Connected in code |
| live_modules, reports_analytics | /list_fees | POST | Connected in code |
| portal, reports_analytics, integrations | /list_lecturers | POST | Connected in code |
| live_modules, reports_analytics | /list_resources | POST | Connected in code |
| live_modules | /list_role_permissions | POST | Connected in code |
| live_modules, reports_analytics | /list_submissions | POST | Connected in code |
| live_modules, reports_analytics | /list_timetable | POST | Connected in code |
| portal_client | /login | POST | Connected in code |
| portal, portal_client | /logout | POST | Connected in code |
| integrations | /mark_notifications_read | POST | Connected in code |
| academic_services | /my_registrations | POST | Mock-tested |
| academic_services | /notification_summary | POST | Connected in code |
| portal, lecturer_dashboard, user_management, integrations | /notifications | POST | Connected in code |
| portal | /offer_course | POST | Connected in code |
| portal, qr_dialog, qr_portal | /open_qr_session | POST | Connected in code |
| academic_services | /preview_import | POST | Connected in code |
| academic_services | /publish_calendar_event | POST | Connected in code |
| gradebook | /publish_results | POST | Connected in code |
| portal | /reactivate_student | POST | Connected in code |
| integrations | /record_attendance | POST | Connected in code |
| live_modules | /record_fee | POST | Connected in code |
| qr_dialog, qr_portal | /refresh_qr_token | POST | Connected in code |
| academic_services | /registration_options | POST | Connected in code |
| academic_services | /registration_queue | POST | Connected in code |
| academic_services | /request_registration | POST | Mock-tested |
| academic_services | /resubmit_work | POST | Connected in code |
| live_modules | /reverse_fee | POST | Connected in code |
| live_modules | /review_work | POST | Connected in code |
| academic_services | /save_calendar_event | POST | Connected in code |
| live_modules | /save_fee_structure | POST | Connected in code |
| gradebook | /save_marks | POST | Connected in code |
| academic_services | /save_submission_grade | POST | Connected in code |
| academic_services | /schedule_announcement | POST | Connected in code |
| live_modules | /schedule_class | POST | Connected in code |
| academic_services | /schedule_exam | POST | Connected in code |
| portal, academic_services | /search_portal | POST | Mock-tested |
| No direct UI | /send_notification | POST | Waiting for backend clarification |
| live_modules | /set_account_active | POST | Connected in code |
| academic_services | /set_registration_window | POST | Connected in code |
| portal_client · student, staff and lecturer dashboards | /snapshot | POST | Connected in code |
| integrations | /student_attendance_history | POST | Connected in code |
| portal | /student_gender_options | POST | Connected in code |
| academic_services | /submission_history | POST | Connected in code |
| academic_services | /submission_report | POST | Connected in code |
| portal, qr_dialog, qr_portal | /submit_qr_attendance | POST | Connected in code |
| academic_services | /submit_survey | POST | Connected in code |
| live_modules | /submit_work | POST | Connected in code |
| academic_services | /survey_summary | POST | Connected in code |
| academic_services | /teaching_history | POST | Connected in code |
| live_modules | /teaching_offerings | POST | Connected in code |
| live_modules | /update_resource | POST | Connected in code |
| portal | /withdraw_enrollment | POST | Connected in code |
| Phone browser, outside PyQt | /attendance/verify | GET and POST | Connected in code |
