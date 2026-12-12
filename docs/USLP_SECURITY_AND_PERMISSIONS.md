# Release 23 · Permissions and limits

Permissions are loaded on each request. Disabled accounts, changed passwords and role membership changes invalidate older sessions. Sign in again after changing a password. Keep the service behind a private network. Only expose the phone verification route on a managed TLS origin. The host needs rate limiting and capacity planning before public use.

* Students with course access can request and cancel their own pending registrations, submit survey ratings, see their own recommendations and resubmit if enabled. Progress requires grades.own.
* Enrolment reviewers need staff status and enrollments.create. They cannot approve their own linked request. Academic managers configure windows and events. Only open configured windows accept self-service requests. Programme eligibility and prerequisites require manual review.
* Course managers and assigned grading lecturers can inspect submissions and manage assignments. Grade linkage and grade writes also require gradebook rights. The older direct review_work feedback path still sends feedback immediately. Results remain separate until published.
* Lecturers with attendance.record check in for assigned active class sessions. Histories are limited to the lecturer or academic managers. No automatic conclusions about missing hours.
* Staff with users.manage can inspect health. Finance reporting requires finance.manage. CSV imports require the create permission for that entity. Exports require staff, audit.view and resource view rights.
* Survey participation is recorded separately from responses. Reports show aggregate results only after closing and reaching the configured threshold. Database timing and logs may still permit correlation. Do not promise absolute anonymity. Recommendations are student-facing, never enter confidential case notes.
* Files use format validation and bounded DOCX checks. This is not malware scanning. Keep the PDF parser updated. Use managed scanning before accepting untrusted production documents. Historical files require approved retention and deletion policies.
