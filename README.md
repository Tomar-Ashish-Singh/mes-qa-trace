<div align="center">

# MES-QA TRACE

### Rule-based quality-evidence QA for defence construction, ML-assisted

**Rules decide · ML ranks · Engineers dispose**

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?style=for-the-badge&logo=python&logoColor=white)
![Tests](https://img.shields.io/badge/tests-39%2F39%20passing-brightgreen?style=for-the-badge)
![Status](https://img.shields.io/badge/status-pilot%20prototype-orange?style=for-the-badge)
![Version](https://img.shields.io/badge/version-2.0.0-purple?style=for-the-badge)

<img src="docs/assets/system-architecture.png" alt="MES-QA TRACE system architecture" width="100%">

**Author: Ashish Tomar**

</div>

> **Honest status:** prototype for controlled evaluation, built for the iDEX Open Challenge.
> MES demo data is **synthetic**; the classifier pipeline is additionally evaluated on
> **real public proxy data (AG News, not MES)** below. No real MES data was used,
> no MES user has validated the problem yet, matching contribution is
> **unconfirmed**, and this is **not defence-grade** software. Real-data ingestion
> (`ml/real_data.py`) is ready for an authorized MES pilot.

---

## Contents

- [The problem](#the-problem)
- [The solution](#the-solution)
- [Features](#features)
- [Proposed production architecture](#proposed-production-architecture)
- [Measured results (synthetic)](#measured-results-synthetic)
- [Real public proxy evaluation](#real-public-proxy-evaluation-ag-news--not-mes-data)
- [Quickstart](#quickstart)
- [Project structure](#project-structure)
- [Roadmap](#roadmap-12-months)
- [What this does not yet prove](#what-this-does-not-yet-prove)
- [Limitations](#limitations)
- [Docs](#docs)

---

## The problem

In defence construction (Military Engineer Services — MES), quality evidence
is scattered across registers and files: material batches, test certificates,
inspection reports, approvals, site photos, diaries, handover checklists.
The link between a BOQ work item and its evidence breaks predictably:
missing/orphaned test certificates, expired calibration, reused photos,
quantity over contract, missing sign-off, test after acceptance, missing
diary, reused batch conflicts, incomplete handover. Public audit reporting
has flagged documentation gaps weakening contractor accountability, including
abandoned accommodation worth **Rs 166.16 crore** cited in audit findings.

**Named user:** MES Garrison Engineers, Assistant Garrison Engineers and
quality staff answering for every work item: *where is the evidence, is it
valid, and what is missing?*

## The solution

MES-QA TRACE links every BOQ item to its evidence and runs a deterministic
rule engine over the linked evidence. ML only assists (document
classification, field extraction, exception ranking). It never certifies
construction quality, approves payment, or proves a photo truthful.

<div align="center">
<img src="docs/assets/workflow.png" alt="MES-QA TRACE workflow" width="100%">
</div>

## Features

| Feature | What it does |
|---|---|
| **Evidence graph** | Projects, BOQ, batches, tests, inspections, approvals, photos, diary, handover — linked per work item |
| **10 defect rules** | Deterministic checks with a severity-ranked exception queue |
| **Hash-based integrity** | SHA-256 hash chain; alteration after hashing is detectable *if* the original hash anchor is trusted (see [SECURITY.md](SECURITY.md) trust assumptions; not "tamper-proof") |
| **Audit pack** | JSON/CSV export + static HTML dashboard, fully offline |
| **ML assist** | Synthetic generator, doc classifier, field extraction, ranking; Colab T4 / CPU |
| **Reference API** | `/healthz` `/readyz` `/metrics` `/sync/batch`; Docker Compose + CI |

<div align="center">
<img src="docs/assets/architecture.png" alt="MES-QA TRACE architecture" width="100%">
</div>

## Proposed production architecture

The diagram below is the **proposed** production architecture. What runs today is the Python rule engine, reference API, ML baselines and notebooks in this repo — Android app, PostgreSQL/MinIO/Redis deployment and OIDC/RBAC are design, not shipped code.

```mermaid
flowchart LR
    A[Android capture<br/>offline, hash chain] -->|idempotent sync| B[Sync API<br/>auth, RBAC]
    B --> C[Evidence service]
    C --> D[(PostgreSQL)]
    C --> E[(MinIO / S3)]
    C --> F[OCR / ML workers<br/>Redis queue]
    F --> G[Validation engine<br/>10 rules]
    G --> H[Exception dashboard]
    H --> I[Engineer review]
    I --> J[Audit pack PDF/ZIP]
```

Full design: [ARCHITECTURE.md](ARCHITECTURE.md) ·
[System architecture PNG](docs/assets/system-architecture.png) ·
[SVG](docs/assets/system-architecture.svg)

## Measured results (synthetic)

| Benchmark | Result |
|---|---|
| Rule engine: seeded synthetic defects detected | **30/30 seeded synthetic defects** |
| Precision / recall (defined synthetic set) | **1.0 / 1.0** |
| False positives | **zero false positives in the defined synthetic set (0/170 clean records)** |
| Hash-integrity test | post-hash alteration detected, only altered record flagged (see trust assumptions) |
| Doc classifier (Colab T4, 1,200 test) | **1.0** |
| Field extraction (cert_id/date/material) | **1.0** |
| Exception ranking (T4 / CPU) | **0.8167 / 0.6833** |
| Tests | **39/39 pass** |

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/assets/defect-detection-by-type.png" alt="Defect detection by type" width="100%"><br>
      <b>Defect detection by type</b>
    </td>
    <td align="center" width="50%">
      <img src="docs/assets/precision-recall.png" alt="Precision and recall" width="100%"><br>
      <b>Precision and recall</b>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/assets/colab-t4-ml-metrics.png" alt="Colab T4 ML metrics" width="100%"><br>
      <b>Colab T4 ML metrics</b>
    </td>
    <td align="center" width="50%">
      <img src="docs/assets/ranking-accuracy.png" alt="Ranking accuracy" width="100%"><br>
      <b>Exception ranking accuracy</b>
    </td>
  </tr>
</table>

GPU proof: Tesla T4 15GB, CUDA 13.0, PyTorch 2.14.1, 6,000 synthetic docs
(4,800 train / 1,200 test), final loss 0.0681. Synthetic templates are easy —
this proves the CUDA pipeline, not real MES performance.

## Real public proxy evaluation (AG News — NOT MES data)

Real (non-synthetic) text classification to prove train/validation/test
discipline on real data. Downloaded at runtime from Hugging Face
`fancyzhx/ag_news` (HF card license: unknown; not redistributed here).
CORD v2 real receipts (CC-BY-4.0) was tried first; its datasets-server rows
API fails on image-parquet scan limits (see [Data card](docs/DATA_CARD.md)).

| Split | Size | Accuracy | Macro-F1 |
|---|---:|---:|---:|
| Train (group split, deduped) | 5098 | 0.9769 | 0.9768 |
| Validation (early stopping, best epoch 55) | 900 | 0.8956 | 0.8976 |
| Test (official AG News test, touched once) | 2000 | **0.881** | **0.8791** |

Test ECE (calibration): 0.1615 — confidence is
over-confident; abstention thresholds are in `results/real_proxy_metrics.json`.
This proves the ML pipeline on real text. It does **not** prove MES field
performance, OCR quality, or defence readiness.

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/assets/real-proxy-f1.png" alt="Real proxy F1" width="100%"><br>
      <b>Real proxy F1</b>
    </td>
    <td align="center" width="50%">
      <img src="docs/assets/real-proxy-confusion.png" alt="Real proxy confusion matrix" width="100%"><br>
      <b>Real proxy confusion matrix</b>
    </td>
  </tr>
  <tr>
    <td align="center" colspan="2">
      <img src="docs/assets/real-proxy-validation.png" alt="Real proxy validation" width="70%"><br>
      <b>Real proxy validation</b>
    </td>
  </tr>
</table>

Reproduce: `python3 ml/evaluate_real.py --train-n 6000 --test-n 2000`

### Real-data ingestion (authorized pilot)

`ml/real_data.py` imports real CSV/JSON evidence records (schema in module
docstring), validates with per-record errors, deduplicates by text hash, and
makes leakage-safe **group train/validation/test splits by project** with a
data-quality report. Fictitious format sample: `data/sample_evidence.csv`
(labelled sample, not real MES data).

## Quickstart

### Local

```bash
git clone https://github.com/Tomar-Ashish-Singh/mes-qa-trace.git
cd mes-qa-trace
python3 src/mes_qa_trace.py run
python3 -m unittest discover -s tests -v
make benchmark
```

### Docker

```bash
cp .env.example .env   # change every secret
docker compose up --build
curl http://127.0.0.1:8080/healthz
```

### Colab T4

Open `notebooks/MES_QA_TRACE_Colab_T4_SELFCONTAINED.ipynb`,
Runtime > Change runtime type > T4 GPU, Run all.

### API examples

```bash
curl http://127.0.0.1:8080/metrics
curl -X POST http://127.0.0.1:8080/sync/batch -H 'Content-Type: application/json' \
  -d '{"records":[{"client_uuid":"u1","type":"photo","sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}]}'
```

## Project structure

```
mes-qa-trace/
├── src/mes_qa_trace.py        # generator + rule engine + audit pack
├── ml/                        # dataset, model, train (CUDA/CPU)
├── api/server.py              # reference API
├── benchmarks/                # timing benchmark
├── notebooks/                 # Colab T4 notebooks
├── docs/                      # API / MODEL_CARD / DATA_CARD
│   └── assets/                # graphs + architecture PNG/SVG
├── results/                   # metrics, audit pack, benchmark
├── config/rules.json          # versioned rule config (rule_id/version/effective dates)
├── data/sample_evidence.csv   # fictitious format sample
├── tests/                     # 39 tests
├── docker-compose.yml  Dockerfile  Makefile  pyproject.toml
└── ARCHITECTURE.md  SECURITY.md  CHANGELOG.md  LICENSE
```

## Roadmap (12 months)

M1 MES workflow discovery (≥5 interviews — critical gate) · M2 schema/security ·
M3 offline Android · M4 evidence linkage · M5 OCR benchmark · M6 rules/anomaly ·
M7 authorised e-MB read-only import · M8 audit workflow · M9 pilot prep ·
M10 controlled pilot · M11 independent validation · M12 deployment candidate.

Budget (iDEX): Rs 25 lakh grant / Rs 50 lakh total; matching **unconfirmed**.

## What this does not yet prove

- That MES users have this problem in this form — no MES user has validated it; the gap vs MES e-MB is a hypothesis from public descriptions.
- Detection performance on real records: 30/30 is on seeded synthetic defects in structured fields the rules check. Real scans, OCR errors, ambiguous documents and adversarial reuse are untested.
- ML quality: MES classifier/extraction scores are on easy synthetic templates; AG News proxy (88.1% test) proves real-text pipeline only. Neither is trained on real MES documents; OCR on real scans unproven.
- Offline sync under conflict: the reference API now has idempotent replay/conflict handling (in-memory prototype store), but multi-device conflict resolution, restart persistence and the Android client are not built.
- Security: no OIDC/RBAC, per-project authorisation or independent security review yet; the optional API key is a local-evaluation boundary only.
- Immutable lifecycle: hash chaining detects post-hash alteration only against a trusted anchor; WORM storage, signed receipts and retention policy are proposed, not implemented.
- Commercial/funding readiness: matching contribution unconfirmed; no pilot, partner or deployment approval.

## Limitations

MES data synthetic + AG News real proxy · no MES user validation · novelty is a product/workflow
hypothesis vs MES e-MB, not proven patent claim · OCR on real scans unproven ·
matching finance unsecured.

## Docs

[Architecture](ARCHITECTURE.md) · [API](docs/API.md) ·
[Model card](docs/MODEL_CARD.md) · [Data card](docs/DATA_CARD.md) ·
[Security](SECURITY.md) · [Changelog](CHANGELOG.md)

---

<div align="center">

**Author: Ashish Tomar**

</div>
