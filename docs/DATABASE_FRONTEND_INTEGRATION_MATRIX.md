# Database integration matrix

The union of bundled table DDL and the historical column export contains 58 relations. A current host catalogue was unavailable. Module names indicate source references, including setup and checks. “Integrated, test pending” requires live verification.

| Relation | DDL | Historical export | Classification | Backend references | Integration notes |
|---|---|---|---|---|---|
| academic_sessions | yes | yes | Integrated, test pending | attendance, attendance_setup, attendance_test, gradebook, live_modules, portal_data, portal_service, records24, setup_portal | See API mapping for the corresponding domain workflow. |
| account_invitations | yes | — | Integrated, test pending | host_access, invitations, upgrade_live | See API mapping for the corresponding domain workflow. |
| advising_notes | yes | — | Integrated, test pending | check_release, student_support, upgrade_live | See API mapping for the corresponding domain workflow. |
| assessment_weights | yes | — | Integrated, test pending | check_release, records24, upgrade_live | See API mapping for the corresponding domain workflow. |
| assessments | — | yes | Integrated, test pending | academic_ops, dashboard_events, gradebook, gradebook_grants, live_modules, records24, upgrade_live | See API mapping for the corresponding domain workflow. |
| attendance | yes | yes | Integrated, test pending | academic_ops, attendance, attendance_setup, attendance_test, live_modules, phone_page, portal_service, qr_attendance, records24, setup_portal, student_support, upgrade_live | See API mapping for the corresponding domain workflow. |
| audit_logs | yes | yes | Integrated, test pending | attendance, attendance_setup, attendance_test, portal_data, setup_portal | See API mapping for the corresponding domain workflow. |
| calendar_entries | yes | — | Integrated, test pending | academic_ops, check_release, records24, upgrade_live | See API mapping for the corresponding domain workflow. |
| class_list_entries | yes | yes | Partial | portal_data, roster, setup_portal | Imported membership and student cleanup. Allocation and atomic transfer require a service contract. |
| class_lists | yes | yes | Partial | roster, setup_portal | Imported roster provenance and identity. Host roster check only. Class directory needs a scoped read. |
| class_sessions | yes | yes | Integrated, test pending | academic_ops, attendance, attendance_setup, dashboard_events, live_modules, qr_attendance, records24, setup_portal, student_support, upgrade_live | See API mapping for the corresponding domain workflow. |
| course_offerings | yes | yes | Integrated, test pending | academic_ops, attendance, attendance_setup, attendance_test, dashboard_events, gradebook, lecturer_api, live_modules, portal_data, records24, setup_portal, student_support, transfers | See API mapping for the corresponding domain workflow. |
| courses | yes | yes | Integrated, test pending | academic_ops, academic_reads, attendance, attendance_setup, attendance_test, dashboard_events, gradebook, lecturer_api, live_modules, portal_data, portal_service, records24, setup_portal, student_support, transfers | See API mapping for the corresponding domain workflow. |
| coursework_backfills | — | yes | Historical | — | Historical correction provenance in schema export. No service workflow identified. |
| coursework_files | yes | — | Internal support | academic_ops, live_modules, upgrade_live | See API mapping for the corresponding domain workflow. |
| deadline_deliveries | yes | — | Internal support | academic_ops, check_release, upgrade_live | Internal delivery tracking. Staff delivery history requires a scoped read. |
| departments | yes | yes | Integrated, test pending | attendance_test, lecturer_api, live_modules, portal_data, setup_portal, transfers | See API mapping for the corresponding domain workflow. |
| document_history | yes | — | Internal support | check_release, live_modules, upgrade_live | Internal version archive. previous_file reads submission attempts through a separate workflow. General restore requires scoped version access. |
| drop_requests | yes | — | Integrated, test pending | check_release, records24, upgrade_live | See API mapping for the corresponding domain workflow. |
| enrollments | yes | yes | Integrated, test pending | academic_ops, academic_reads, attendance, attendance_setup, attendance_test, dashboard_events, gradebook, live_modules, portal_data, qr_attendance, records24, setup_portal, student_support, transfers | See API mapping for the corresponding domain workflow. |
| exam_clearance | yes | — | Integrated, test pending | check_release, records24, upgrade_live | See API mapping for the corresponding domain workflow. |
| fee_entries | yes | — | Integrated, test pending | academic_ops, live_modules, portal_data, records24, upgrade_live | See API mapping for the corresponding domain workflow. |
| fee_structures | yes | — | Integrated, test pending | live_modules, portal_data, upgrade_live | See API mapping for the corresponding domain workflow. |
| final_results | yes | — | Integrated, test pending | academic_ops, check_release, gradebook, records24, upgrade_live | See API mapping for the corresponding domain workflow. |
| grades | — | yes | Integrated, test pending | academic_ops, gradebook, gradebook_grants, live_modules, portal_service, records24, upgrade_live | See API mapping for the corresponding domain workflow. |
| import_previews | yes | — | Internal support | check_release, transfers, upgrade_live | See API mapping for the corresponding domain workflow. |
| installments | yes | — | Integrated, test pending | check_release, records24, upgrade_live | See API mapping for the corresponding domain workflow. |
| lecturers | yes | yes | Integrated, test pending | academic_ops, attendance_setup, attendance_test, dashboard_events, gradebook, invitations, lecturer_api, live_modules, portal_data, portal_service, records24, setup_portal, transfers, upgrade_live | See API mapping for the corresponding domain workflow. |
| notification_reads | — | yes | Internal support | academic_ops, academic_reads, upgrade_live | See API mapping for the corresponding domain workflow. |
| notifications | — | yes | Integrated, test pending | academic_ops, academic_reads, dashboard_events, host_access, records24, student_support, upgrade_live | See API mapping for the corresponding domain workflow. |
| operation_history | yes | — | Internal support | check_release, live_modules, portal_service, records24, upgrade_live | Internal operation trail. audit_log uses the audit log, with different coverage. |
| payment_allocations | yes | — | Integrated, test pending | check_release, records24, upgrade_live | See API mapping for the corresponding domain workflow. |
| permissions | yes | yes | Partial | academic_ops, academic_reads, attendance, attendance_setup, attendance_test, check_release, gradebook, host_access, live_modules, portal_data, portal_service, qr_attendance, records24, setup_portal, transfers | list_role_permissions exposes role grants. A complete permission catalogue requires a contract. |
| phone_codes | yes | — | Internal support | check_release, qr_attendance, upgrade_live | See API mapping for the corresponding domain workflow. |
| prerequisites | yes | — | Integrated, test pending | academic_ops, check_release, records24, upgrade_live | See API mapping for the corresponding domain workflow. |
| previous_attempts | yes | — | Integrated, test pending | academic_ops, check_release, records24, upgrade_live | See API mapping for the corresponding domain workflow. |
| programmes | yes | yes | Integrated, test pending | attendance_test, live_modules, portal_data, setup_portal, transfers | See API mapping for the corresponding domain workflow. |
| qr_checkins | yes | — | Internal support | qr_attendance, upgrade_live | Internal duplicate and attendance tracking. Scoped session reports require an additional read. |
| qr_windows | yes | — | Integrated, test pending | check_release, qr_attendance, upgrade_live | See API mapping for the corresponding domain workflow. |
| registration_requests | yes | — | Integrated, test pending | academic_ops, check_release, upgrade_live | See API mapping for the corresponding domain workflow. |
| registration_windows | yes | — | Integrated, test pending | academic_ops, check_release, upgrade_live | See API mapping for the corresponding domain workflow. |
| reminder_jobs | yes | — | Internal support | academic_ops, check_release, upgrade_live | Scheduled jobs created by schedule_announcement. Staff listing and cancellation require contracts. |
| role_permissions | yes | yes | Partial | attendance_setup, attendance_test, host_access, live_modules, setup_portal | list_role_permissions reads grants. Editing needs independent authority and session invalidation. |
| roles | yes | yes | Partial | academic_ops, attendance, attendance_setup, attendance_test, dashboard_events, gradebook, host_access, invitations, live_modules, portal_data, portal_service, qr_attendance, records24, setup_portal | Account roles drive access. Existing account and permission directories expose summaries. |
| semesters | yes | yes | Integrated, test pending | academic_ops, attendance, attendance_setup, attendance_test, gradebook, lecturer_api, live_modules, portal_data, portal_service, records24, setup_portal | See API mapping for the corresponding domain workflow. |
| student_accounts | yes | yes | Internal support | academic_ops, attendance, attendance_setup, attendance_test, dashboard_events, gradebook, invitations, live_modules, portal_data, qr_attendance, records24, setup_portal, student_support, upgrade_live | See API mapping for the corresponding domain workflow. |
| student_profile_details | yes | yes | Integrated, test pending | portal_data, setup_portal | snapshot joins profile fields. add_student and edit_student persist them. Directory uses the same student key. |
| student_submissions | yes | — | Integrated, test pending | academic_ops, dashboard_events, live_modules, upgrade_live | See API mapping for the corresponding domain workflow. |
| students | yes | yes | Integrated, test pending | academic_ops, academic_reads, attendance_test, dashboard_events, gradebook, invitations, live_modules, portal_data, roster, setup_portal, transfers, upgrade_live | See API mapping for the corresponding domain workflow. |
| survey_participation | yes | — | Internal support | check_release, student_support, upgrade_live | See API mapping for the corresponding domain workflow. |
| survey_responses | yes | — | Integrated, test pending | check_release, student_support, upgrade_live | See API mapping for the corresponding domain workflow. |
| surveys | yes | — | Integrated, test pending | check_release, records24, student_support, upgrade_live | See API mapping for the corresponding domain workflow. |
| teaching_assignments | yes | yes | Integrated, test pending | academic_ops, attendance_setup, attendance_test, dashboard_events, gradebook, lecturer_api, live_modules, portal_data, records24, setup_portal | See API mapping for the corresponding domain workflow. |
| teaching_log | yes | — | Integrated, test pending | academic_ops, check_release, records24, upgrade_live | See API mapping for the corresponding domain workflow. |
| teaching_resources | yes | — | Integrated, test pending | academic_ops, check_release, dashboard_events, live_modules, portal_service, records24, upgrade_live | See API mapping for the corresponding domain workflow. |
| teaching_reviews | yes | — | Integrated, test pending | check_release, records24, upgrade_live | See API mapping for the corresponding domain workflow. |
| user_roles | yes | yes | Partial | attendance_test, dashboard_events, host_access, invitations, live_modules, portal_data, setup_portal, upgrade_live | Account-role linkage supports access checks and invitations. No general editor. |
| users | yes | yes | Integrated, test pending | academic_ops, attendance, attendance_setup, attendance_test, check_release, dashboard_events, host_access, invitations, live_modules, portal_data, portal_service, setup_portal, upgrade_live | See API mapping for the corresponding domain workflow. |
