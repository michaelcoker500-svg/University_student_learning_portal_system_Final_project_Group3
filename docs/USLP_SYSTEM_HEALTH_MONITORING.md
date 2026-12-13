# Release 23 · Operations

GET /health checks connectivity only. Use python -m backend.check_release to check local schema and runtime grants. Authenticated POST /admin_health returns postgres_version, database_bytes, server_time and due_jobs. A rising due_jobs count may mean the author lost permission, the scheduler stopped or delivery failed. Check the backend terminal. The host polls every 30 seconds in batches of 50 and skips locked jobs. Disabled or unassigned authors cannot deliver course notices.

Monitor disk space, database growth, overdue jobs, service availability and the last successful recovery drill. Keep SQLSTATE diagnostics private. When a client connects to an old host, check its profile, restart the updated service and sign in again. No external monitoring agent or automatic paging is installed.
