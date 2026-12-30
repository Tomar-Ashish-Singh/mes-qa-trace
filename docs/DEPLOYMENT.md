# Deployment

Local evaluation only — this is a pilot prototype, not defence-grade software.

```bash
cp .env.example .env   # change every secret
docker compose up --build
curl http://127.0.0.1:8080/healthz
```

See [SECURITY.md](../SECURITY.md) for trust assumptions before any pilot.
