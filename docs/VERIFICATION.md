# Verification evidence — 22 December 2026

## Executed in the review environment

- Extracted original archive and read the full text of the 101-page T019 lab submission, including SRS sections 11–28, acceptance criteria, lifecycle, detailed design and concurrency specification.
- Inspected the React frontend, all FastAPI source files, database models and Docker configuration.
- Ran Python bytecode compilation of every revised application and test module with no syntax errors.
- Parsed both Compose YAML files, the CI YAML, package manifest and package lock with available parsers.
- Ran Node syntax checks on api.js and vite.config.js.
- Verified the original upload remains unchanged; the revised project is a separate directory.

## Not executed — blockers

- Docker / PostgreSQL server and Locust are not installed on this review machine.
- SQLAlchemy, psycopg, pwdlib and email-validator are not installed. Dependency installation from PyPI failed due restricted network; npm offline installation lacks cached dependencies.
- Therefore no FastAPI startup, real database migration, UI build, browser workflow, HTTP acceptance suite or Locust benchmark has been verified here.
- No invented throughput / latency / pass percentages. All runtime tests remain pending. Use the commands in README and record actual output.
- JSX was revised by source inspection, but its compilation and browser behavior remain unverified.

## Required sign-off gates

1. Build containers; /health and /ready must return 200.
2. Run acceptance.py on a disposable clean database, all assertions passing.
3. Manually test the five browser roles and responsive layout; verify latest report and audit history after refresh. Test Chrome and Edge/Firefox.
4. Run Locust student-only workload and then mixed workload on a clean demo stack; observe 300 active users for at least five minutes; no unexpected data corruption, duplicate approvals, or disclosure.
5. Save the Locust HTML/CSV and CPU/memory/database observations; repeat on intended staging host.
6. Verify backup and restore of both DB and upload volume; confirm TLS, rate limits, secret management, retention policy, and disabled demo seed/registration before production.
