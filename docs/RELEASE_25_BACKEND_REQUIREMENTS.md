# Proposed backend contracts for review

## Draft request and response fields

These field names require backend agreement. Page stands for limit and offset. Apply the permission, validation and transaction rules for the corresponding workflow below.

| Proposed operation | Suggested fields | Expected result |
|---|---|---|
| list_classes | term_id, query, page | class directory |
| get_class_details | class_id | class metadata and version |
| create_class | name, programme_id, term_id | created class |
| edit_class | class_id, version, name | updated class |
| class_students | class_id, page | roster with student and membership IDs |
| eligible_class_students | class_id, query, page | eligible student choices |
| add_class_student | class_id, student_id, version | created membership |
| remove_class_student | membership_id, version, reason | ended membership |
| transfer_class_student | membership_id, destination_class_id, version, reason | old and new membership state |
| class_statistics | class_id | scoped enrollee count by status |
| list_roles | page | role IDs and names |
| list_permissions | page | permission directory |
| get_user_roles | user_id | assigned roles and version |
| assign_user_role | user_id, role_id, version, reason | updated roles |
| remove_user_role | user_id, role_id, version, reason | updated roles |
| update_role_permissions | role_id, permission_ids, version, reason | new grant set and version |
| role_change_history | user_id or role_id, page | redacted role changes |
| document_history | document_id, page | version metadata |
| document_version_details | document_id, version_id | metadata and author |
| download_document_version | document_id, version_id | filename and bounded base64 content |
| restore_document_version | document_id, version_id, expected_version, reason | new draft ID and version |
| operation_history | date range, filters, page | redacted activity rows |
| operation_details | operation_id | scoped event details |
| activity_summary | date range, filters | counts by operation |
| export_activity_report | date range, filters, format | bounded scoped export |
| qr_attendance_history | offering_id, date range, page | session list |
| qr_session_summary | class_session_id | counts by attendance status |
| qr_checkin_report | class_session_id, page | QR check-in rows |
| student_qr_history | own scope or authorised student_id, page | student check-ins |
| list_scheduled_announcements | offering_id, state, page | scheduled messages and versions |
| edit_scheduled_announcement | job_id, version, due_at, title, message | updated schedule |
| cancel_scheduled_announcement | job_id, version, reason | cancelled job state |
| deadline_delivery_history | job_id, page | scoped delivery events |
| notification_delivery_summary | job_id | pending, sent and failed counts |

Use RELEASE_25_API_MAPPING.md for existing handlers. The operations below are proposals. Agree exact JSON keys, nullability and grants before enabling clients. List reads should accept bounded limit and offset and return items plus next_offset. Writes should return the committed ID, state and new version. Reuse existing student, account, document, offering and class identifiers.

## Class administration

Proposed operations: `list_classes`, `get_class_details`, `create_class`, `edit_class`, `class_students`, `eligible_class_students`, `add_class_student`, `remove_class_student`, `transfer_class_student`, `class_statistics`.

Inputs depend on the operation: class ID, student ID, source and destination for transfer, term and expected version as applicable. Expected output: class metadata, roster, aggregate counts or updated membership version. Registry class manager. Validate distinct classes and student eligibility. Lock both memberships during transfer. Roll back both sides on conflict.

## Role administration

Proposed operations: `list_roles`, `list_permissions`, `get_user_roles`, `assign_user_role`, `remove_user_role`, `update_role_permissions`, `role_change_history`.

Inputs depend on the operation: target user or role ID, proposed grants, version and reason for changes. Expected output: scoped catalogue, assignments, grants or change history. Designated role administrator. Reject self-elevation and loss of last administrator. Invalidate affected sessions atomically.

## Document versions

Proposed operations: `document_history`, `document_version_details`, `download_document_version`, `restore_document_version`.

Inputs depend on the operation: document ID, version ID and expected current version on restore. Expected output: metadata page, scoped file or new draft version. Owner, assigned lecturer or authorised reviewer. Check access on each download. Restore to a new draft and retain prior versions.

## Operation history

Proposed operations: `operation_history`, `operation_details`, `activity_summary`, `export_activity_report`.

Inputs depend on the operation: date range, entity filters, page or operation ID. Expected output: redacted events, scoped summary or export. Audit reader with separate export grant. Check redaction across details and export.

## QR reports

Proposed operations: `qr_attendance_history`, `qr_session_summary`, `qr_checkin_report`, `student_qr_history`.

Inputs depend on the operation: session or student ID, term filters and page. Expected output: scoped check-in rows or status counts. Assigned lecturer, own student or authorised staff. Exclude tokens and distinguish manual attendance.

## Delivery management

Proposed operations: `list_scheduled_announcements`, `edit_scheduled_announcement`, `cancel_scheduled_announcement`, `deadline_delivery_history`, `notification_delivery_summary`.

Inputs depend on the operation: schedule ID, expected version, updated message or due time, audience and filters as applicable. Expected output: schedule state, delivery counts or paginated delivery metadata. Authorised sender within audience scope. Atomically claim delivery or cancel. Reject edits after dispatch and deduplicate delivery.

For each write, validate IDs and references server-side, compare versions and record actor, timestamp, reason and affected IDs in the same transaction. Confirm who should receive notifications before enabling delivery. Exercise each operation with authorised, forbidden, expired, stale and missing-record cases. Return 400 for invalid fields, 401 for expired sessions, 403 for denied access, 404 for unavailable targets and 409 for conflicts. Test pagination, two concurrent writes, rollback on failure and absence of cross-user data. Student contact changes should continue through edit_student and snapshot. Registry must confirm ownership and edit policy for any new middle-name or identity fields.
