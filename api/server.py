#!/usr/bin/env python3
"""Reference API server (stdlib). Production: FastAPI per ARCHITECTURE.md.

Auth boundary: if API_KEY is set, /sync/batch requires X-API-Key. Binding a
non-loopback host without API_KEY is refused at startup (fail closed) —
the optional key is for local evaluation only, not a production control.
Production needs OIDC/RBAC + per-project authorisation (see SECURITY.md).

Idempotency: client_uuid is the idempotency key. Replaying the same
client_uuid with identical type+sha256 returns status "duplicate" and is
not re-accepted; reusing it with different content is rejected as a
conflict. The store here is in-memory (prototype); production must enforce
a database unique constraint so replay protection survives restarts and
multiple replicas.

Errors are structured: {"error": {"code": ..., "message": ...}}.
"""
import hmac, json, logging, os, re, sys, threading
from urllib.parse import urlparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"),
                    format='{"ts":"%(asctime)s","level":"%(levelname)s","msg":"%(message)s"}')
log = logging.getLogger("mes-qa-trace")
CONFIG = {"host": os.environ.get("HOST", "127.0.0.1"), "port": int(os.environ.get("PORT", "8080")),
          "max_body": int(os.environ.get("MAX_BODY_BYTES", "1048576")),
          "api_key": os.environ.get("API_KEY", ""), "max_records": 500}
LOOPBACK = {"127.0.0.1", "localhost", "::1"}
_seen = {}          # client_uuid -> (type, sha256)  [prototype store]
_seen_lock = threading.Lock()


def validate_record(r):
    errs = []
    if not isinstance(r, dict):
        return ["record must be object"]
    for f in ("client_uuid", "type", "sha256"):
        if not r.get(f):
            errs.append(f"missing {f}")
    u = r.get("client_uuid")
    if u and (not isinstance(u, str) or len(u) > 128):
        errs.append("client_uuid invalid")
    sha = r.get("sha256")
    if sha and (not isinstance(sha, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", sha)):
        errs.append("sha256 must be 64 hex chars")
    if r.get("type") not in ("material_batch", "test_report", "inspection", "photo", "approval", "diary", "handover"):
        errs.append("unknown type")
    return errs


def process_batch(recs):
    """Validate + idempotency-check a batch; return per-record acks."""
    acks = []
    for r in recs:
        uuid = r.get("client_uuid") if isinstance(r, dict) else None
        errs = validate_record(r)
        if errs:
            acks.append({"client_uuid": uuid, "status": "rejected",
                         "error": {"code": "validation_failed", "message": "; ".join(errs)},
                         "errors": errs})
            continue
        fingerprint = (r["type"], r["sha256"].lower())
        with _seen_lock:
            prior = _seen.get(uuid)
            if prior is None:
                _seen[uuid] = fingerprint
        if prior is None:
            acks.append({"client_uuid": uuid, "status": "accepted", "errors": []})
        elif prior == fingerprint:
            acks.append({"client_uuid": uuid, "status": "duplicate",
                         "idempotent_replay": True, "errors": []})
        else:
            acks.append({"client_uuid": uuid, "status": "rejected",
                         "error": {"code": "idempotency_conflict",
                                   "message": "client_uuid already used with different content"},
                         "errors": ["client_uuid already used with different content"]})
    return acks


class H(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _error(self, code, err_code, message):
        self._send(code, {"error": {"code": err_code, "message": message}})

    def do_GET(self):
        self.path = urlparse(self.path).path
        if self.path in ("/healthz", "/health"):
            self._send(200, {"status": "ok", "service": "mes-qa-trace"})
        elif self.path == "/readyz":
            self._send(200, {"ready": True})
        elif self.path == "/metrics":
            body = ("# HELP mesqa_up Service up\n# TYPE mesqa_up gauge\nmesqa_up 1\n").encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/metrics-summary":
            p = os.path.join(os.path.dirname(__file__), "..", "results", "metrics.json")
            if os.path.exists(p):
                with open(p) as f:
                    self._send(200, json.load(f))
            else:
                self._error(404, "no_metrics", "no metrics file; run the demo first")
        else:
            self._error(404, "not_found", "not found")

    def do_POST(self):
        if urlparse(self.path).path != "/sync/batch":
            return self._error(404, "not_found", "not found")
        if CONFIG["api_key"] and not hmac.compare_digest(self.headers.get("X-API-Key", ""), CONFIG["api_key"]):
            return self._error(401, "unauthorized", "missing or invalid X-API-Key")
        ctype = self.headers.get("Content-Type", "")
        if ctype and "application/json" not in ctype:
            return self._error(415, "unsupported_media_type", "Content-Type must be application/json")
        try:
            n = int(self.headers.get("Content-Length", 0))
        except (TypeError, ValueError):
            return self._error(400, "invalid_content_length", "invalid content-length")
        if n < 0:
            return self._error(400, "invalid_content_length", "invalid content-length")
        if n > CONFIG["max_body"]:
            return self._error(413, "body_too_large", "body too large")
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return self._error(400, "invalid_json", "invalid json")
        if not isinstance(body, dict):
            return self._error(400, "invalid_body", "body must be a JSON object")
        recs = body.get("records")
        if not isinstance(recs, list):
            return self._error(400, "invalid_records", "records must be list")
        if len(recs) > CONFIG["max_records"]:
            return self._error(413, "too_many_records", "too many records")
        acks = process_batch(recs)
        log.info("sync batch %d records", len(recs))
        self._send(200, {"acks": acks})

    def _method_not_allowed(self):
        self._error(405, "method_not_allowed", "method not allowed")

    do_PUT = do_PATCH = do_DELETE = _method_not_allowed

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    if CONFIG["host"] not in LOOPBACK and not CONFIG["api_key"]:
        sys.exit("Refusing to bind non-loopback host without API_KEY set "
                 "(auth boundary: set API_KEY, or bind 127.0.0.1 for local evaluation).")
    if not CONFIG["api_key"]:
        log.warning("API_KEY not set: /sync/batch unauthenticated on loopback only; "
                    "not a production configuration")
    log.info("listening %s:%d", CONFIG["host"], CONFIG["port"])
    ThreadingHTTPServer((CONFIG["host"], CONFIG["port"]), H).serve_forever()
