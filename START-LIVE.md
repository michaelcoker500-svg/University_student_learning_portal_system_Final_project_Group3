# Group Three · run the connected portal in VS Code

## 1. Choose one package

- **Group3-Live-Project.zip** is a clean runnable source folder. Use this for the quickest test. Extract it to a new folder, open that folder in VS Code and confirm main.py, backend, frontend and .vscode are together in Explorer. The application uses the existing Windows user’s connection settings. It does not include the database or Git history.
- **Group3-Live-Update.zip** contains only differences from your uploaded project (6). Use this to update the GitHub working folder. First run `git status`. If there is an unfinished merge, use the complete package separately and preserve both versions of frontend/portal.py for review. Otherwise save current edits, extract the update to a temporary folder and copy its contents into the project root. Include .vscode and keep the folder structure. Compare newer teammate changes in VS Code before replacing any file that changed after the upload.

Use the final release in place of the earlier checkpoint. Both packages target the same database. Keep a fresh backup before the upgrade. Leave your existing PostgreSQL data and internal keys in place.

## 2. Update the backend laptop once

On the backend laptop stop the old portal API and GUI. Keep PostgreSQL running. Open the project folder in VS Code and select your usual Python interpreter. In Terminal → New Terminal run these commands one at a time.

```powershell
python -m pip install -r backend/requirements.txt -r frontend/requirements.txt
python -m backend.check_database
python -m backend.upgrade_live
```

The update uses the database named by your existing service configuration. Confirm the printed database name before entering its owner's password. It reuses your original data and adds the new module tables and grants in one transaction. On the laptop already connected to the correct database, skip initial account setup. Keep your current database backup. The .sql backup you supplied is a PostgreSQL custom archive for pgAdmin Restore.

If the database check reports that the setup file is missing on a new backend laptop, first restore the existing Group Three database with pgAdmin Restore under its owner, if needed. Run `python -m backend.setup_portal`, type the exact database name, and press Enter at the new portal password prompt to reuse the existing group3admin login. Repeat the check and upgrade. If the check shows an unexpected database, stop before upgrading. The original 45 class-list entries and the current directory total are different counts. The backup tested here has 50 directory rows.

Use only the live upgrade for the existing database. The numbered SQL scripts 01–09 are for older stages and do not recreate your current installation. Running 20_live_modules.sql by itself omits the service grants.

## 3. Start the service and GUI every working day

In Run and Debug choose **Backend + live GUI (database laptop)**. For teammates enter the backend laptop's current Wi-Fi IPv4 address (find it with `ipconfig`). For testing only on the host accept 127.0.0.1. This launch opens the GUI with the profile just issued by the running server. Keep this host application open during use. Closing it stops its server. For a service that stays up when you close your GUI, choose **Backend - start team API** and launch the GUI separately.

## 4. Connect teammates without installing PostgreSQL

Give teammates the **portal-team.json** at the exact location printed by the running service. Each teammate pulls the same code, runs `python -m pip install -r frontend/requirements.txt` once, opens main.py, and clicks **Choose team connection file**. Select the new profile and sign in. Teammates need network access to the host on TCP 8765. If the host address changes, restart the host launch on the new address and distribute its corresponding profile. PostgreSQL credentials stay on the host.

## 5. Check the student roster

In Students select a programme and fill in the official ID, given names, surname, contact fields, semester, gender and admission date. New students appear after the existing roster. Roster position is a display number. Relationships use the stable database key. In pgAdmin use the ordered query below. The grid for a plain SELECT has no guaranteed order.

```sql
SELECT row_number() OVER (ORDER BY student_number) AS roster_position,
       student_number AS internal_key, student_id AS official_id,
       first_name, last_name, email, phone_number, status
FROM uslp.students
ORDER BY student_number ASC;
```

## 6. Test the attendance workflow

For QR attendance select a semester covering today and an offering taught by the lecturer. Link the student's portal account to the student, then enrol that student in the same offering. In the lecturer GUI open QR attendance, choose the scheduled session and open a QR window while the class is in progress. Refresh replaces the token. In the student GUI open QR attendance and scan or paste the current code, then press Check in. Closing the window with **Close attendance** records absences for eligible students who have no mark. **Done** simply dismisses the dialog.

## 7. Use the new live modules

Open **Academic tools** for the live coursework, timetable, finance and user directory. Materials and assignments have to be published before students can see them. A student can submit work for a published assignment before its deadline. The maximum attachment size is 5 MiB. Finance posting needs an explicit finance.manage permission grant. Existing charges or fees from other systems must be entered or imported by the authorized office. Account activation requires an eligible linked account with a password. Existing host-side provisioning remains available through `python -m backend.create_portal_account`.

In User accounts, use **Invite account** with a student’s official ID or lecturer’s staff number. Give the person the username and one-time code privately. They select **Activate an invited account** on the sign-in screen within 24 hours and set their own password. Reissuing an invitation invalidates the earlier code. For linked accounts that already have passwords use **Change active status** when authorised.

Finance staff can maintain fee structures, enter charges and manual payment records, and reverse an entry with a reason. Amounts stay separate by currency. No money is transferred. Finance posting starts disabled for ordinary administrators. Only if the group approves **all** Administrator accounts for this duty, the database owner can run this once in pgAdmin, then have affected users sign in again.

```sql
INSERT INTO uslp.role_permissions (role_id, permission_id)
SELECT r.role_id, p.permission_id
FROM uslp.roles r CROSS JOIN uslp.permissions p
WHERE r.role_name='Administrator' AND p.permission_code='finance.manage'
ON CONFLICT DO NOTHING;
```

## 8. Share and troubleshoot

For Git, review `git status` and stage the changed source, SQL migration, guide and launch configuration. Keep the database backup and the machine connection settings private. A Git push shares code. The backend developer runs the migration once on the shared database. Teammates use the live GUI launch on subsequent days.

- **Missing buttons** — confirm live mode and the correct user role, then sign out and back in. Offline preview has separate in-memory records. An account link does not enrol a student in a course.
- **Cannot reach the host** — check that only one team API is running, on the correct Wi-Fi address. Use the profile printed by that process. For a local test start the combined launch with 127.0.0.1. On a teammate PC test `Test-NetConnection HOST_IP -Port 8765` after replacing HOST_IP with the actual host address. The host must be reachable on the private network. Keep PostgreSQL local.
- **Sign-in works but the dashboard fails** — on the host run `python -m backend.check_dashboard`. It checks sign-in and the database snapshot without using Wi-Fi. Share the SQLSTATE and message only, without credentials or private data.
- **No Run and Debug option** — from the project folder use `python -m backend.host_gui` for local testing. To share on the network use `python -m backend.host_gui --host HOST_IP` with the host’s actual Wi-Fi IPv4 address. On a teammate’s PC use `python main.py`.
- **Verification** — open backend/database/21_check_live.sql in the upgraded database in pgAdmin. It only reads data. The result grids include the numbered roster and diagnostic counts. For an API reference and test coverage see docs/LIVE-API.md.
