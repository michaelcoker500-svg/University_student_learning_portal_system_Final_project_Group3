# User management API requirements

The existing API snapshot returns only the signed-in user's name, username, roles, staff flag, and the academic records visible to that account. It has no user-directory, user-profile, account-write, role-list, permission-list, or role-permission operations. The desktop setup script can provision an initial account, but it is a local setup utility, not an authenticated runtime API. The frontend does not call invented routes or attempt to use that setup script for live account changes.

## Existing project role reference

The supplied project setup defines these five roles: Super Administrator, Administrator, Registrar, Lecturer, and Student. It also defines `users.manage` and `roles.manage` permission codes. In the setup baseline, Super Administrator has account and role management; Administrator has account management but not `roles.manage`; Registrar, Lecturer, and Student receive scoped academic permissions. Role grants can vary in an existing installation because setup migrations preserve existing rows. The frontend therefore labels its role matrix as a reference and does not claim it is the connected database's current grants.

## Required read operations

- List authorized user accounts with stable account ID, name, username, optional contact information, role(s), linked student/lecturer profile, programme or department, active status, created date, and last login where available.
- Retrieve an individual authorized profile.
- Retrieve roles and descriptions, permission definitions, and actual permissions assigned to each role.
- Retrieve account activity filtered by account and date range. The current `audit_log` operation returns general persistent history to authorized staff, but does not accept an account filter.

## Required write operations

- Create an account using a secure invitation or password-setup flow; never send or return plaintext passwords or password hashes.
- Update permitted profile fields and role assignments with version checks.
- Activate or deactivate an account. Add suspended or pending-activation states only if the backend data model and login rules support them.
- Update role permissions only for an explicitly authorized role administrator. Protect against granting a user more privilege than the actor may assign.
- Record account, role, permission, and status changes in the persistent audit history with actor, timestamp, affected ID, before/after values, and result.

## Security requirements

- Enforce account and role permissions on every server operation; UI visibility is only a usability aid.
- Return only records the signed-in administrator is authorized to see.
- Do not expose password hashes, tokens, recovery codes, or other authentication secrets in profile or audit responses.
- Preserve account history; deactivate or suspend accounts instead of deleting them.

No backend or PostgreSQL files were changed, and no live backend verification was performed for this frontend stage.
