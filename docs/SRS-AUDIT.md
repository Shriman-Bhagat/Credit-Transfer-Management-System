# CTMS T019 — SRS/implementation review and traceability

**Source:** T019.pdf, 101 pages (Assignments 1–7); original ctms-t019-complete.zip. Baseline is SRS v1.0 (Assignment 2 §§11–28); later design's draft, withdrawal, record-lock and transaction rules also apply. This audit is based on source inspection, not a runtime certification. “Implemented” means code path exists; all acceptance evidence is pending until tests run.

## Verdict on the original submission
The original project is a genuine React/FastAPI/PostgreSQL prototype with a credible core: password hashing, role checks, a two-stage workflow, uploads, a pending-duplicate guard, notifications, audit entries, mappings, and records. It is **not complete**. No test suite or measured performance results were included. Features existed only in the API or were missing outright; administrator bypasses contradict BR-6/7 and FR-24. The original UI could not show student notifications or academic records and had localhost-hardcoded document downloads. The project used the Vite dev server and demo secrets, unsuitable for shared deployment.

## Functional requirements — every FR

| ID | Requirement | Original audit | Revised candidate / evidence to run |
|---|---|---|---|
| FR-1 | Registered login | Present | Login, Argon2, JWT/session; acceptance valid logins |
| FR-2 | Generic authentication failure | Present | Wrong password 401; same response for unknown/inactive accounts |
| FR-3 | Terminate session | Partial: client cleared token, token valid until expiry | Server deletes signed session ID; old token 401 |
| FR-4 | Admin assigns roles | Present | Admin role/department/active status with session revocation; test admin update |
| FR-5 | Role-based functions | Partial: admin bypasses | Explicit role checks; test admin cannot approve/confirm |
| FR-6 | Student submits request | Present | Direct submit or draft-to-submit; tests valid/missing fields |
| FR-7 | Course details | Present | Required fields, positive credits, elective/exchange/admission; validation |
| FR-8 | Supporting uploads | Partial: trusts declared MIME, unbounded count/memory | PDF/JPG/PNG signature, 3 files limit, 10 MB each, private download; not full malware scanning |
| FR-9 | Coordinator mapping & comparison | Partial: mapping race/admin bypass | Lock request, unique mapping DB constraint, snapshot credits, comparison note |
| FR-10 | Admin course maintenance | Partial: add only | Create, update, deactivate/reactivate; code stable for historical integrity |
| FR-11 | Coordinator queue | Partial: missing department could see all | Active role and assigned department; paginated |
| FR-12 | Coordinator decision & routing | Partial: admin can decide | Coordinator-only; locked transaction, mapping before approve, notify HOD |
| FR-13 | HOD queue | Present | Stage filter, paginated; test cannot see docs before HOD |
| FR-14 | Final decision | Partial: admin bypass, missing mapping fallback | HOD-only, exactly one mapping, locked transaction |
| FR-15 | Rejection reason | Present | Whitespace rejected; tests both stages |
| FR-16 | Reject and stop | Present | Terminal status + null current stage; no further actions |
| FR-17 | Decision audit | Partial: audit only, not modeled Approval | Separate unique Approval per stage plus identity/comment/time audit |
| FR-18 | Student status | Present | Paginated owned requests and detail |
| FR-19 | Full history | Partial: limited student history, none in staff view | Actor, action, comments and timestamp; reviewer own history |
| FR-20 | Student status notifications | Partial: no student UI, no submission notice | In-app notification list, persisted status changes, mark read |
| FR-21 | Notify relevant reviewers | Partial: overly broad coordinator matching / unroutable cases | No department wildcard; no coordinator/HOD routing blocked |
| FR-22 | Office academic record update | Partial: backend only correction, admin bypass | Record generated on final approval; confirmation, authorized reasoned edit, notification |
| FR-23 | Student record display | Missing | Own academic-profile panel and endpoint; test correct credits and isolation |
| FR-24 | Protect approved records | Partial: admin edit, no old/new audit | Office-only, final-approved check, confirmation required, lock row, log old/new and reason |
| FR-25 | Search by student/status/date | Partial: no date or UI | Office search finalized requests by student/course/id/status/submission date |
| FR-26 | Filter dept/status/date range | Missing/partial | Assigned department snapshot, status and inclusive IST date filters; pagination |
| FR-27 | Period report | Partial: status totals only | Report terminal decision date using audit, CSV summary in UI |
| FR-28 | Office summary | Partial: endpoint only | Report/dashboard with counts of all statuses through API |
| FR-29 | Owner and appropriate stage access | Partial: broad docs/detail | Owner, current eligible reviewer, office final; own reviewer history exception |
| FR-30 | Prevent unauthorized actions | Partial: gaps above | Role + ownership + department + state enforced in API; negative tests |

## Business rules and acceptance criteria

| BR | In candidate | Test / evidence |
|---|---|---|
| BR-1 | Student-only submit | Coordinator submit forbidden |
| BR-2 | Coordinator before HOD | Premature final decision 409 |
| BR-3 | Rejected is terminal | Both reject paths; no HOD after first reject |
| BR-4 | One mapping per request | Unique index + request row lock |
| BR-5 | Document required | Missing document 422; drafts may be incomplete |
| BR-6 | Coordinator only | Administrator stage decision forbidden |
| BR-7 | HOD/Dean only | Final decision role guard |
| BR-8 | Permanent academic record | Unique record linked to request/student; no delete route |
| BR-9 | No duplicate pending source course | Normalized institution/course + partial unique index, race test |
| BR-10 | Reports office/admin only | Student report forbidden |
| BR-11 | Reference data admin only | Admin create/update; non-admin denied |
| BR-12 | Fixed two-stage workflow | Stage + status guard at every decision |

