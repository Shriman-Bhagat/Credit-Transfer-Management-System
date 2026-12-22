# CTMS Viva — how and why

**Problem:** Manual credit-equivalence approvals lack visibility, auditability and consistent routing. CTMS turns the paper process into a controlled, traceable workflow without connecting to live ERP.

**Why React / FastAPI / PostgreSQL?** React gives reusable role screens, FastAPI provides typed API validation and explicit route guards, PostgreSQL gives durable relational integrity, transactions, locks and indexes. Stateless HTTP API plus database-backed identity allows multiple processes sharing one DB.

**How is login authenticated?** Argon2 verifies password hash; JWT signed with server secret contains user and session identifiers and expiry. Server validates signature, token expiry, active session and active user on every protected request. Logout removes DB session, so token is no longer valid. Role is loaded from database, not trusted from UI/token.

**Authentication vs authorization?** Authentication verifies identity, authorization checks whether a role/department/owner may read or mutate a resource in the current state.

**Why not let Admin approve everything?** Separation of duties. SRS BR-6/7 and FR-24 require coordinator, final reviewer and academic office roles. Admin controls accounts/reference data and sees administrative reports.

**How does submission work?** Student details and documents are validated; selected department must have an active coordinator; pending duplicate normalized lookup then database partial unique index. Files stored via generated names outside static UI with signed session access checks; DB stores document metadata. A draft can be incomplete; submitting requires complete data and attachment.

**Why UUIDs and request numbers?** UUIDs make keys independent of workers and hard to guess, but authorization is still mandatory. Human-readable request number helps tracking.

**Why normalization and unique index?** Case/whitespace differences should not bypass the duplicate rule. App validation gives friendly feedback; the unique database index protects concurrent requests. Only SUBMITTED and COORDINATOR_APPROVED are pending.

**Why one mapping?** BR-4 limits scope. The mapping unique request_id plus transaction row lock enforces it; target credit snapshot avoids later reference-credit edits changing old approved values.

**Why row locks?** Two coordinators could act simultaneously. SELECT FOR UPDATE locks the request, then rechecks status. First valid decision commits, later one fails with 409. Exactly one approval per request/stage is additionally enforced with a unique constraint.

**What is ACID?** Atomicity: transaction writes all decision/audit/notification/record operations or none. Consistency: constraints and rules preserved. Isolation: concurrent decisions serialize on the request lock. Durability: committed DB data persists. Filesystem upload and DB commit are separate systems; cleanup on errors helps, but a crash can leave orphan files. Production requires reconciliation/backups.

**Why separate Approval and AuditLog?** Approval is structured per-stage decision; audit is broader append-only event history (mapping, status, admin and correction). Approver identity, comments and timestamps support accountability. No public endpoint removes audit entries.

**Why notifications stored in database?** Recipient-specific in-app inbox persists without requiring an external email/SMS integration. UI fetches on refresh; read state tracked. Not instant push.

**When is an academic record created?** Same DB transaction as final approval; unique request ID + student foreign key + mapped course/credit snapshot. Office later confirms and can make reasoned corrections with old/new audit and student notification. No student/admin edits.

**Why pagination and indexes?** Avoid returning unbounded records or N+1 queries. Stage/status date indexes support queues/reporting, select-in relationship loading reduces repeated queries, bounded DB pools avoid excessive connections. Profile substring searches with realistic data.

**300 users vs 300 RPS?** 300 users are concurrent sessions; RPS depends on think time and endpoint calls. Locust simulates mixed operations with waits; p95 and error rates matter, then evaluate actual resource usage. Target is not proof until measured.

**What changes for deployment?** Built static UI rather than dev server; same-origin proxy, multiple workers, PostgreSQL, persistent uploads, health/readiness. Stage first; use secrets, TLS, access limits, backups, monitoring, migration plan, and private file scanning. Horizontal multi-host scaling requires shared object storage and managed DB.

**Testing types:** acceptance tests verify SRS paths; negative tests check invalid input and authorization; integration tests exercise real DB/documents; concurrency tests race duplicate request and conflicting final decisions; load tests measure latency/errors under 300 users; manual UAT checks role UI usability.

**Known limitations:** Actual runtime, load and browser results not obtained here; deployment not performed. Draft/revision interpretation and historical-review access need team/faculty sign-off. No real ERP, SSO, mobile apps, payments, many-to-many mappings or transcript-authenticity verification. Report date filter is processed decision date; search date is submission date. Roles are enum-based in one table instead of literal UML subclasses. The original report's test traceability TBD entries should be updated with real evidence, not assumed passes.
