# API (reference server, stdlib)
| Method | Path | Purpose |
|---|---|---|
| GET | /healthz, /health | liveness |
| GET | /readyz | readiness |
| GET | /metrics | Prometheus-style liveness gauge |
| GET | /metrics-summary | rule-engine metrics JSON |
| POST | /sync/batch | idempotent evidence sync, per-record acks |
```bash
curl http://127.0.0.1:8080/healthz
curl -X POST http://127.0.0.1:8080/sync/batch -H 'Content-Type: application/json' \
  -d '{"records":[{"client_uuid":"u1","type":"photo","sha256":"abc"}]}'
```
Production target (ARCHITECTURE.md): FastAPI + OIDC/RBAC, per-project
authorisation, idempotency keys, rate limits, audit logging.

## Errors and idempotency
Errors are structured: `{"error": {"code": "...", "message": "..."}}`
(codes include `unauthorized`, `invalid_json`, `validation_failed`,
`idempotency_conflict`, `body_too_large`, `not_found`).
`client_uuid` is the idempotency key: replaying identical content returns
ack status `duplicate` (not re-accepted); reusing the UUID with different
content is rejected. The reference store is in-memory — production must
enforce this with a database unique constraint.
Auth: set `API_KEY` to require `X-API-Key` on `/sync/batch`. Binding a
non-loopback host without `API_KEY` is refused at startup.
