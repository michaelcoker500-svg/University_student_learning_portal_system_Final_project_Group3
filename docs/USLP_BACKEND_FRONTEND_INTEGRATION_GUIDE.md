# Group Three · USLP backend release 23

Use the original VS Code project folder with main.py, backend and frontend. This update targets the shared PostgreSQL version with the live modules, room edit and assignment bell fixes. Only the database owner runs the upgrade. This release provides new backend operations. Most new operations still need screens from the frontend team.

## Install on the host

1. Stop the GUI and the team API. Save any unsaved edits. In the existing project terminal run `git status --short --branch`. Resolve any unfinished merge first. A new branch is optional.
2. Put the downloaded install_uslp23.py in Downloads. From the project root run the following commands separately.

```powershell
python "$HOME\Downloads\install_uslp23.py" --check
python "$HOME\Downloads\install_uslp23.py" --apply
python -m pip install -r backend/requirements.txt -r frontend/requirements.txt
python -m backend.check_database
```

If the installer reports a conflict, it has made no project changes. Keep your newer files. Compare those paths with the ZIP in a separate directory. The ZIP and installer contain the same updates. Do not apply both. The installer writes a dated backup of changed source files alongside the project. This is separate from the database backup.

3. Confirm the displayed database is the intended one. Back up the database before migrating. Use pgAdmin Backup in Custom format or the following command. Keep the encryption passphrase separately. The database owner's password and the encryption passphrase are different.

```powershell
python -m backend.secure_backup "$HOME\USLP-Backups"
```

Check for a new .enc file. If backup fails, fix it or use pgAdmin before continuing. A separate restored copy is recommended for the first deployment. PostgreSQL command-line utilities must match the server or be newer.

4. Run once on the database host. The owner prompt normally accepts Enter for postgres. Enter the local PostgreSQL owner password when prompted. No password is committed.

```powershell
python -m backend.upgrade_live
python -m backend.check_release
python -m unittest discover -s tests
python -m backend.host_gui
```

Do not paste migration 23 by itself in pgAdmin. upgrade_live also grants the runtime account the necessary access. An upgrade failure rolls the SQL transaction back. If the subsequent connection check fails after commit, diagnose grants before restarting. Re-running the upgrade was tested on a restored copy.

5. For subsequent local sessions use just `python -m backend.host_gui`. For teammates use the usual Backend + live GUI launch configuration and select the private network IP. Alternatively use `python -m backend.host_gui --host YOUR_PRIVATE_IP` after replacing the placeholder. Launch only one server. Keep the host running. Send the generated portal-team.json privately. Teammates install frontend/requirements.txt, run main.py in live mode with the profile, and never need PostgreSQL. Backend-only tests require the host dependencies.

## Enable phone verification separately

The desktop scanner remains the default. The current PyQt certificate pin is separate from smartphone browser trust. Use a working HTTPS origin with a certificate trusted by the phone, with a name matching the URL. A trusted reverse proxy must forward only GET and POST /attendance/verify unchanged and preserve Origin. Avoid public exposure of PostgreSQL and the desktop API. Test on the team network. Do not bypass certificate warnings. Set the exact external HTTPS origin with port if nonstandard in the same PowerShell session before starting the host. Use your own address in place of the placeholder.

```powershell
$env:USLP_PHONE_ORIGIN="https://YOUR_TRUSTED_HOST"
python -m backend.host_gui
```

Open a new QR window during an assigned class. Existing windows retain their original mode. New phone windows display a URL QR and rotate while the lecturer's QR dialog is visible. The student scans with their phone, signs in and enters the 12-character code under desktop QR attendance. A code lasts at most two minutes and is replaced on reissue or QR rotation. It must be redeemed by the same account. A student is marked only after the desktop confirms. Close the session only when ready to mark eligible unrecorded students absent. Lecturer check-in and check-out are separate buttons for authorised lecturers. Remove the environment variable to use desktop mode for future windows.

## Notifications

The host checks scheduled announcements every 30 seconds. Configure an approved assignment reminder lead time with USLP_DEADLINE_HOURS in the range 1–720 before startup. If unset, automatic pre-deadline reminders stay off. Jobs require a running service. The host checks due work after restart. Draft notifications are private. Published updates retain the existing general broadcast with course details limited to the appropriate audience. A fee or attendance change notifies the linked account. The count is per account.

## Verify before sharing

Use a test offering and separate test accounts. Confirm sign-in, ascending student roster, add/edit, room change, dashboard refresh, assignment draft and publication bell, PDF download, file submission visible to authorised staff, incorrect role denial, grade publication, and QR duplicate denial. Do not use real marks for tests. Verify the health and snapshot responses on a teammate laptop. Review git status and git diff. Stage the reviewed source, SQL, tests and documentation only. Never commit credentials, exported profiles, private keys, backups or personal records.

## Frontend tasks

Keep the existing portal_client request method. Fetch snapshot.actions after login. Only offer the listed actions. In addition to the updated QR dialog and file picker, build registration, exam/calendar, teaching history, assignment policy and grading controls, announcement scheduling, progress, advising, feedback, finance report, search, password and import/export pages. Refresh after successful writes. Show errors without discarding user input. Display UTC timestamps in the institution's chosen time zone. Re-read the record before retrying a stale edit. Never retry a payment automatically.
