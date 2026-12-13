# Timetable API requirements

The frontend timetable module is preview-only until these operations are added to the documented portal API. The current snapshot and action list contain no timetable records or timetable actions. The frontend does not call guessed routes.

## Read operations

- List timetable entries with date range and optional course, lecturer, room, programme, academic year, semester, and weekday filters.
- Retrieve a student's authorized timetable and a lecturer's assigned timetable.
- Retrieve authorized course, lecturer, classroom, programme, academic-year, and semester options for scheduling.
- Return class status and optional notes, with clear treatment for cancelled and rescheduled entries.

## Write operations

- Create and update a timetable entry with course/offering, lecturer, classroom, programme, academic year, semester, teaching day or date range, start/end times, status, and optional notes.
- Cancel or delete an entry according to the university's retention policy.
- Check lecturer, classroom, and course conflicts on the server when creating or updating an entry.

## Contract and access requirements

- Include stable identifiers and record versions for updates; define conflict responses and validation errors.
- Enforce student, lecturer, and academic staff access on the server. A client-side filter is not an access control.
- Return only a student's enrolled courses and a lecturer's assigned classes for personal timetable operations.
- Define whether entries repeat weekly, their effective dates, timezone, and daylight-saving behavior.
- Provide pagination or a bounded date range for large schedules.
- Make timetable changes auditable and return the saved record so the client can refresh from authoritative data.

These operations must be documented and implemented by the backend team before live timetable viewing or editing can be enabled.
