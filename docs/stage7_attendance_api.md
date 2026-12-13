# Stage 7 attendance API for the Group Three portal

Stage 7 connects the existing PyQt6 client to the Group Three attendance register through the same HTTPS service used by students, courses and the gradebook. Only the backend laptop needs PostgreSQL. Use these examples after signing in with the team connection profile. IDs, times and names below are illustrative.

# Database and deployment

The existing tables are `uslp.class_sessions`, `uslp.attendance`, `uslp.enrollments`, `uslp.course_offerings`, `uslp.teaching_assignments`, `uslp.semesters`, `uslp.academic_sessions` and `uslp.audit_logs`. The API uses `uslp.student_accounts` and the portal’s `uslp.v_student_directory` to identify students. An offering supplies its semester and academic year. A mark belongs to one enrolment and one class session. `01_schema.sql` enforces uniqueness on `(offering_id, starts_at)` and `(enrollment_id, class_session_id)`. `02_features.sql` supplies the triggers, the two attendance procedures and `uslp.v_attendance_summary`.

No new tables, columns or triggers are required for the inspected database. The supplied backup grants `attendance.view`, `attendance.record` and `attendance.correct` separately. It has no `attendance.view_own` grant. The access SQL gives the Student application role that personal read permission and grants the configured PostgreSQL service login the SQL privileges used by the API. Existing role assignments control who may record and correct.

