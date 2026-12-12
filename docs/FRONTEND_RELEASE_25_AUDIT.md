# Release 25 frontend audit

The starting branch was integration/shared-postgres at 15f045c, tracking the same locally recorded origin revision. The index and working tree were clean. The preceding commit was df3324b. main.py launches frontend.portal. Root patches and installers are historical delivery artifacts.

LoginPage and DashboardPage share Portal, whose TLS profile supplies the host and trusted CA. Login exchanges credentials for an in-memory bearer token. Snapshot supplies the current user, actions, directories and lookups. Backend Access and operation handlers enforce institutional, assigned and own-record scope. PreviewPortal supplies separate offline records.

Administrators, super administrators and registrars share the staff shell with permission-based navigation. Lecturer dashboard uses assigned offerings. Students see own progress and services. Integrations provides attendance, lecturer directory, notifications and search. Academic services covers registration, examinations, calendar, finance and results. Live modules handle resources, accounts, submissions and timetable. Gradebook handles assessment marks and publication. Academic progress and reports consume scoped reads.

Existing defects include QR controls selected by role or neighbouring action, synchronous QR reads on the GUI thread, and permissive snapshot parsing of malformed capability data. Fix client validation and capability gates first. Class allocation, general role editing, document restoration and scheduler management depend on new contracts. Verify workflow and device behaviour on an isolated host before rollout.

See RELEASE_25_TEST_RESULTS.md for measured baseline and DATABASE_FRONTEND_INTEGRATION_MATRIX.md for schema evidence.
