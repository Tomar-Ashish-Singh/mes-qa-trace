# Security Policy and Threat Model

MES-QA TRACE is a prototype for controlled evaluation on synthetic data
only. Do not deploy it with real defence data without customer security,
hosting and data-classification approval. Report vulnerabilities privately
to the author (Ashish Tomar) via the repository owner. Do not open
public issues containing sensitive data, credentials, real site
photographs or locations.

## What is implemented today
- Deterministic rule engine with versioned rules (`config/rules.json`);
  every exception records rule_id, rule_version and ruleset_version.
- SHA-256 hash chain over demo records; post-hash alteration is detectable
  against the original chain (see trust assumptions below).
- Reference API: strict record validation (64-hex sha256, bounded UUID),
  body/record limits, structured errors, idempotent sync replay/conflict
  handling (in-memory prototype store), optional `X-API-Key`, and refusal
  to bind a non-loopback host without a key.
- No secrets in code; Docker credentials come from environment
  (`.env.example` placeholders only — change every secret).

## Threat model (prototype scope)
Assets: evidence records and photos, BOQ/contract data, audit packs,
exception queue, API credentials, rule configuration.
Actors: careless insider, contractor incentivised to hide missing/invalid
evidence, external attacker probing an exposed API, compromised field
device, malicious or mistaken approver.

| Threat | Example | Mitigation today | Still required for production |
|---|---|---|---|
| Evidence fabrication | Reused photo, backdated test, invented certificate | Duplicate-hash, chronology and missing-evidence rules flag for review | Capture-time signing, trusted timestamps, lab-system integration, human verification |
| Post-capture alteration | Edit record after hashing | Hash chain flags altered record | Trusted external hash anchor, WORM/object-lock storage, signed receipts |
| Replay / double-submit | Same sync batch sent twice, offline retries | client_uuid idempotency: duplicate ack, conflict on changed content | DB unique constraint, persistence across restarts/replicas |
| Sync conflict | Two devices edit same item offline | Append-only evidence versions proposed; no silent overwrite of blobs | Implemented conflict policy + Android client + tests |
| Unauthorised access | Exposed API, stolen API key | Optional API key, fail-closed non-loopback bind, input limits | OIDC, RBAC, per-project authorisation, key rotation, rate limiting, TLS |
| Privilege abuse | Submitter approves own work | Separation-of-duties design (submitter != reviewer != approver) | Enforced roles + audit log review |
| Rule tampering | Quietly disabling a rule | Versioned config; exceptions carry rule version | Signed/version-controlled config, change approval, historical reproducibility |
| ML manipulation | Crafted documents fool classifier/extraction | ML only assists; rules decide; engineers dispose | Adversarial testing, confidence thresholds, human review queues |
| Data leakage | Sensitive locations/photos in logs or issues | Synthetic demo data only; no sensitive content in telemetry by design | Data classification, encryption at rest, retention/deletion policy, DLP review |
| Denial of service | Oversized bodies/batches | Body-size and record-count limits | Rate limits, queue backpressure, WAF/reverse proxy |

## Trust assumptions (hash-based integrity)
Hash chaining proves a record matches what was hashed **only if** the
original hash/anchor is itself trusted and stored where the attacker
cannot rewrite both record and chain. It does not prove the photo was
taken where/when claimed, that a certificate is genuine, or that evidence
was complete at capture. Anchoring (signed receipts, external timestamping,
WORM storage) is proposed in ARCHITECTURE.md, not implemented.

## Explicit non-goals / not yet proven
No OIDC/RBAC, no per-project authorisation, no independent security
review, no penetration test, no defence security approval, no real-data
handling. The optional API key is a local-evaluation boundary, not a
production auth system.
