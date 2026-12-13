# Release 25 verification record

Windows, Python 3.13, project .venv, QT_QPA_PLATFORM=offscreen. Command: `.\.venv\Scripts\python.exe -m unittest discover -s tests`.

| Run | Passed | Failed assertions | Import errors | Skipped |
|---|---:|---:|---:|---:|
| Original checkout | 98 | 0 | 1 | 0 |
| Final working tree | 109 | 0 | 0 | 0 |

Initially test_backend23 could not import cryptography. Installing backend/requirements.txt into the test environment supplied cryptography and pypdf. The final run took 7.984 seconds. Five added regression cases cover restricted QR actions, submit-only access, invalid capability handling, empty-directory replacement and inbox pagination after a failed fetch. git diff --check reported no whitespace errors. Tests exercise local models, mocked service responses, offscreen widgets and existing backend units.

A public HTTPS health request through the team profile timed out (client status 504) even with network access. Deployed action lists, authenticated responses and host database schema remain unverified. No live records were written.

## Acceptance on an isolated host

An additional offscreen startup check opened the live login window and the disposable preview administrator dashboard, processed Qt events and closed both windows successfully.

1. Sign in separately as super administrator, administrator, registrar, lecturer and student. Compare the snapshot actions with available controls. Confirm expiry returns to sign-in and a second account cannot see the previous user's records.
2. Create and edit a dedicated test student. Compare ID, roster position, contact fields, programme and admission date after refresh on another desktop. Deactivate and reactivate the test record and check historical enrolments.
3. Use two different students and two assigned lecturers to check submission, prior-file download, gradebook, attendance, finance and transcript scope. Verify published and pending states separately.
4. Create a test class session. Open QR on the lecturer desktop, redeem on a trusted phone, then test duplicate, expired code and closed window. Compare server counts with the attendance register. Check handling of network loss during refresh.
5. Send a private test notification and mark it read on one device. Confirm recipient and unread count on the other. Exercise paging and a denied write. Confirm failed requests leave the record state intact.
6. Use test-only results and finance entries for independent approval, weighted grade boundaries, GPA, instalments and receipts. Verify stale versions are rejected. Check application responsiveness under delayed responses and document remaining synchronous paths.

General class transfers, role editing, document restoration and scheduler management require implemented contracts before end-to-end acceptance.
