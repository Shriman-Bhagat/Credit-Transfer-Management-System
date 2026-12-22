# CTMS • Team T019 • Credit Transfer Management System

An upgraded course-work candidate for the LNMIIT Software Engineering Lab. React UI, FastAPI REST API, PostgreSQL persistence, protected document storage. SRS baseline: T019.pdf (Assignments 1–7). Original upload preserved separately. **Do not claim production-ready or verified 300-user capacity until the tests pass.**

## Architecture / workflow

Browser → Nginx static React frontend + same-origin API proxy → FastAPI workers → PostgreSQL and private document volume.

Student saves/edits draft or submits → eligible Department Coordinator reviews document and maps one course → HOD/Dean approves/rejects → academic record created on final approval → Academic Office confirms (and only office can make an audited correction). A pending request may be withdrawn. Rejection stops workflow. Status history and notifications are persisted.

## 1. Run on Windows with Docker Desktop

Extract ZIP; open PowerShell inside the extracted CTMS-T019 folder (where docker-compose.yml is). Docker Desktop must be running. Allocate at least 4 GB RAM for demo; start with 8 GB/4 cores for 300-user testing and measure rather than assuming capacity.

```powershell
docker compose up -d --build --wait
docker compose ps
```

- Browser: http://localhost:5173
- Health: http://localhost:5173/health
- DB readiness: http://localhost:5173/ready
- Swagger / OpenAPI: http://localhost:8000/docs (demo loopback only; login with JSON first then authorize bearer token)

Local demo accounts (synthetic only):

| Role | Email | Password |
|---|---|---|
| Student | student@ctms.example.com | Student123! |
| Coordinator | coordinator@ctms.example.com | Coordinator123! |
| HOD/Dean | dean@ctms.example.com | Dean123! |
| Academic Office | office@ctms.example.com | Office123! |
| Admin | admin@ctms.example.com | Admin123! |

Use separate browser sessions or sign out between roles. Register a synthetic CSE student, submit a PDF, review and map as coordinator, approve as HOD, confirm as office, sign back into student to see credits/history/notifications. Exercise rejection, duplicate requests, editing a draft, withdrawal, course maintenance, report filters and role change.

```powershell
docker compose logs -f backend
docker compose down
```

Data persists in named volumes. For a fresh *disposable demo only*, delete volumes with `docker compose down -v`; this permanently deletes demo data and documents.

## 2. Run automatic acceptance tests

