# Credit Transfer Management System (CTMS)

**One application. A traceable decision trail. A consistent academic record.**

CTMS is a full-stack academic services platform that manages the transfer of credits earned through external courses, exchange programmes and transfer admissions. It brings together student applications, supporting documents, departmental course-equivalence reviews, final decisions and academic record management in a single, role-based application.

Rather than treating credit transfer as a form submission alone, CTMS models it as a controlled workflow. Every request has an identifiable owner, a current stage, authorized reviewers and a persistent history. The outcome is a credit record derived from an approved course mapping, with confirmation and corrections controlled by the Academic Office.

![React](https://img.shields.io/badge/Frontend-React-149ECA?logo=react&logoColor=white)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Infrastructure-Docker-2496ED?logo=docker&logoColor=white)
![Locust](https://img.shields.io/badge/Testing-Locust-649547)

| Five user roles | 300 concurrent virtual users | 139,971 HTTP requests | 0 reported failures |
|---|---|---|---|
| Distinct responsibilities | Local load-test peak | Across two recorded runs | Within those workloads |

## Contents

- [Problem and approach](#problem-and-approach)
- [User roles and application walkthrough](#user-roles-and-application-walkthrough)
- [Credit-transfer lifecycle](#credit-transfer-lifecycle)
- [System architecture](#system-architecture)
- [Database and consistency](#database-and-consistency)
- [Authentication and security](#authentication-and-security)
- [REST API](#rest-api)
- [Scalability and performance](#scalability-and-performance)
- [Run locally](#run-locally)
- [Testing and verification](#testing-and-verification)
- [Deployment and operational boundaries](#deployment-and-operational-boundaries)
- [Repository structure](#repository-structure)

## Problem and approach

An academic credit-transfer request involves more than recognizing an external course. Its supporting evidence must be reviewed, the equivalent internal course identified, the accepted credit value determined and the final decision recorded. When these activities are separated across emails, spreadsheets and documents, ownership can become unclear, records can diverge and students may have difficulty determining the status of their applications.

CTMS addresses these problems through four interconnected capabilities:

- **Centralized applications:** students maintain their own requests, attach evidence and track progress.
- **Controlled academic review:** a department coordinator records course equivalence; an HOD/Dean makes the final decision. The academic judgement remains with these reviewers, rather than an automated equivalence algorithm.
- **Consistent credit records:** one academic record is created for each finally approved request, using the credit value captured in its course mapping.
- **Accountability:** permissions, decision history, audit events, notifications and reports provide visibility into the process without giving every user unrestricted access.

The platform supports transfer admission, exchange and elective requests. Its scope is credit-transfer management; it does not automatically assess transcript authenticity, award degrees or synchronize credits with an external university ERP.

## User roles and application walkthrough

The following screenshots are from the running CTMS application, populated exclusively with demonstration and synthetic test data.

### 1. Student — application owner

Students can register in the local demo, or receive an administrator-provisioned account in staging. The student initiates the process, enters the external institution, course code, title and credits, selects the request category and attaches supporting documents. A draft can be saved before submission and edited until it is submitted. Pending submissions can be withdrawn.

Students can track their own status and reviewer comments, receive in-app notifications and view their transferred-credit records and confirmation status. Every student's access is scoped to their own requests and records at the API level; changing an identifier in a URL does not grant access to another student's data.

![Student dashboard with request status summary and transferred-credit profile](docs/screenshots/student-dashboard.webp)

*The dashboard combines application creation, status summaries and the student's academic profile.*

### 2. Department Coordinator — course-equivalence reviewer

The coordinator receives pending requests belonging to their department. They examine the supporting evidence, select an active internal course from the reference catalogue and record a comparison note. Mapping preserves both the source credit value and the internal course credit value.

The coordinator must complete a mapping before approving a request; rejection requires a reason. Approval forwards the request to final review, whereas rejection ends its approval workflow. The coordinator can also revisit their own decisions within their department.

![Coordinator decision history showing approved and rejected requests](docs/screenshots/coordinator-history.webp)

*The reviewer can switch between the pending queue and previously decided requests. Later final-stage decisions remain visible in the request's current status.*

### 3. HOD / Dean — final academic decision

The HOD/Dean receives requests that have successfully passed coordinator review. This role examines the request, evidence and recorded course mapping before approving or rejecting it. It cannot bypass the coordinator's review or create arbitrary credit records.

A final approval creates the academic record within the same database transaction as the decision and associated audit event. A final rejection requires an explanation and does not create a record. The student and relevant office users are notified of the outcome.

![HOD and Dean pending review queue and notifications](docs/screenshots/hod-review-queue.webp)

*Final-review queue with coordinator-approved requests and outstanding notifications.*

![HOD and Dean decision history](docs/screenshots/hod-decision-history.webp)

*Decision history distinguishes final approvals from final rejections.*

### 4. Academic Office — academic record custodian

The Academic Office handles post-approval record management. It confirms newly created credit records and, when necessary, corrects a confirmed record's accepted course or credits. A correction requires a reason and retains the previous and new values in the audit history.

The office can search finalized requests by student, email, course, request identifier, department, status and submission date. It also generates workflow summaries and date-filtered processed-request reports, with CSV export of status counts for institutional reporting.

![Academic Office records with confirmation and edit actions](docs/screenshots/academic-office-records.webp)

*Final approval and record confirmation are intentionally separate: a request may have an academic record that is still pending office confirmation.*

![Academic Office workflow summary and finalized request search](docs/screenshots/academic-office-reports.webp)

*Operational reporting and searchable records. The displayed totals are application-level synthetic requests, not HTTP load-test request counts.*

### 5. Administrator — platform configuration and oversight

Administrators maintain the user directory and internal course catalogue, create accounts, assign roles and departments, and activate or deactivate users and courses. Administration also includes access to workflow reports and audit logs.

The role deliberately does not inherit academic approval or academic-record editing permissions. This separation of duties prevents platform configuration privileges from silently becoming authority to award credits.

![Administrator course reference catalogue](docs/screenshots/admin-course-reference.webp)

*Course reference data includes course code, title, credit value, department and active status.*

![Administrator account and role management](docs/screenshots/admin-accounts.webp)

*Account management enables role assignment, department updates and access revocation.*

## Credit-transfer lifecycle

CTMS represents the approval flow as a state machine rather than allowing unrestricted updates to a status field. Each transition requires an appropriate role, a valid current state and the corresponding business conditions.

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Save draft
    [*] --> SUBMITTED: Submit directly
    DRAFT --> DRAFT: Edit draft
    DRAFT --> SUBMITTED: Complete details and attach evidence
    SUBMITTED --> COORDINATOR_APPROVED: Coordinator approves mapped course
    SUBMITTED --> COORDINATOR_REJECTED: Coordinator rejects
    SUBMITTED --> WITHDRAWN: Student withdraws
    COORDINATOR_APPROVED --> FINAL_APPROVED: HOD or Dean approves
    COORDINATOR_APPROVED --> FINAL_REJECTED: HOD or Dean rejects
    COORDINATOR_APPROVED --> WITHDRAWN: Student withdraws
    COORDINATOR_REJECTED --> [*]
    FINAL_REJECTED --> [*]
    WITHDRAWN --> [*]
    FINAL_APPROVED --> [*]
```

| State | Next controlling role | Required condition or outcome |
|---|---|---|
| `DRAFT` | Student | Editable; can be submitted when complete |
| `SUBMITTED` | Coordinator | Evidence attached and active coordinator available in the student's department |
| `COORDINATOR_APPROVED` | HOD / Dean | One course mapping exists and an active final reviewer is available |
| `COORDINATOR_REJECTED` | None | Rejection reason recorded; terminal |
| `FINAL_APPROVED` | Academic Office for the separate record | Academic record created; request decision is terminal |
| `FINAL_REJECTED` | None | Rejection reason recorded; terminal |
| `WITHDRAWN` | None | Pending review stopped by student; terminal |

The request stores its current status and review stage separately. On submission, the department is captured on the request and the coordinator queue is scoped to that department. Final review is available to active HOD/Dean users. Successful transitions generate persisted audit entries and recipient-specific notifications.

Once final approval is recorded, **record confirmation is a separate operation, not another request approval state**. The office may confirm the record and subsequently make an audited correction, while the original final decision remains intact.

## System architecture

CTMS uses a **layered, containerized modular monolith**: a React single-page application, one FastAPI backend organized by domain, PostgreSQL for transactional data and a private volume for uploaded documents. This keeps the deployment simple while allowing the frontend, business logic and persistence layers to evolve independently.

```mermaid
flowchart LR
    B["Browser / React UI"]
    N["Nginx reverse proxy"]
    S["Built React static assets"]
    F["FastAPI / Uvicorn workers"]
    P[("PostgreSQL 16")]
    D[("Private document volume")]
    B <-->|"HTTP / HTTPS via external TLS proxy"| N
    N -->|"Static files and SPA routes"| S
    N <-->|"/api, health, readiness"| F
    F <-->|"SQLAlchemy connection pools"| P
    F <-->|"Authorized file I/O"| D
```

### Technology choices

| Component | How it is used | Why this design |
|---|---|---|
| **React + Vite** | Component-based role workspaces; Vite builds the frontend into static assets. | Separates UI concerns from business rules and avoids a development-server dependency in deployment. |
| **Nginx** | Serves the built application and forwards same-origin API requests. | Static files do not consume API worker capacity; same-origin routing avoids unnecessary cross-origin configuration in the normal browser path. |
| **FastAPI + Pydantic** | REST endpoints, typed schemas, request validation, dependency-based authentication and OpenAPI documentation. | Establishes a clear API contract and centralizes validation and business rules. |
| **Uvicorn** | Runs multiple independent API worker processes. | Allows concurrent request processing and use of multiple CPU cores, subject to hardware and database limits. |
| **SQLAlchemy + psycopg** | Maps relational models to Python objects and manages database sessions, queries and transactions. | Keeps persistence logic explicit while retaining PostgreSQL constraints and locking semantics. |
| **PostgreSQL 16** | Stores users, requests, approvals and records as related entities. | Referential integrity, transactions, uniqueness and row-level locking are central to correctness when users act concurrently. |
| **Private document volume** | Stores uploaded file bytes; PostgreSQL stores document metadata and ownership. | Avoids exposing documents as frontend assets and keeps binary payloads out of normal relational queries. |
| **Docker Compose** | Defines frontend, backend and database services, internal networking, health checks and volumes. | Provides consistent startup and reproducible local/staging environments with persistent data. |

The backend remains a single application because the workflow is tightly coupled: approval, audit and academic record creation need a common transaction. Splitting these into independently deployed services now would introduce distributed consistency and operational overhead without demonstrated benefit.

### How a request travels through the system

1. React collects the form data and attaches the bearer token to an HTTP request. Supporting documents are sent as multipart form data.
2. Nginx forwards the API call to a FastAPI worker while serving frontend assets independently.
3. The backend verifies the session, checks the current user's role and ownership or department scope, validates data, and applies the workflow rules.
4. SQLAlchemy uses a pooled PostgreSQL connection. Operations that modify a request or decision run inside a database transaction. Document uploads also write the authorized file content to the private volume.
5. The API returns structured JSON or an appropriate error status. The UI updates its view from the server response.

Frontend role-based navigation is a usability feature, not a security boundary. Server-side checks determine what actions and records a user may access.

## Database and consistency

The schema separates the request, course reference, mapping, actual decisions and resulting academic record. This prevents a later catalogue update from automatically overwriting the credit value already accepted for a request.

```mermaid
erDiagram
    USERS ||--o{ TRANSFER_REQUESTS : owns
    USERS ||--o{ AUTH_SESSIONS : has
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ APPROVALS : decides
    USERS ||--o{ AUDIT_LOGS : performs
    TRANSFER_REQUESTS ||--o{ SUPPORTING_DOCUMENTS : contains
    TRANSFER_REQUESTS ||--o| COURSE_MAPPINGS : has
    LNMIIT_COURSES ||--o{ COURSE_MAPPINGS : references
    TRANSFER_REQUESTS ||--o{ APPROVALS : records
    TRANSFER_REQUESTS ||--o| ACADEMIC_RECORDS : produces
    TRANSFER_REQUESTS ||--o{ AUDIT_LOGS : tracks
```

| Entity | Responsibility |
|---|---|
| `users`, `auth_sessions` | Unique identities, current roles, departments, account status and revocable sessions |
| `transfer_requests` | External course details, owner, request number, state, stage and reviewer information |
| `supporting_documents` | Link to request, original name, generated storage name, type and size |
| `lnmiit_courses`, `course_mappings` | Internal course catalogue and one selected equivalent course per mapped request |
| `approvals` | Decision, approver, stage, comments and timestamp; at most one decision per stage per request |
| `academic_records` | Accepted course and credits, source course snapshot and office confirmation |
| `audit_logs`, `notifications` | Persistent action history and per-user in-app notifications |

### Correctness under concurrent access

A normal application-level check alone cannot prevent two requests from racing. For example, two simultaneous submissions may both observe that no prior pending request exists before either commits. CTMS reinforces business rules using database guarantees:

| Invariant | Implementation |
|---|---|
| No duplicate pending application for the same student and source course | A pre-check plus a PostgreSQL partial unique index on student, normalized institution and normalized course code for pending statuses. |
| No double decision or conflicting withdrawal | A row-level lock (`SELECT ... FOR UPDATE`) on the request; the allowed stage/state is checked while holding the lock. |
| One accepted mapping and one academic record per request | Database uniqueness constraints on the corresponding request identifiers. |
| No independent record creation from an unapproved request | Final approval writes the request transition, approval, record, notifications and audit event in one database transaction. |
| Controlled record corrections | Office-only action, record row lock, confirmed-record precondition and mandatory correction reason. |

When two reviewers attempt to decide the same request simultaneously, one locks and updates it first. The other must wait; after the first transaction commits, the second observes that the original review stage is no longer valid and receives a conflict rather than creating a second decision. The unique constraints serve as a second line of defense.

A failed database transaction does not leave a partially approved request or a separately committed academic record. File writes, however, are outside the database transaction. The upload handler removes newly written files on handled errors, but abrupt process or storage failures still require reconciliation and coordinated database/document backups.

### Query and reporting design

- List endpoints use bounded pagination (default 50, maximum 100) and deterministic ordering. The server avoids transferring an entire request history in a single list response.
- Indexed status, stage, ownership and date fields support review queues. SQLAlchemy eager loading fetches related documents and mappings in grouped queries, avoiding per-row relationship fetches.
- Requests and audit events use timezone-aware timestamps. Date filters interpret calendar dates in IST and convert them into inclusive-start/exclusive-end ranges, including the entire selected final day.
- Finalized-request search filters by submission date; the processed-request report uses the terminal decision's audit timestamp. These are different business questions and intentionally have different date semantics.
- The substring search uses case-insensitive matching. As historical data grows, query profiling and potentially PostgreSQL trigram indexes would help optimize this path.

## Authentication and security

### Identity, sessions and access control

Passwords are stored as **Argon2 hashes**, not plaintext. At login, the backend verifies credentials and issues a signed HS256 JSON Web Token containing user identity, session identifier, issued-at time and expiry. The default token lifetime is 60 minutes.

CTMS uses JWTs together with a **database-backed session registry**. An authenticated API call verifies the token's signature and expiry, then checks the session and current user in PostgreSQL. A signed token is not encrypted; it must never contain passwords or sensitive documents.

This design intentionally trades a database lookup per authenticated request for revocation and fresh authorization checks. Logging out removes the session; administrative account changes can invalidate affected sessions. Workers share the same database and do not need process-local login state.

The React client stores the access token in `sessionStorage` and sends it through the `Authorization: Bearer` header. Session storage is not protection against cross-site scripting, so HTTPS and frontend hardening remain essential outside the local environment.

Authorization combines **role-based access control (RBAC)** with resource-specific checks: ownership for students, department and review scope for coordinators, stage and decision history for final reviewers, finalized requests for the office, and administrative permissions for configuration.

### Supporting-document protection

The application accepts PDF, JPEG and PNG files, with a maximum of three files per request and 10 MB per file in the current configuration. It checks declared content types and leading file signatures, rejects empty or oversized files, and generates independent storage filenames.

Uploaded files have no publicly accessible static URL. A download goes through the backend, which verifies identity and permissions against the associated request before delivering an attachment with private, no-store caching. These checks reduce exposure and unsafe filename handling; they do not establish that a document is genuine or free from malware.

### Operational security

Nginx applies a 32 MB request-body limit, a 60-second upstream read timeout and response security headers (including X-Content-Type-Options and X-Frame-Options); PostgreSQL is accessible only through the container network in the Compose deployment. The staging configuration also disables demo seeding and public registration, and does not publish the API port.

Audit logs capture actors, action details and timestamps, supporting accountability and change review. They are application-level database records, not a cryptographically immutable audit system. Production use additionally requires HTTPS termination, secrets management, malware scanning, rate limiting, least-privilege database access, retention controls and backups.

## REST API

The frontend consumes structured API responses rather than communicating directly with the database. FastAPI exposes interactive OpenAPI documentation locally, including request schemas, response schemas and authentication requirements.

Representative endpoints (all relative to `/api`):

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/auth/login`, `/auth/logout` | Establish and revoke authenticated sessions |
| GET | `/auth/me` | Retrieve the current identity and role |
| POST | `/requests` | Save/update drafts or submit a multipart application |
| GET | `/requests`, `/requests/summary` | Student's request list and status counts |
| POST | `/requests/{id}/withdraw` | Withdraw a pending owned request |
| GET | `/staff/requests` | Authorized staff queue or decision history |
| POST | `/staff/requests/{id}/mapping` | Record course equivalence |
| POST | `/staff/requests/{id}/coordinator-decision` | First-stage decision |
| POST | `/staff/requests/{id}/final-decision` | Final decision and conditional record creation |
| GET | `/staff/documents/{id}` | Authorized document download |
| GET | `/academic-records` | Student's own records or office's record list |
| POST | `/academic-records/{id}/confirm` | Confirm a record |
| PATCH | `/academic-records/{id}` | Audited correction by the office |
| GET | `/staff/search`, `/staff/reports` | Search and reporting |
| GET / POST / PATCH | `/admin/users` and item endpoints | User administration |
| GET | `/staff/courses` | Read course reference data |
| POST / PATCH | `/admin/courses` and item endpoint | Maintain course reference data |
| GET / POST | `/notifications`, `/notifications/{id}/read` | Recipient notifications and read state |

HTTP status codes distinguish malformed input, authentication failure (401), forbidden actions (403), missing resources (404), invalid or conflicting state (409), unsupported file media (415) and validation errors (422). This makes workflow errors observable and testable rather than silently accepting invalid actions.

## Scalability and performance

### How CTMS handles concurrent users

- **Multiple workers:** local Compose runs two Uvicorn workers; the staging configuration specifies four. Independent worker processes handle requests using shared database state and the same document volume on one host.
- **Bounded database connections:** SQLAlchemy uses a pool size of 10 plus up to 5 overflow connections per worker. The configured theoretical maximum is 30 local or 60 staging backend connections, not one connection per logged-in user. Sessions return connections to the pool when complete; a 10-second pool wait timeout and connection pre-checks constrain resource usage.
- **Efficient reads:** pagination, database-side filtering and aggregation, eager loading and targeted indexes limit query and response work.
- **Bounded login concurrency:** Argon2 hashing is intentionally computationally costly. Each worker limits concurrent password verifications to four, protecting CPU/memory consumption under bursts rather than allowing unbounded simultaneous hashes. A login that cannot acquire a slot within five seconds returns HTTP 503.
- **Shared persistence:** session state and workflow state survive worker changes; durable named volumes persist data across container restarts. Static frontend delivery is independent of API processing.

These mechanisms address common bottlenecks, but they do not guarantee that any worker count or hardware configuration will meet a specified concurrency target.

### Measured local performance

Two actual Locust workloads ran against the local Docker stack on **22 December 2026**. The application handled student browsing, notifications, academic profile queries and multipart submissions; the mixed workload added coordinator mappings and approvals, final decisions, office searches/reports and admin monitoring.

The student workload uses 2–5 seconds of simulated think time between tasks. The mixed run used 296 virtual students and one simulated user for each staff role (300 virtual users total).

| Metric | Student workload | Mixed-role workload |
|---|---:|---:|
| Total HTTP requests | 85,375 | 54,596 |
| Failed HTTP requests | 0 | 0 |
| Reported failure rate | 0% | 0% |
| Average throughput | 131.90 req/s | 129.10 req/s |
| Mean response time | 35.52 ms | 66.99 ms |
| Median (p50) | 12 ms | 28 ms |
| p95 response time | 55 ms | 180 ms |
| p99 response time | 720 ms | 830 ms |
| Student login p95 | 2,600 ms | 2,700 ms |
| Peak virtual users | 300 | 300 |

The mixed-role history shows approximately **6 minutes 25 seconds at 300 simulated users**. The student CSV provides aggregate results rather than an independently verifiable sustained-user duration.

Selected endpoint p95 timings:

| Operation | Student workload | Mixed-role workload |
|---|---:|---:|
| List student requests | 51 ms | 170 ms |
| Multipart request submission | 93 ms | 260 ms |
| Coordinator approval | — | 200 ms |
| Final approval | — | 210 ms |
| Office search | — | 190 ms |
| Office workflow report | — | 150 ms |

The student-only workload recorded 5,137 multipart submissions; the mixed workload recorded 3,259 multipart submissions, 80 mapping calls, 80 coordinator approval calls and 79 final approval calls; it exercises database writes, rather than just requesting a static home page. The two workloads together recorded 139,971 HTTP requests and zero reported failures. These numbers describe measured calls, not the number of unique business applications or independently verified data invariants.

Both runs meet the configured aggregate load-test thresholds (failure rate at most 1%, aggregate p95 at most 2 seconds). The login p95 exceeds two seconds and stands out as an optimization opportunity. Argon2 cost and request queueing are plausible contributors, but the exact cause requires CPU, memory and endpoint profiling.

**Concurrent users are not requests per second.** A virtual user has a session and performs tasks with think time. Throughput measures completed HTTP calls per second, while p95 measures the latency below which approximately 95% of observed calls fall. Neither aggregate latency nor zero reported HTTP failures alone proves functional correctness.

### Original load-test evidence

![Original Locust throughput and latency charts with 300 virtual users and zero reported failures](docs/screenshots/load-test-overview.webp)

*Intermediate student-load snapshot: around 131 requests per second at 300 simulated users.*

![Original Locust response percentiles and concurrent-user chart](docs/screenshots/load-test-latency.webp)

*The original chart shows ramp-up latency spikes and the 300-user plateau.*

- [Original student workload CSV](docs/performance/student-requests.csv) — endpoint-level metrics and aggregate results.
- [Original mixed-role Locust HTML report](docs/performance/mixed-load-report.html) — download and open locally to explore the complete statistics and time series.

### Capacity boundaries

The measured results apply to the local environment and synthetic workloads. The test fixtures use small signature-bearing PDFs, not realistic multipage transcripts. Locust evaluates HTTP/API behavior, not actual browser rendering performance, and the mixed test does not exercise every mutation available in the application. The test hardware metrics are not included in the evidence.

The existing test allocator provisions 300 distinct synthetic students per process. A meaningful 500–1,000-user test requires expanding the account pool before running it; the current fixture is not evidence of capacity beyond 300. Further scale should be evaluated with longer soak tests, realistic documents, production-sized historical data, per-endpoint latency, database connection utilization, CPU/RAM and storage metrics. Only profile-driven changes to worker counts, pool sizes or indexes can establish a new capacity limit.

## Run locally

### Prerequisites

- Git
- Docker Desktop or Docker Engine with Docker Compose
- Python 3.12 for the optional acceptance and load-test tooling

From the root of the cloned repository, with Docker running:

```bash
docker compose up -d --build --wait
docker compose ps
```

The database health check completes before the API starts. Schema initialization and demo seeding run before Uvicorn workers start, avoiding duplicate worker-driven initialization. The backend readiness endpoint checks the database connection, and the frontend waits for the backend to be healthy.

| Interface | Local address |
|---|---|
| CTMS | http://localhost:5173 |
| Health | http://localhost:5173/health |
| Database readiness | http://localhost:5173/ready |
| Swagger / OpenAPI | http://localhost:8000/docs |

### Local demonstration identities

These public, synthetic credentials are intentionally seeded only by the disposable local configuration. Never use them for a live deployment.

| Role | Email | Password |
|---|---|---|
| Student | `student@ctms.example.com` | `Student123!` |
| Coordinator | `coordinator@ctms.example.com` | `Coordinator123!` |
| HOD / Dean | `dean@ctms.example.com` | `Dean123!` |
| Academic Office | `office@ctms.example.com` | `Office123!` |
| Administrator | `admin@ctms.example.com` | `Admin123!` |

A complete demo starts with a synthetic student's exchange request and PDF. Switch to the coordinator to map an internal course, approve as HOD/Dean, confirm as Academic Office and sign in again as the student to inspect the transferred credits. Use separate browser sessions or sign out between roles.

```bash
docker compose logs -f backend
docker compose down
```

The second command stops services but preserves named volumes. Never delete those volumes unless the database and documents are disposable.

## Testing and verification

The project includes a black-box acceptance suite that interacts with the actual REST API and PostgreSQL; it does not substitute a mock database. Coverage includes authentication, unauthorized cross-user access, invalid inputs, approval transitions, record confirmation and corrections, report date filtering, logout, duplicate submissions and competing decisions.

Run on a dedicated local demo stack. Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r tests/requirements.txt
python tests/acceptance.py
```

GitHub Actions defines a Compose build and acceptance-test workflow for pushes and pull requests. Consult actual workflow runs and acceptance output for pass/fail status; the published performance artifacts do not substitute for this evidence.

### Reproduce the performance test

Seed synthetic accounts on a separate demo stack and install the testing dependencies as above.

```powershell
docker compose exec backend python -m app.seed_load
New-Item -ItemType Directory -Force load-results
python -m locust -f tests/locustfile.py --host http://localhost:5173
```

Open http://localhost:8089, configure 300 users and a spawn rate of 10 users per second, then maintain 300 users for at least five minutes.

For repeatable headless runs:

```powershell
python -m locust -f tests/locustfile.py --host http://localhost:5173 --headless -u 300 -r 10 -t 6m --csv load-results/students --csv-full-history --html load-results/students.html
```

On an isolated, freshly seeded demo stack, run the mixed workload:

```powershell
python -m locust -f tests/locust_mixed.py --host http://localhost:5173 --headless -u 300 -r 10 -t 6m --csv load-results/mixed --csv-full-history --html load-results/mixed.html
```

The scripts exit with a nonzero code if aggregate failures exceed 1%, aggregate p95 exceeds 2 seconds or no requests are recorded. Inspect endpoint-specific timings and application data as well. Do not run the scripts against public systems or real student records.

## Deployment and operational boundaries

The repository includes a **single-host staging configuration**. It serves the built React assets through Nginx, runs four API workers, uses a private PostgreSQL service and shares a private upload volume across the workers. Only the Nginx service is bound to the host loopback interface on port 8080; the backend and database remain internal.

Before staging, create an ignored root `.env` with unique, securely generated secrets and the intended HTTPS origin. The database password should be URL-safe because it is interpolated into a connection URL.

```dotenv
POSTGRES_PASSWORD=YOUR_RANDOM_HEX_PASSWORD
SECRET_KEY=YOUR_LONG_RANDOM_HEX_SECRET
FRONTEND_ORIGINS=https://your-own-domain.example
```

```bash
docker compose -p ctms-staging -f compose.production.yml up -d --build --wait
docker compose -p ctms-staging -f compose.production.yml exec backend python -m app.provision_admin
```

Place an external HTTPS reverse proxy in front of port 8080. The staging command does not configure a certificate or publish the site on the internet.

A production rollout also needs coordinated database and document backups and recovery drills, versioned database migrations (current schema initialization is not a full migration-management system), session cleanup, monitoring/alerts, login and network rate limiting, document scanning and data-retention policy enforcement.

For multi-host scaling, the local upload volume would need to become durable private shared/object storage, with a shared database, coordinated migrations, load-balanced API instances and distributed operational controls. Adding workers alone cannot overcome a saturated database, slow storage or CPU-bound password verification.

**Current status:** the application has been run locally and has recorded performance evidence at 300 simulated users. Public deployment, production capacity validation and the operational controls above remain deployment work.

## Repository structure

```text
.
├── frontend/
│   ├── src/                  # React workspaces, styling and API client
│   ├── nginx.conf             # Static delivery and reverse proxy
│   └── Dockerfile
├── backend/
│   ├── app/
│   │   ├── routers/           # Authentication, requests, workflow and administration
│   │   ├── models.py          # Relational schema and constraints
│   │   ├── database.py        # SQLAlchemy sessions and connection pool
│   │   ├── security.py        # Password, token and session validation
│   │   └── config.py          # Environment settings
│   └── Dockerfile
├── tests/
│   ├── acceptance.py          # API and concurrency verification
│   ├── locustfile.py          # Student workload
│   ├── locust_mixed.py        # Five-role workload
│   └── requirements.txt
├── docs/
│   ├── screenshots/          # Original application and Locust screenshots
│   └── performance/          # Original CSV and HTML test artifacts
├── .github/workflows/         # Continuous integration configuration
├── docker-compose.yml         # Local application
└── compose.production.yml     # Single-host staging
```

Keep deployment secrets, private documents, real academic records and database files out of version control. All screenshot and performance evidence included in this README is based on synthetic local usage.
