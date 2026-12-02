# Finance API requirements

The current frontend API client and snapshot do not contain finance operations. The finance UI is preview-only until these operations and access rules are documented and implemented by the backend team. The frontend does not call guessed endpoints.

## Read operations

- Retrieve fee structures, including programme, academic year, semester, named fee categories, amounts, and versions.
- Retrieve an authorized student's fee account and fee breakdown.
- Retrieve payment history and payment details, with bounded date, programme, method, status, and student filters.
- Retrieve receipts, fee statements, and finance reports from authoritative records.
- Return approved programmes, academic years, semesters, fee categories, and payment methods for the signed-in user's permissions.

## Write and correction operations

- Create and update fee structures with server-side validation and duplicate-period protection.
- Record a payment with student, amount, date, method, reference, academic period, fee category, and optional notes.
- Enforce idempotency or unique reference handling so a retry cannot record the same payment twice.
- Provide an authorized reversal/correction operation that preserves the original record, reason, operator, timestamp, and audit trail; do not silently delete or overwrite payments.

## Security and finance rules

- Enforce administrator, finance staff, and student permissions on every request. Students can retrieve only their own account and payment documents. Lecturers have no finance access unless a separately approved permission is provided.
- Return stable payment and structure identifiers, version information, validation errors, and conflict responses.
- Define currency, rounding, overpayment/refund handling, receipt numbering, statement issue dates, and timezone rules before live totals or printable documents are enabled.
- Do not expose bank or mobile-money credentials to the client. Payment processing/provider confirmation is a separate backend integration.

No live finance verification or database changes were performed for this frontend stage.
