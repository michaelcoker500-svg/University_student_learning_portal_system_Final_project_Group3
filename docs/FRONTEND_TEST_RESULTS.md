# Offline test record

The command python -m unittest discover -s tests completed 96 tests successfully in the reviewed project with QT_QPA_PLATFORM=offscreen. Seven tests in tests/test_academic_services.py are new. No live backend validation, PostgreSQL connection, real account, or production upload was used.

| Coverage | Result |
|---|---|
| One supplied capability per each of five simulated roles, preview menu exclusion | Passed |
| Background search, duplicate task guard, offset pagination, denial retaining records and valid empty results | Passed |
| Registration request and calendar cancellation field selection, invalid registration state | Passed |
| Simulated pending request cancellation followed by list refresh | Passed |
| Atomic file write and unsupported extension rejection | Passed |
| Mock transport method, JSON, bearer header, 401, 403, 503, malformed body, timeout | Passed |
| Rejected malformed snapshot preserves cached records | Passed |

A menu fixture does not test database permissions. A mock response does not establish server success. All remaining actions in the mapping are source connections unless explicitly marked mock-tested. Complete per-action response, failure, concurrency, cross-role, real file, QR device and visual tests remain pending.
