# USLP · Remaining work

| Area | Evidence and next step |
|---|---|
| Transcript and academic rules | No official transcript, earned-credit, GPA, CGPA, ranking or standing contract. The frontend displays published percentages without deriving official classifications. |
| Registration | Cancel pending requests and existing authorised staff withdrawal are distinct. No student-requested drop approval or automated prerequisite evaluation. |
| Calendar and exams | Semester lists are not supplied to all readers. A numeric ID fallback is available. Add scoped term discovery, editing, exam eligibility, moderation and approval before advertising these. |
| User management | Status, invitations and role permission viewing exist. No general role editor, self-service profile editing, MFA or forgotten-password endpoint. |
| Alerts and search | send_notification exists but notifications.send is not advertised in snapshot.actions. No recipient picker is exposed. Use course announcements. Remote search returns only classes, resources and inbox titles. Keep directory search separate. |
| Surveys and advising | Missing administrative survey inventory, private referrals and appointment management. Survey summaries require a known ID. Do not promise anonymity. |
| Finance | No online payment, payment allocation, instalment approval or official receipt endpoint. Finance report is an aggregate by currency. |
| Operations | No API for backup status, recovery requests, retention holds or archive restoration. Health is limited to the supplied fields. Administrative maintenance remains on the host. |
| Documents | No previous-file download endpoint, server malware scan status or multipart progress contract. Previous attempt metadata and answers are available. No new PDF export. |
| Reporting | No historical grade import, general report export or institutional performance calculation contract. Use only documented CSV types. |

## Frontend limitations

The new service dialogs use workers. Some older sign-in, form and transfer calls remain synchronous. Client-side extension and size checks complement server validation. The service is authoritative. Choosing a file destination does not determine its privacy. Use a private folder. Some existing dashboards still display summaries of loaded records and detailed figures in separate tools. Remaining role-by-role and integration tests are pending. No changes were made to the backend to bypass missing permissions.
