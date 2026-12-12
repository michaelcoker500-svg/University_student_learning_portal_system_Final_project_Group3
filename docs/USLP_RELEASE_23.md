# Backend release 23 · Status and limitations

This is an incremental source update to the reviewed Group Three project. It does not contain database credentials or a live database. Installation and frontend integration are separate. See USLP_BACKEND_FRONTEND_INTEGRATION_GUIDE.md first.

## Checks run on a disposable PostgreSQL 16 restore

* Applied migrations twice, exercised real service login, role-specific snapshot and HTTPS client, and checked the Qt roster, student CRUD, external database refresh, lecturers, account invitations, enrolment, lessons and withdrawal.
* Verified room editing, cancellation, conflict rejection, assignment draft and publication badge, automatic GUI receipt by administrator and lecturer, PDF retrieval, denied duplicate submission, feedback, finance posting, reversal, structures, reports and grade publication.
* Verified registration request, cancellation, approval, denial of student review, exam draft visibility, publication, conflict rejection and cancellation. Tested a scheduled course notice twice for deduplication. Verified a deadline reminder.
* Tested invalid PDF rollback, resubmission history, linked 45/50 converted to 90%, post-grade resubmission denial, personal password change, deactivation/reactivation revocation, lecturer check-in/out, advising, survey participation and duplicate denial, search, course CSV preview/confirmation and exports.
* Tested desktop QR decoding, token replacement, enrolment rejection and duplicate denial. Used a local HTTPS test client for the phone page, correct and incorrect Origin, code replacement, desktop redemption and replay rejection. The local test used test TLS credentials. No physical phone or deployed trust chain was tested.
* Created and decrypted an encrypted archive and used pg_restore into another isolated database. Compared counts for students, enrolments, grades, notifications, files and registration requests.
* 89 offline tests passed including six new tests in tests/test_backend23.py. Integration checks used temporary infrastructure and fixtures. Only the offline tests are bundled. Tests do not establish exhaustive coverage or a production audit.

## Remaining work

* Verify the installed branch and host, test real phones and restricted network configuration. Add deployment rate limits, MFA, account recovery, independent security review and load tests. Schedule backups, alerting, retention, restore drills and external copies on the actual host.
* Complete the frontend pages for the new API. Existing GUI changes here cover file selection, phone code entry, QR refresh and lecturer check-in/out.
* Obtain approved prerequisites, add/drop rules, grading and GPA/CGPA policies, retake rules, warnings, ranking privacy, exam eligibility and finance policy. Registration uses human review with a capacity limit. Examination periods, moderation, venue inventory, publication approval stages and official transcripts require additional work.
* Finish assignment release scheduling, publication-controlled feedback, grade revision review, permanent archival/restoration and malware scanning. Current feedback remains immediate. No historic file versions before this update. No automated assignment late penalties. Restrict resubmission to before marks or feedback.
* Add confidential adviser/referral workflows, teaching exception reviews, advanced financial allocations, instalments, receipts, authorised historical mark imports, broader search, arbitrary announcement groups, broader reminders and institution-wide analytics. Survey submissions are rating-based. Broader privacy guarantees require a separate review.
* Concurrency, large loads, interrupted installations, every CSV type, every role combination and institutional policy compliance remain to be tested. No hardware NFC or online payment integration is included.
