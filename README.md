# University Student Learning Portal

Group 3 · Limkokwing University, Sierra Leone · Release 26

The portal connects student registration, teaching and assessment in one desktop application. A lecturer can publish an assignment for an offering, an enrolled student can submit work, and the lecturer can review that submission. The same offering links the timetable, attendance register and gradebook.

**Start here** — For a demonstration without a server, use the offline preview. For shared records, one computer runs PostgreSQL and the Python HTTPS service. Everyone else runs the PyQt6 client with a team connection profile.

## Portal screenshots

[![Administrator dashboard with academic totals, lesson progress and registration shortcuts](docs/screenshots/dashboard.png)](docs/screenshots/dashboard.png)

The administrator dashboard brings student registration, enrolment and reporting together. The screens below show how staff move from sign-in to managing records and reviewing progress. These captures use sample data in offline preview mode. Select an image to view it at full size.

| Sign-in and team connection | Lecturer dashboard |
| --- | --- |
| [![Choose a team connection, activate an invitation or sign in](docs/screenshots/login.png)](docs/screenshots/login.png) | [![Lecturer overview of courses, assignments and submissions](docs/screenshots/lecturer.png)](docs/screenshots/lecturer.png) |
| **Student directory** | **Course catalogue** |
| [![Search students by ID or filter by programme](docs/screenshots/students.png)](docs/screenshots/students.png) | [![View course credits, departments and assigned lecturers](docs/screenshots/courses.png)](docs/screenshots/courses.png) |
| **Enrolment register** | **Academic analytics** |
| [![Review enrolments by course, year and semester](docs/screenshots/enrolments.png)](docs/screenshots/enrolments.png) | [![Explore programme distribution, enrolment status and lesson progress](docs/screenshots/analytics.png)](docs/screenshots/analytics.png) |

## Open the project in VS Code

Open the folder containing `main.py`, `frontend` and `backend`. Choose **Python: Select Interpreter** in the Command Palette. The team uses Python 3.13 on Windows. Run commands in the VS Code terminal from that folder.

### Offline preview

```powershell
python -m pip install -r frontend/requirements.txt
python main.py --demo
```

The preview uses sample records in memory. Changes disappear when you close it. In Run and Debug, select **Frontend - offline preview**.

### Shared database host

These steps assume the team database is already configured. For a replacement laptop, restore the private backup first and follow the [recovery guide](docs/USLP_BACKUP_AND_RECOVERY.md). Check the database name before applying any migration.

```powershell
python -m pip install -r backend/requirements.txt -r frontend/requirements.txt
python -m backend.check_database
python -m backend.check_release
```

Select **Backend + live GUI (database laptop)** in Run and Debug. Enter the host's IPv4 address on the team network. Use `127.0.0.1` only when every client runs on the same computer. Keep the service running and share the generated team profile privately. Clients need access to the HTTPS service on TCP port 8765. PostgreSQL credentials stay on the host.

The release checker verifies the Release 24 foundation. To check Release 26, sign in with an authorised account and run the live check below. See [Release 26 notes](docs/TEAM26.md) for migration details. Skip old installers and migration scripts on an up-to-date host.

### Live desktop client

```powershell
python -m pip install -r frontend/requirements.txt
python main.py
```

Choose the connection file supplied by the host and sign in with your own account. Alternatively select **Frontend - live GUI** in Run and Debug. If the host moves to a new network, request its updated profile.

## What to demonstrate

| Area | Workflow |
| --- | --- |
| Student records | Search by official ID, open a profile and check the programme and admission date. Roster position is a display value. |
| Course management | Create a semester offering, assign a lecturer and enrol students in that offering. |
| Classes and timetable | Review class membership, scheduled lessons and rooms. |
| QR attendance | Open a window during a scheduled class. Check in with an enrolled student and verify the register. Refreshing a code invalidates the previous one. |
| Coursework | Publish materials and assignments. Submit a file of up to 5 MiB before the deadline and review it from the teaching account. |
| Results | Review permitted marks, academic progress and transcripts. Confirm the applicable grading rules before using official results. |
| Administration | Review notifications, accounts and audit history. Finance users can record payments and reversals. The portal does not transfer money. |

Actions depend on the account's permissions and the records it can access. Closing an attendance window can mark unrecorded eligible students absent. Use a practice offering for demonstrations.

## Verify a change

Install both dependency lists on the development computer before running the full suite.

```powershell
python -m unittest discover -s tests
```

With the host running and a saved team profile, check the HTTPS connection and an authorised Release 26 operation.

```powershell
python check_team26.py --login
```

A successful local test run covers a different question from a live check. For the final rehearsal, submit coursework on a second computer, refresh the lecturer's view and confirm another student cannot see the submission.

## Repository guide

| Location | Contents |
| --- | --- |
| [main.py](main.py) and [frontend](frontend/) | Desktop entry point, screens, API client and offline preview |
| [backend](backend/) | HTTPS service, access checks and business rules |
| [backend/database](backend/database/) | PostgreSQL schema and versioned SQL changes |
| [tests](tests/) | Automated regression tests |
| [docs](docs/) | [Live API](docs/LIVE-API.md), [academic records](docs/USLP24_API.md) and [team operations](docs/TEAM26.md) |
| [database_submission](database_submission/) | Earlier assessment materials for an isolated database. Some inventory counts predate Release 26. Keep these scripts away from the shared database. |

## Contributing

Start new work from an updated `main`, use a short-lived branch and review the staged changes before committing. Use a regular merge when retaining individual commits matters. Coordinate database migrations with the host operator. A Git push distributes source code only.

Keep database backups, connection profiles, keys, passwords, invitations, private student data and local machine settings out of Git. Share a redacted error message when reporting a problem.

## License

This project is licensed under the MIT License.

Copyright © 2026 Group 3 — University Student Learning Portal System.

See the [LICENSE](LICENSE) file for full licensing terms.