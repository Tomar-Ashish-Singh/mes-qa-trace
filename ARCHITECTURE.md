# MES-QA TRACE — Proposed Production Architecture

Status: proposed production architecture for a prototype under controlled evaluation. Components below marked proposed are design, not shipped code. Not defence-grade, no MES user validation yet,
novelty unproven, matching unconfirmed. Synthetic data only in this repo.

## 1. Principles
- Offline-first: site has no connectivity assumption; capture never blocks on network.
- Evidence, not judgement: system flags missing/inconsistent evidence; humans decide.
  It never certifies quality, approves payment, or proves a photo is truthful.
- Hash-based integrity: every record hash-chained at capture; alteration after hashing is detectable only against a trusted hash anchor (see SECURITY.md).
- Explainable: every exception lists rule, evidence IDs, and contributing fields.
- Least privilege, audit everything, data minimisation (no sensitive locations in demo).

## 2. Components
```
[Android capture app] --offline queue--> [Sync gateway API] --> [Postgres + object store]
        |  camera/OCR on device              | auth/RBAC          | evidence graph tables
        |  hash chain, GPS optional           | validation         | append-only audit log
        v                                     v                    v
[Local SQLite + encrypted files]     [Rule engine + ML ranking]  [Audit-pack exporter PDF/ZIP]
                                              |
                                     [Web dashboard: exceptions, evidence explorer]
```

### Android capture (Kotlin, Room/SQLite, WorkManager)
- Capture: diary entry, photo, batch, test report scan, inspection, sign-off.
- On-device: document-type classifier + OCR field extraction (ML Kit / TFLite export
  of ml/ model), duplicate-photo perceptual hash, hash chain append.
- Queue: outbox table with client UUIDs, retry with backoff, conflict = server wins
  on metadata, never overwrite evidence blobs (append-only versions).

### Sync protocol
- `POST /sync/batch` {device_id, records:[{client_uuid, type, payload, sha256, prev_hash, captured_at}]}
  -> per-record ack {client_uuid, server_id, status: accepted|duplicate|rejected, reason}.
- Idempotent: client_uuid unique; replays safe. Clock skew tolerated: server stores
  both captured_at and received_at; chronology rules use document dates, not sync time.
- Blobs: presigned upload to object store; metadata only after blob hash verified.
- Pull: `GET /sync/changes?since=<cursor>` for assignments, BOQ, reference data.

### Backend API (FastAPI in production; stdlib reference server in api/server.py)
- REST, OpenAPI, JWT (short-lived) + device enrolment, RBAC roles:
  `field_engineer` (capture own station), `ge` (review/assign), `auditor` (read+export),
  `admin` (users/reference data). Row-level station scoping on every query.
- Validation: pydantic schemas, size limits, content-type allowlist, virus scan hook.
- Rate limiting, request IDs, structured JSON logs, /healthz + /readyz.

### Postgres schema (core)
```sql
projects(id, name, station, created_at)
boq_items(id, project_id, work_item, material, contract_qty, unit, acceptance_date)
evidence_records(id, client_uuid UNIQUE, project_id, boq_id NULL, type, payload JSONB,
                 sha256, prev_hash, captured_by, captured_at, received_at, version)
evidence_links(from_id, to_id, link_type)  -- batch->test, item->inspection, etc.
exceptions(id, project_id, boq_id, rule, severity, score, evidence_ids[], status,
           assigned_to, created_at, resolved_at, resolution_note)
audit_log(id, actor, action, entity, entity_id, before JSONB, after JSONB, at)
users(id, name, role, station, password_hash/IdP sub, active)
```
Indexes: evidence(boq_id,type), exceptions(project_id,status,score DESC),
evidence_links(from_id), audit_log(entity,entity_id). Evidence graph = evidence_links
+ JSONB payload; graph queries via recursive CTE (no separate graph DB needed at pilot scale).

### Rule engine + ML ranking
- Deterministic rules (src/mes_qa_trace.py): missing test cert, orphaned report,
  expired calibration, duplicate photo, quantity > contract, missing sign-off,
  test after acceptance, missing diary, reused batch conflict, incomplete handover.
- ML (ml/): document-type classifier (TF-IDF + softmax; torch on Colab T4),
  field extraction (regex + learned confidence), exception ranking model
  (logistic on severity/age/quantity/value features) to order the review queue.
  ML ranks and suggests; rules + humans decide. Model version pinned per deployment,
  metrics logged, drift check on label distribution.

### OCR pipeline
Scan -> deskew/denoise -> OCR (Tesseract on server, ML Kit on device) ->
document-type classify -> field extraction (cert id, dates, material, result) ->
confidence per field -> low-confidence fields routed to human confirm screen.
Never auto-accept low-confidence dates/quantities.

### Audit pack
Per project: PDF summary + ZIP (exceptions.csv, evidence index, hash-chain proof,
metrics.json, limitations). Generated async, signed URL, expiry, download audited.

### Deployment
Docker images (api, worker), Postgres 16, S3-compatible object store, reverse proxy
TLS, secrets via env/secret manager, migrations (alembic), backups PITR, staging =
synthetic data only. Air-gapped option: single VM compose stack, no external calls.

### Observability
Structured logs (request_id, actor, station), metrics (sync lag, exception counts,
OCR confidence, model latency), alerts (sync failures, hash-chain breaks = page),
weekly data-quality report. No evidence content in logs.

### Security
TLS 1.2+, encryption at rest, device enrolment + revocation, RBAC + station scoping,
append-only evidence (no UPDATE/DELETE grants for app role), audit log immutability
via hash chain, dependency scanning in CI, pen-test before any real deployment.

## 3. Scale path
Pilot: 1 station, ~50 users, Postgres single node. Growth: read replica, worker queue
(Celery/RQ) for OCR/audit packs, object-store lifecycle, partition evidence by year.
Bottleneck is human review, not compute — ranking model exists for that reason.
