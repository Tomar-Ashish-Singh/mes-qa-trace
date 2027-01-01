<div align="center">

# MES-QA TRACE

### Rule-based quality-evidence QA for defence construction, ML-assisted

**Rules decide · ML ranks · Engineers dispose**

![Android](https://img.shields.io/badge/Android-1.0.12-3DDC84?style=for-the-badge&logo=android&logoColor=white)
![Offline](https://img.shields.io/badge/offline-no%20INTERNET%20permission-blue?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue?style=for-the-badge&logo=python&logoColor=white)
![Tests](https://img.shields.io/badge/tests-39%2F39%20passing-brightgreen?style=for-the-badge)
![Domain](https://img.shields.io/badge/domain-defence%20construction%20(MES)-orange?style=for-the-badge)
![Version](https://img.shields.io/badge/version-1.0.12-purple?style=for-the-badge)

<img src="docs/assets/system-architecture.png" alt="MES-QA TRACE system architecture" width="100%">

**Author: Ashish Tomar**

</div>

> Built for the **iDEX Open Challenge** for Military Engineer Services (MES)
> quality assurance. A working Android app is now available as a
> controlled-evaluation candidate (below), alongside the Python rule engine,
> reference API and ML pipeline in this repository. Demo data is synthetic,
> with the ML pipeline also evaluated on real public proxy data. Real-data
> ingestion (`ml/real_data.py`) is ready for an authorized MES pilot.

---

## Android App — MES-QA TRACE 1.0.12

A working Android application is available as a **controlled-evaluation candidate**.

- **Download:** [MES-QA-TRACE-1.0.12.apk](https://github.com/Tomar-Ashish-Singh/mes-qa-trace/releases/download/v1.0.12/MES-QA-TRACE-1.0.12.apk) · [Release notes](https://github.com/Tomar-Ashish-Singh/mes-qa-trace/releases/tag/v1.0.12)
- **Package:** `space.kryvond.mesqatrace` · **Size:** 15 MB · **Android:** 8.0+
- **Permissions:** CAMERA only — no INTERNET, completely offline
- **SHA256:** `9542ff2f294b102213deed9a46bed7f3a66d1db46bdad5a901d2e103476f4f06`
- Hindi/English, camera/gallery capture, offline OCR, image certificate classifier, structured projects/BOQ/evidence/exceptions/approvals, audit trail, human approval, JSON+CSV export, import/restore.
- Synthetic ML clearly labelled. No MES validation yet.

---

## Contents

- [Android App — MES-QA TRACE 1.0.12](#android-app--mes-qa-trace-1012)
- [The problem](#the-problem)
- [The solution](#the-solution)
- [Features](#features)
- [Architecture](#architecture)
- [Measured results (synthetic)](#measured-results-synthetic)
- [Real public proxy evaluation](#real-public-proxy-evaluation-ag-news--not-mes-data)
- [How to run](#how-to-run)
- [Repository structure](#repository-structure)
- [Roadmap](#roadmap)
- [Current stage](#current-stage)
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
diary, reused batch conflicts, incomplete handover.

**Named user:** MES Garrison Engineers, Assistant Garrison Engineers and
quality staff answering for every work item: *where is the evidence, is it
valid, and what is missing?*

## The solution

MES-QA TRACE links every BOQ item to its evidence and runs a deterministic
rule engine over the linked evidence. ML only assists (document
classification, field extraction, exception ranking). It never certifies
construction quality, approves payment, or proves a photo truthful. The
Android app brings the same workflow to the site: capture evidence offline,
structure it against projects and BOQ items, review exceptions, record human
approvals, and export an audit-ready pack — with no network connection.

<div align="center">
<img src="docs/assets/workflow.png" alt="MES-QA TRACE workflow" width="100%">
</div>

## Features

| Feature | What it does |
|---|---|
| **Android app (1.0.12)** | Offline-first capture in Hindi/English: camera/gallery, offline OCR, image certificate classifier, structured projects/BOQ/evidence/exceptions/approvals, audit trail, human approval, JSON+CSV export, import/restore |
| **Evidence graph** | Projects, BOQ, batches, tests, inspections, approvals, photos, diary, handover — linked per work item |
| **10 defect rules** | Deterministic checks with a severity-ranked exception queue |
| **Hash-based integrity** | SHA-256 hash chain; alteration after hashing is detectable *if* the original hash anchor is trusted (see [SECURITY.md](SECURITY.md) trust assumptions; not "tamper-proof") |
| **Audit pack** | JSON/CSV export + static HTML dashboard, fully offline |
| **ML assist** | Synthetic generator, doc classifier, field extraction, ranking; Colab T4 / CPU |
| **Reference API** | `/healthz` `/readyz` `/metrics` `/sync/batch`; Docker Compose + CI |

<div align="center">
<img src="docs/assets/architecture.png" alt="MES-QA TRACE architecture" width="100%">
</div>

## Architecture

What runs today: the Android app (controlled-evaluation candidate), the
Python rule engine, the reference API, ML baselines and notebooks in this
repo. The diagram below is the **proposed** production architecture —
PostgreSQL/MinIO/Redis deployment and OIDC/RBAC are design, not shipped code.

**Flow:** Android capture (offline, hash chain) → Sync API (auth, RBAC) →
Evidence service → OCR / ML workers (Redis queue) → Validation engine
(10 rules) → Exception dashboard → Engineer review → Audit pack (PDF/ZIP)

**Storage:** PostgreSQL (evidence graph) · MinIO / S3 (original evidence)

<div align="center">
<img src="docs/assets/system-architecture.png" alt="MES-QA TRACE proposed production architecture" width="100%">
</div>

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

Note on ranking: the CPU (0.6833) vs Colab T4 (0.8167) gap is from the offline ML ranking experiments. In the mobile app, rule-based severity is primary — the deterministic rule engine decides severity and the exception queue order. ML ranking is assistive only and no quantized ML model decides outcomes on-device.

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

## How to run

### Android app

Download [MES-QA-TRACE-1.0.12.apk](https://github.com/Tomar-Ashish-Singh/mes-qa-trace/releases/download/v1.0.12/MES-QA-TRACE-1.0.12.apk)
from the [v1.0.12 release](https://github.com/Tomar-Ashish-Singh/mes-qa-trace/releases/tag/v1.0.12),
verify the SHA256 above, and install on Android 8.0+. The app works
completely offline; the only permission it requests is CAMERA.

### Local (Python)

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

Open `notebooks/MES_QA_TRACE_Colab_T4_Full.ipynb`,
Runtime > Change runtime type > T4 GPU, Run all.

### API examples

```bash
curl http://127.0.0.1:8080/metrics
curl -X POST http://127.0.0.1:8080/sync/batch -H 'Content-Type: application/json' \
  -d '{"records":[{"client_uuid":"u1","type":"photo","sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}]}'
```

## Repository structure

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
└── ARCHITECTURE.md  SECURITY.md  CHANGELOG.md
```

## Roadmap

MES workflow discovery with users · schema/security hardening · evidence
linkage · OCR benchmark on real scans · rules/anomaly refinement ·
authorised e-MB read-only import · audit workflow · controlled pilot ·
independent validation · deployment candidate. The offline Android app
(1.0.12) is shipped as a controlled-evaluation candidate.

## Current stage

Working today: Android app 1.0.12 (controlled-evaluation candidate), rule
engine, evidence graph, hash-chain integrity, audit pack, reference API, ML
assist and notebooks. Not yet done: MES user validation, real-record/OCR
evaluation, OIDC/RBAC and a controlled pilot.

## Limitations

MES data synthetic + AG News real proxy · no MES user validation yet ·
novelty is a product/workflow hypothesis vs MES e-MB, not a proven patent
claim · OCR on real scans unproven · pilot partner to be confirmed ·
production backend deployment is design, not shipped code.

## Docs

[Architecture](ARCHITECTURE.md) · [API](docs/API.md) ·
[Model card](docs/MODEL_CARD.md) · [Data card](docs/DATA_CARD.md) ·
[Security](SECURITY.md) · [Changelog](CHANGELOG.md)

---

<div align="center">

**Author: Ashish Tomar**

</div>
