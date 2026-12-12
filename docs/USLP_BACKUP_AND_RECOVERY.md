# Release 23 · Recovery drill

Use an approved encrypted storage destination outside the repository. Save the backup passphrase separately. The secure_backup command streams pg_dump custom format into an encrypted container with scrypt and authenticated AES-GCM chunks. It checks integrity and archive readability. A real recovery drill is still required.

To decrypt, choose an existing private folder, a new destination filename and the actual archive. Never commit the resulting dump.

```powershell
python -m backend.secure_backup "$HOME\USLP-Backups\recovery.dump" --decrypt "$HOME\USLP-Backups\YOUR-FILE.enc"
```

Restore via pgAdmin into a new empty test database using the appropriate owner. The archive does not include cluster-wide roles, host settings or certificates. Provision required roles separately. Verify student counts, enrolments, attachments, payments, grades, authentication and permissions. Stop writes before switching connections. Preserve post-backup changes separately and reconcile before rollback. Restore the matching code and database together if rollback is needed. Protect and remove the plaintext copy according to approved policy.

For unattended execution, Windows Task Scheduler can run python -m backend.secure_backup DESTINATION --key-file PATH using an access-controlled external key file and the database owner's PostgreSQL password file. Set the working directory to the project and use the correct absolute Python path. Test manually as that user first. No scheduled task is installed automatically. Monitor exit codes, copy encrypted archives off host, limit access and agree retention, recovery time and acceptable data loss before automatic deletion.