The class and enrolment validation triggers take PostgreSQL row locks. The access script grants column-level UPDATE access where a locked table lacks it. [PostgreSQL SELECT privileges](https://www.postgresql.org/docs/current/sql-select.html).

1. Open the project folder that contains `backend` and `frontend` in VS Code. Open **Terminal → New Terminal** there. Save the installer in that folder and run `python install_stage7_attendance.py`. The installer creates the three attendance Python modules and this contract. It adds attendance dispatch to `backend/portal_service.py` and preserves the existing gradebook and roster code.
2. Run `python -m backend.attendance_setup` on the backend laptop. If it reports missing grants, run `python -m backend.attendance_setup --sql`. In pgAdmin, open Query Tool on the same university database as its owner, paste the printed block from `BEGIN;` to `COMMIT;`, and execute it once. Then rerun the check. If it reports a missing object, unique constraint or trigger, inspect that named object in `01_schema.sql` or `02_features.sql` before further setup. Those two scripts are initial database setup scripts.
3. Run `python -m backend.attendance_test`. The default connection is `127.0.0.1:5432` with PostgreSQL user `postgres`. Supply `--host`, `--port` or `--user` for another local configuration. Enter the PostgreSQL password at the hidden prompt. This test creates a randomly named disposable database and a temporary restricted login, exercises the service, then removes both. It requires a maintenance account with database and role creation rights. The portal service itself runs with its usual application login.
4. Restart the existing HTTPS API on the backend laptop using the same VS Code launcher and reachable address the team already uses. Sign in again on the client. `attendance_snapshot` should appear in `POST /snapshot` under `actions` for an account with attendance read access. Call the attendance snapshot before enabling live mode. Teammates keep the same connection profile and portal accounts.

To see precisely which source files will change, run `python install_stage7_attendance.py --check` before installing. To stage the update for Git after verification, use the command below from the project root.

```powershell
git add -- backend/attendance.py backend/attendance_setup.py backend/attendance_test.py backend/portal_service.py docs/stage7_attendance_api.md
git diff --cached --stat
```

To confirm what a GUI save wrote, run this read-only query in pgAdmin on the backend database. The institutional view in pgAdmin reflects the database login’s privileges.

```sql
SELECT cs.class_session_id, cs.topic, cs.starts_at,
       count(a.attendance_id) AS marked
FROM uslp.class_sessions AS cs
LEFT JOIN uslp.attendance AS a USING (class_session_id)
GROUP BY cs.class_session_id, cs.topic, cs.starts_at
ORDER BY cs.starts_at DESC, cs.class_session_id DESC;
```

# Authentication and permissions

Use the existing HTTPS base address and trusted team certificate. Send an HTTP POST to `/<operation>` with `Content-Type: application/json` and a JSON object. `POST /login` accepts `{"username":"group3admin","password":"<your portal password>"}` and returns `{"token":"<session token>"}`. Authenticated requests carry `Authorization: Bearer <session token>`. `POST /logout` accepts `{}`. `GET /health` checks connectivity. The desktop client already manages sign-in, the bearer token and JSON decoding. Actor identity and access scope come from the server session on every request.

| Action | Required grant and scope |
| --- | --- |
| Read sessions, offerings, register, history and reports | `attendance.view` for authorised staff or active lecturers assigned to the offering. Student accounts can read personal rows with `attendance.view_own` or `attendance.view`. |
| Create a session and submit marks | `attendance.record` plus a staff role or an active lecturer assignment to that offering. |
| Correct an existing mark | `attendance.correct` plus the same offering scope. In the supplied backup the two administrator roles have this permission. |
| Read a mark’s audit trail | `audit.view` plus general `attendance.view` and staff or assigned lecturer scope. The existing institution-wide audit route also checks staff status and `audit.view`. |

A student sees only their own roster row and marks. A withdrawn or completed enrolment retains access to sessions carrying that student’s own historical marks. An account with staff status still needs the operation’s permission. A lecturer’s student enrolment in another offering cannot authorise teaching actions there. A write never accepts a caller-supplied actor, role, year, or semester.

# Identifiers and filters

Use `offering_id` to choose the specific course and term. Use `class_session_id` to load its register. Send `enrollment_id` to mark one student in that offering. Use the portal’s internal `student_id` (the existing client’s `s.id`) for history. `student_number` is the official identifier displayed by the GUI (its `s.number`). `attendance_id` identifies an existing mark. Its `version` is an opaque string returned by the API. Send it back exactly as received when correcting.

List endpoints accept `limit` (default 100, maximum 200) and `offset` (default 0). A page has exactly `items` and `next_offset`. Request more while `next_offset` is an integer. Use the same filters and ordering across pages. A new request reads current committed PostgreSQL data, so refresh from offset 0 after a change. The attendance snapshot uses a separate first page for each list, default 50.

| Filter location | Accepted keys |
| --- | --- |
| Offerings | `offering_id`, `course_id`, `semester_id`, `academic_year_id` |
| Sessions | Offering filters plus `class_session_id`, `from_date`, `to_date` |
| Register and reports | Session filters plus `student_id` |
| Student history | The required top-level `student_id` and optional session filters |
| Register status | Optional top-level `status` with one of the four lowercase values |

ID filters are positive JSON integers. Date filters use `YYYY-MM-DD` and include both boundary days, based on the session’s UTC start date. An inaccessible list filter returns an empty page. A request that targets a specific session for marking or eligibility, or a specific mark for correction, returns 404 when it is outside the user’s scope.

# Request and response examples

## POST /attendance_snapshot

Initial read for the five attendance pages. This exact response shows a student with personal attendance permission and no linked offerings. Send {"class_session_id":71} to include that session’s eligible roster, marks and summary. The offering selector stays available across the account’s scope.

```json
{}
```

```json
{
  "actions": [
    "attendance_eligible",
    "attendance_offerings",
    "attendance_register",
    "attendance_reports",
    "attendance_sessions",
    "attendance_snapshot",
    "student_attendance_history"
  ],
  "statuses": [
    "present",
    "absent",
    "late",
    "excused"
  ],
  "offerings": {
    "items": [],
    "next_offset": null
  },
  "sessions": {
    "items": [],
    "next_offset": null
  },
  "records": {
    "items": [],
    "next_offset": null
  },
  "eligible": null,
  "summary": {
    "total_sessions": 0,
    "marked": 0,
    "present": 0,
    "absent": 0,
    "late": 0,
    "excused": 0,
    "unmarked": 0,
    "percentage": null
  }
}
```

## POST /attendance_offerings

Populate the course and semester selector, including offerings with no sessions yet.

```json
{"filters":{"semester_id":4},"limit":20}
```

```json
{
  "items": [
    {
      "offering_id": 7,
      "course_id": 3,
      "course_code": "DB201",
      "course_title": "Database Systems",
      "semester_id": 4,
      "semester_name": "Semester 1",
      "academic_year_id": 2,
      "academic_year": "2026/2027",
      "starts_on": "2026-09-01",
      "ends_on": "2027-01-31"
    }
  ],
  "next_offset": null
}
```

## POST /create_class_session

Supply timestamps with an explicit UTC offset and a topic of 1–180 characters. The database enforces the term boundaries and unique offering/start pair. Success returns the new ID.

```json
{
  "offering_id": 7,
  "starts_at": "2026-11-30T09:00:00+00:00",
  "ends_at": "2026-11-30T10:00:00+00:00",
  "topic": "Relational keys"
}
```

```json
{"class_session_id":71}
```

## POST /attendance_sessions

List sessions newest-first. Filter by class_session_id to retrieve one session.

```json
{"filters":{"offering_id":7}}
```

```json
{
  "items": [
    {
      "offering_id": 7,
      "course_id": 3,
      "course_code": "DB201",
      "course_title": "Database Systems",
      "semester_id": 4,
      "semester_name": "Semester 1",
      "academic_year_id": 2,
      "academic_year": "2026/2027",
      "class_session_id": 71,
      "starts_at": "2026-11-30T09:00:00+00:00",
      "ends_at": "2026-11-30T10:00:00+00:00",
      "topic": "Relational keys"
    }
  ],
  "next_offset": null
}
```

## POST /attendance_eligible

Load currently enrolled students on or before the class’s UTC date. Existing marks are included so reopening the form does not submit them twice. A student can see only their own row.

```json
{"class_session_id":71}
```

```json
{
  "items": [
    {
      "enrollment_id": 31,
      "student_id": 12,
      "student_number": "QA-001",
      "student_name": "QA Student",
      "enrolled_on": "2026-09-01",
      "attendance_id": null,
      "status": null,
      "version": null
    }
  ],
  "next_offset": null
}
```

## POST /record_attendance

Submit 1–200 marks. The entire batch commits or rolls back together. An existing mark, a repeated enrolment, or an ineligible enrolment cannot partially overwrite the class register. An interrupted client should refresh the register before retrying.

```json
{"class_session_id":71,"marks":[{"enrollment_id":31,"status":"absent"}]}
```

```json
{
  "class_session_id": 71,
  "marks": [
    {
      "attendance_id": 501,
      "enrollment_id": 31,
      "status": "absent",
      "version": "2026-11-30T09:05:00+00:00"
    }
  ]
}
```

## POST /correct_attendance

Supply a different status, a nonblank reason (up to 2,000 characters) and the version from the latest read. The existing stored procedure updates the row, and the existing trigger writes the before and after values and actor in the same transaction.

```json
{
  "attendance_id": 501,
  "status": "late",
  "reason": "Lecturer confirmed arrival after roll call.",
  "version": "2026-11-30T09:05:00+00:00"
}
```

```json
{"attendance_id":501,"status":"late","version":"2026-11-30T09:15:00.345678+00:00"}
```

## POST /attendance_register

Retrieve actual marks. Use attendance_eligible for the pending rows of one session. The current register shows the latest status.

```json
{"filters":{"offering_id":7,"from_date":"2026-11-01"},"status":"late"}
```

```json
{
  "items": [
    {
      "offering_id": 7,
      "course_id": 3,
      "course_code": "DB201",
      "course_title": "Database Systems",
      "semester_id": 4,
      "semester_name": "Semester 1",
      "academic_year_id": 2,
      "academic_year": "2026/2027",
      "class_session_id": 71,
      "starts_at": "2026-11-30T09:00:00+00:00",
      "ends_at": "2026-11-30T10:00:00+00:00",
      "topic": "Relational keys",
      "enrollment_id": 31,
      "student_id": 12,
      "student_number": "QA-001",
      "student_name": "QA Student",
      "attendance_id": 501,
      "status": "late",
      "created_at": "2026-11-30T09:05:00+00:00",
      "version": "2026-11-30T09:15:00.345678+00:00"
    }
  ],
  "next_offset": null
}
```

## POST /student_attendance_history

Return one student’s mark history and overall figures for the same filter. Only the records page is paginated.

```json
{"student_id":12,"filters":{"academic_year_id":2}}
```

```json
{
  "records": {
    "items": [
      {
        "offering_id": 7,
        "course_id": 3,
        "course_code": "DB201",
        "course_title": "Database Systems",
        "semester_id": 4,
        "semester_name": "Semester 1",
        "academic_year_id": 2,
        "academic_year": "2026/2027",
        "class_session_id": 71,
        "starts_at": "2026-11-30T09:00:00+00:00",
        "ends_at": "2026-11-30T10:00:00+00:00",
        "topic": "Relational keys",
        "enrollment_id": 31,
        "student_id": 12,
        "student_number": "QA-001",
        "student_name": "QA Student",
        "attendance_id": 501,
        "status": "late",
        "created_at": "2026-11-30T09:05:00+00:00",
        "version": "2026-11-30T09:15:00.345678+00:00"
      }
    ],
    "next_offset": null
  },
  "summary": {
    "total_sessions": 1,
    "marked": 1,
    "present": 0,
    "absent": 0,
    "late": 1,
    "excused": 0,
    "unmarked": 0,
    "percentage": 100
  }
}
```

## POST /attendance_reports

Group by offering (default), course, student, semester or academic_year. Overall uses all rows in scope. Pagination applies only to the groups.

```json
{"group_by":"semester","filters":{"academic_year_id":2}}
```

```json
{
  "group_by": "semester",
  "overall": {
    "total_sessions": 1,
    "marked": 1,
    "present": 0,
    "absent": 0,
    "late": 1,
    "excused": 0,
    "unmarked": 0,
    "percentage": 100
  },
  "groups": {
    "items": [
      {
        "semester_id": 4,
        "semester_name": "Semester 1",
        "academic_year_id": 2,
        "academic_year": "2026/2027",
        "total_sessions": 1,
        "marked": 1,
        "present": 0,
        "absent": 0,
        "late": 1,
        "excused": 0,
        "unmarked": 0,
        "percentage": 100
      }
    ],
    "next_offset": null
  }
}
```

## POST /attendance_changes

Retrieve the original event and corrections for a visible mark, newest-first. Direct owner SQL can have a null actor_user_id; actor then contains the recorded PostgreSQL username.

```json
{"attendance_id":501}
```

```json
{
  "items": [
    {
      "audit_id": 902,
      "occurred_at": "2026-11-30T09:15:00.345678+00:00",
      "actor_user_id": 9,
      "actor": "group3admin",
      "operation": "UPDATE",
      "old_status": "absent",
      "new_status": "late",
      "reason": "Lecturer confirmed arrival after roll call."
    },
    {
      "audit_id": 901,
      "occurred_at": "2026-11-30T09:05:00+00:00",
      "actor_user_id": 15,
      "actor": "lecturer01",
      "operation": "INSERT",
      "old_status": null,
      "new_status": "absent",
      "reason": null
    }
  ],
  "next_offset": null
}
```

# Reports and nulls

`total_sessions` counts distinct visible classes, including classes with no marks. `marked` includes all four statuses. `unmarked` counts currently eligible enrolment/session pairs without a mark. Historical marks remain in the totals after withdrawal. A student group starts appearing when the student has an eligible session or a historical mark; a direct history lookup can return zero totals.

The percentage matches `uslp.v_attendance_summary`: 100 × (present + late) / (present + late + absent), rounded to two decimals. Excused marks and unmarked rows stay outside that denominator. With no qualifying marks, `percentage` is `null`; display “No qualifying marks yet.” With a qualifying mark and all marks absent, display 0%. Overall, course, semester and year rates use the underlying counts. The totals include each physical class once even if multiple students or co-lecturers are associated with it.

# HTTP errors and recovery

Successful POST requests return HTTP 200. An error response has one key, for example `{"error":"The mark has changed. Refresh before correcting it."}`. All write failures roll back the request.

| HTTP | Meaning | Client action |
| --- | --- | --- |
| 400 | Missing, unknown or invalid field, status, ID, timestamp or reason | Show the error and retain form inputs. |
| 401 | Missing or expired session, inactive account or failed login | Sign in again. |
| 403 | Missing permission or unsupported client/origin | Show the permission message. |
| 404 | Unknown action or unavailable target in a targeted operation | Refresh selection. On an old server, inspect snapshot actions. |
| 409 | Duplicate session/mark, ineligible enrolment, stale version or a database constraint/concurrency conflict | Refresh the relevant register and review the row. The existing service may also return this status for missing database grants. |
| 413 | Invalid request size | Keep each mark batch within the existing 32 KiB attendance request limit. Each batch is its own transaction. |
| 503 | Database or service unavailable | Check the backend connection and availability. |

# Connect the live frontend

Use the existing signed-in portal client. The action passed to `request` is the URL path without the leading slash. The call below reads PostgreSQL through the backend and works without PostgreSQL on the GUI machine.

```python
state = self.portal.request("attendance_snapshot")
sessions = state["sessions"]["items"]
if sessions:
    session_id = sessions[0]["class_session_id"]
    roster = self.portal.request("attendance_eligible", class_session_id=session_id)
    rows = roster["items"]
```

After recording or correcting, fetch the register and reports again. To see a change committed in pgAdmin, call the same read operation on refresh. This API uses request/response reads. Automatic on-screen updates require the PyQt6 client to poll or refresh after an action. Before switching preview to live, open the same offering with a lecturer and an unrelated account and verify the scope on the team’s service.

# If the installer encounters custom service routing

Run `python install_stage7_attendance.py --extract` to unpack the readable modules and contract into a new `stage7_export` folder. Integrate the modules into `backend` alongside `portal_data.py`. In `backend/portal_service.py`, import `attendance` with `from . import attendance`. In `PortalService.request`, the unknown-operation guard must also require `operation not in attendance.OPERATIONS`. Include `operation in attendance.OPERATIONS` in the existing repeatable-read transaction condition. After `Access.load` and before ordinary action dispatch, insert the following branch.

```python
if operation in attendance.OPERATIONS:
    return attendance.dispatch(conn, who, operation, fields, require_fields)
```

Wrap the existing `snapshot(conn, who)` call with `attendance.advertise(snapshot(conn, who), who)`. Keep subsequent gradebook and other action additions. In the `audit_log` branch verify `who.staff` and `"audit.view" in who.permissions` before returning the general log. Run the integration test against the edited service.
