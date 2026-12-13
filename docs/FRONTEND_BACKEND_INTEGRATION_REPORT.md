# USLP · Desktop integration handover

This package targets the reviewed release 23 source. No database changes. No final live verification was performed. The first four files below replace matching frontend files. The fifth is new. Keep the separate academic_progress.py column fix already supplied. No changes to login design, sidebar, QR generation, database or academic policy.

## Installation

Close the app, save edits and open the original repository root in VS Code. Keep the installer in Downloads. Run each line separately in PowerShell.

```powershell
git status --short --branch
python "$HOME\Downloads\install_uslp_frontend.py" --check
python "$HOME\Downloads\install_uslp_frontend.py" --apply
python -m unittest discover -s tests -p test_academic_services.py
```

The installer compares the source with the reviewed version, ignoring Windows newline differences. It creates a dated backup next to the repository. If any sources conflict it leaves the project unchanged. Compare only conflicting files with the separate source ZIP. Do not apply the ZIP on top of the installer. The frontend test uses mocked requests. It needs PyQt6 and the existing project. The full suite also needs backend dependencies. The new menus are intentionally absent in offline preview. Reserve actual server and account checks for the later verification stage.

## Stages and handover

1. **Audit.** Inspected the project entry point, portal classes, API client, preview routing, role checks, service dispatch, domain handlers, documentation, schema notes and tests. See FRONTEND_BACKEND_INTEGRATION_AUDIT.md. No new API or database layer.
2. **Session and dashboard.** frontend/portal_client.py keeps the existing HTTPS profile, TLS verification, bearer token and JSON transport. Added connection states, timeout handling, missing-token validation and handling of malformed responses. frontend/portal.py adds permission-filtered submenus under Academic tools, honours list_accounts and differentiates expired sessions from denied actions. Search retains loaded record navigation and falls back to remote search. To always search the server choose Academic tools → Communication and account → Search. The existing polling guard preserves the previous snapshot on failures.
3. **Existing workflows.** frontend/integrations.py adds audit history for a selected attendance mark. frontend/live_modules.py checks file extensions and size, validates the download response and writes atomically to the chosen location. Use a private directory. Stale rows are retained but invalidated after a failed reload. Select an assignment or submission and open More actions. Manage late/resubmission rules, link a draft assessment, review submission counts, submit replacement files, inspect earlier answers or save a draft grade. Retrieve the latest sheet version before saving. Publish separately in Gradebook. Feedback remains immediate. QR phone verification stays in the existing browser and QR dialog.
4. **New operations.** frontend/academic_services.py uses snapshot.actions, existing Form and AuthorizedReadTask. Choose Registration for open offerings, pending requests, decisions and windows. Calendar and exams contains creation, publication, cancellation and teaching history. Student support includes published averages, recommendations, surveys and aggregate ratings. Reports and data contains scoped totals, finance, health and CSV. Communication and account includes scheduled announcements, inbox totals and password change. A successful password change requires sign-in again. New requests use Qt workers and block repeat clicks during execution. Important writes require confirmation.
5. **Offline checks.** tests/test_academic_services.py and the existing suite. See FRONTEND_TEST_RESULTS.md. No deployed host acceptance claims. Review FRONTEND_MISSING_BACKEND_FEATURES.md before scheduling live checks.

Use numeric IDs from official records if no list is offered. For event times include an offset such as 2027-01-15T09:00+00:00. Calendar creation saves a draft. Refresh Academic calendar, select the row, then publish. Survey creation returns an ID. Retain it for results. CSV previews show up to five sample records or validation errors. Confirm only the reviewed batch. Use the column definitions from docs/USLP_API_DOCUMENTATION.md.

## Later acceptance checks

On an authorised test host verify each role with separate accounts. Exercise registration conflicts, course assignment boundaries, draft visibility, invalid and duplicate writes, exact file round trips, notification recipients, attendance corrections, QR expiry, survey thresholds and finance scope. Confirm session expiry in modal windows, refresh after a second client changes a record, offline recovery and small-screen access. Do not enter real grades or payment records for verification.