AC-1–7: authenticate, validate fields/documents, pending duplicate, unique request, submitted state, relevant coordinator notification, confirmation message. AC-8–12: same-department coordinator, completed mapping, required rejection reason, HOD transition/notification, audit entry. AC-13–17: record after final approval, correct links and credit snapshot, office notification and confirmation, student notice, office-only correction and old/new audit. All paths are in candidate source. Explicit eligibility beyond pending duplicate is unspecified in SRS; no additional academic eligibility threshold was invented.

## Non-functional requirements

| NFR | Assessment and required verification |
|---|---|
| NFR-1 | Response time: **unverified**. Locust acceptance gate proposed: aggregate failure ≤1%, p95 ≤2 s; task-specific latency review. |
| NFR-2 | Search: paginated, indexes for status/stage/date; substring search may require pg_trgm after profiling. Measure with representative data, not empty DB. |
| NFR-3/4 | Authentication and role checks; real negative tests needed. |
| NFR-5/6 | Private documents and owner/role gating, signature checks, generated filenames; TLS and malware scanning/storage policy still production gates. |
| NFR-7/8/9 | Same navigation/frame by role, validation feedback, draft saving, direct submission. Manual usability/browser verification pending. |
| NFR-10 | Transactional decisions, uniqueness, persistent volumes. Backup/restore and crash recovery remain unverified; DB + filesystem are not a distributed atomic transaction. |
| NFR-11 | Readiness endpoint provided; uptime/monitoring/maintenance schedule must be validated after staging deployment. |
| NFR-12 | FastAPI routers, models, security, config, DB and React components; conceptual services are grouped in routers, not identical UML class-per-service implementation. |
| NFR-13 | Git-ready source, ignore rules, CI workflow; remote repository creation/push remains user-controlled. |
| NFR-14 | README, audit, acceptance scripts, deployment/viva documentation; update SRS traceability once actual test results exist. |
| NFR-15 | Four-worker production candidate, bounded pool, synchronous handlers in worker threads, pagination, indexes, constraints; **300 concurrency not proven**. |
| NFR-16 | React/Vite build and modern browser target; actual Chrome/Edge/Firefox check pending. |
| NFR-17 | Role/ownership access, synthetic fixtures, no real records; institutional privacy, retention, access review and TLS still required. |
| NFR-18 | Decision audit and unique approval rows; runtime race test pending. DB operational role is not tamper-proof; restrict DB permissions and back up audit history before live data. |

## SRS consistency decisions (review with team)
- Assignment 2 §11 permits draft/revision edits, §17 rules out revision/resubmission after rejection, and later state diagrams include withdrawal. Implemented draft → submit and withdrawal of pending requests, with rejected/withdrawn terminal. No reopen/revision after a decision. A new request after terminal rejection is permitted by BR-9's pending-only definition.
- Review history requires former approver access while FR-29 mentions current stage. Candidate restricts staff access to the current eligible reviewer OR their own earlier decisions; office sees final decisions, admin sees aggregate reports/audit but cannot approve/download evidence. Confirm policy with faculty.
- “Assigned coordinator” is interpreted as the active coordinator pool for the student's department; not individual assignment or configurable multi-stage workflow. Snapshot department at submission; staff department changes can affect their prior history visibility by design.
- SRS final approval creates academic record; office confirms later and may make reasoned edits. Use mapped target credits (snapshot), not source credits; authorized edits allow explicit correction.
- Period report counts processed terminal approval/rejection decisions by audit timestamp in IST. Search date is submission date. Withdrawn is not counted as an approval/rejection outcome; all-status dashboard includes drafts/withdrawals.
- §13 FRs do not require integration or external notifications. In-app notices are persisted and visible after refresh. No ERP, SSO, mobile app, payments, authenticity scan, or many-to-many mappings added.
- Design UML includes inheritance and discrete interfaces; SQLAlchemy models use a single User table and enum role, REST endpoints implement equivalent responsibilities. Document this implementation mapping instead of claiming exact class-diagram match.
- No live deployment, no real data, no remote Git push in this revision. For existing databases take backup and test upgrade; prior approvals remain in historical audit rather than fabricated normalized Approval rows. Migration refuses duplicate-conflict index creation rather than rewriting history.
- System Admin can monitor audit/roles/courses and aggregate reports, but not change academic records or bypass reviews. Demo public registration uses free-form department; production registration is disabled and admin provisions verified users.

## Remaining decisions / work before claiming completion
1. Run CI and the acceptance suite; fix any runtime regressions. Browser-build and UAT results, performance, reliability and compatibility are not established.
2. Choose final hosting, domain, HTTPS, instance CPU/RAM, backups, storage, access controls, rate limit strategy and monitoring. Use synthetic data for staging, never live student documents until authorized.
3. Confirm source-document malware scanning, retention, user identity verification and policy for legitimate repeated credits after terminal approval.
4. Review exact UX against Assignment 6/7 wireframes; original visual style retained, but revised role screens are functional panels rather than exact wireframe layout.
5. Supply RTM evidence (actual test run logs, screenshots and Locust reports), update diagrams if team accepts consistency decisions, and complete Git/version history.
