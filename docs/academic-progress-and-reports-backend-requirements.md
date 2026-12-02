# Academic progress and reporting integration notes

## Current frontend data sources

- The authenticated `snapshot` supplies only the student, course, enrolment, lookup, user and action data returned for the signed-in account.
- The existing `gradebook` operation supplies offerings, assessments and published marks when the account has the `gradebook` action. The frontend displays published percentages only; it does not infer final course grades or GPA.
- The existing `attendance_snapshot` operation is used for attendance reporting only when that action is present. Its response is read defensively; no attendance statistics are fabricated.
- Existing timetable, assignment, submission, finance and notification screens remain their own modules. The central report screen does not claim cross-module exports where those modules do not expose a confirmed report contract.

## Still needed for official academic progress

Provide an authorized academic-progress and transcript read contract for a student's semester results, final course results, attempted and earned credits, transcript data, and any GPA/CGPA values. The contract must specify the university-approved grade-point mapping, credit-attempt/earned rules, rounding policy, repeat-course handling, and how incomplete or withdrawn results are treated. If the backend does not calculate GPA/CGPA, publish the approved rules before the frontend implements calculations.

Official alerts, academic standing, progression decisions, warning thresholds, and advisor notes also require backend-provided statuses and role authorization. The frontend intentionally creates no official alerts from marks or missing data.

## Preview-only assumptions

Academic Progress preview rows are fictional, hand-authored course examples. Registered and earned credit values are explicit sample inputs; the frontend sums those values only to demonstrate the display and does not infer earned credits from marks or course status. Preview performance charts show simple arithmetic averages of the fictional percentages in the selected group. They are illustrative marks, not official grades, GPA/CGPA, target attainment, or progression decisions. No GPA formula, grade scale, rounding rule, or academic warning threshold is assumed.

## Still needed for central reports

The current client does not expose a confirmed general report-generation operation or a unified cross-module report contract. To support authoritative filtered reports, provide documented, permission-scoped data operations for report categories and filters, including pagination/total counts where appropriate. Define which roles can read student, lecturer workload, attendance, assignment/grading, academic performance, timetable, and finance data. Finance access must stay limited to finance-authorized users.

Lecturer summary data such as upcoming classes, submission totals, pending grading, and recent teaching activity is not in the general snapshot. If these summaries are needed, provide a documented lecturer-scoped read contract or confirm the existing module operations and response formats. No action or endpoint name is assumed by this frontend.

## Export limits

CSV export currently exports the rows visible in the selected report from the loaded snapshot. It is not a server-generated official report, and the frontend does not add official signatures, stamps, or data absent from the account's authorized scope.