Open another PowerShell terminal in project root.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r tests/requirements.txt
python tests/acceptance.py
```

Uses real HTTP calls to the demo stack and actual PostgreSQL; no mocked database. Includes negative cases, state transitions, student record isolation, document roles, audit, date filtering, logout, concurrent duplicate submission and final-decision races. Test accounts and course fixtures are synthetic; test creates data. Run against a dedicated local stack only. GitHub Actions performs the same Compose build and acceptance suite on push/PR.

## 3. Load test 300 simultaneous users with Locust

Use a fresh demo DB (destructive reset ONLY if disposable). Create 300 synthetic users (password hashes take time):

```powershell
docker compose exec backend python -m app.seed_load
mkdir load-results
locust -f tests/locustfile.py --host http://localhost:5173
```

Open http://localhost:8089, enter **300 users**, spawn rate **10 users/s**, press Start. Keep 300 active for at least **five minutes**. Wait for login ramp. Then stop and inspect statistics. For reproducibility use a six-minute headless run:

```powershell
locust -f tests/locustfile.py --host http://localhost:5173 --headless -u 300 -r 10 -t 6m --csv load-results/students --csv-full-history --html load-results/students.html
```

Mixed workload (296 students + 4 staff, including mapping and approvals), on a fresh demo stack:

```powershell
docker compose exec backend python -m app.seed_load
locust -f tests/locust_mixed.py --host http://localhost:5173 --headless -u 300 -r 10 -t 6m --csv load-results/mixed --csv-full-history --html load-results/mixed.html
```

Use a single Locust process for this test; distinct synthetic students are allocated per process. Staff demo credentials are intentionally known. Do not target public/production infrastructure. Student workload uses 2–5s think time, read-heavy browsing and multipart submissions. Mixed workload adds staff review, office search/report and admin monitoring. No real documents or records.

### Proposed measurable acceptance criteria (not provided by faculty)
- CSV history shows 300 active users for ≥5 minutes. 300 logged-in users with think time ≠ 300 requests per second.
- Aggregate request failures ≤1%, overall p95 response time ≤2 s; Locust exits non-zero for these two failures. Assess each endpoint separately: dashboard/search p95 ≤1s, multipart submit/decision p95 ≤2s (proposed). No unexpected 401/403/409/5xx in nominal synthetic workload.
- No missing documents, duplicate pending request, double decision or duplicate academic record; acceptance tests pass again.
- No worker crashes, OOM, pool timeouts, or sustained saturation. Inspect `docker stats`, backend logs, DB connections and disk usage. Capture HTML/CSV, CPU/RAM and dataset/request counts.
- Test actual typical/large documents and realistic course/request histories (default fixtures use tiny signature-bearing synthetic files), ramp-up 50 → 100 → 200 → 300, burst logins, soak ≥30 min, backup/restore on staging.
- If thresholds fail, investigate endpoint timings and DB plans before adding workers. Repeat on actual hosting hardware. The 300-user claim is an acceptance target, not a verified result.

## 4. Proposed deployment path (not deployed)

See `compose.production.yml` for single-host staging: 4 backend workers, per-worker 10 pooled connections + 5 overflow (max 60, below PostgreSQL default 100 if unchanged), Nginx serves production assets and proxies same-origin API, no DB/backend public port and no demo seed. Shared upload volume supports workers on one host. For multiple hosts replace with private durable object storage, managed DB, coordinated migrations, centralized rate limiting and monitoring. More workers are not always faster; profile CPU and memory, including Argon2 login hashing.

Before starting, create an ignored root `.env` with a unique strong URL-safe/hex DB password (avoid URL-reserved characters), a strong secret generated securely, and authorized HTTPS origin. Never reuse demo secrets. Example keys (replace values, never commit):

```
POSTGRES_PASSWORD=YOUR_RANDOM_HEX_PASSWORD
SECRET_KEY=YOUR_LONG_RANDOM_HEX_SECRET
FRONTEND_ORIGINS=https://your-own-domain.example
```

```powershell
docker compose -p ctms-staging -f compose.production.yml up -d --build --wait
docker compose -p ctms-staging -f compose.production.yml exec backend python -m app.provision_admin
```

Production Nginx is bound to loopback port 8080; place external HTTPS proxy before it. Admin provisions student accounts and assigns staff roles; public registration disabled. Run `python -m app.purge_sessions` periodically inside backend. Add HTTPS certificate renewal, login/IP rate limiting, HTTP request size/timeout limits, backups of DB and uploads, offsite encrypted backups, restore drills, audit/database least privilege, monitoring and alerts, malware scanning and privacy/retention controls. Do not upload real transcripts to demo/staging without authorization. Test fresh DB and legacy migration in backup first; use versioned Alembic migrations before sustained production deployment.

## 5. Version control — GitHub

Create a **private empty** GitHub repository manually, e.g. CTMS-T019. In this folder:

```powershell
git init
git add .
git status
git commit -m "CTMS: complete SRS audit, workflow hardening and test harness"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/CTMS-T019.git
git push -u origin main
```

Review `git status` before commit. .gitignore excludes .env, virtual environments, node_modules, uploads, logs, generated test reports and database files. Never commit real transcripts, credentials, institutional/student data, certificates or GitHub tokens. Use GitHub credential prompt/manager or short-lived token; do not embed password/token in remote URLs. No remote repository has been created or pushed by this review. Use feature branches, meaningful commits, PR reviews, CI checks and tagged releases. Record evidence and update docs per change.

## 6. Documentation

- docs/SRS-AUDIT.md — all 30 FR, all 12 BR, 18 NFR, 17 AC, consistency decisions, remaining work
- docs/VERIFICATION.md — exactly which tests were and weren't executed
- docs/VIVA.md — how and why the system works
- tests/acceptance.py — black-box acceptance and concurrency checks
- tests/locustfile.py, tests/locust_mixed.py — load testing
- .github/workflows/ci.yml — proposed CI execution

No fabricated test numbers. Review actual results before reporting SRS completion.
