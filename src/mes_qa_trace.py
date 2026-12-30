#!/usr/bin/env python3
"""MES-QA TRACE prototype: offline-first quality-evidence assurance for
defence construction (MES). Synthetic data only. Python stdlib only.

Links BOQ work items to material batches, test reports, inspections,
approvals, photos, diary entries and handover records; detects seeded
evidence defects with a deterministic rule engine; ranks exceptions;
exports an audit pack. This is an early-stage prototype, not a
defence-grade or user-validated system.
"""
import argparse
import csv
import hashlib
import html
import json
import os
import random
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta

SEED = 20261230
DEFECT_TYPES = [
    "missing_test_cert",
    "orphaned_report",
    "expired_calibration",
    "duplicate_photo_hash",
    "quantity_over_contract",
    "missing_signoff",
    "test_after_acceptance",
    "missing_diary",
    "reused_batch_conflict",
    "incomplete_handover",
]
SEVERITY = {
    "missing_test_cert": 9,
    "orphaned_report": 7,
    "expired_calibration": 8,
    "duplicate_photo_hash": 8,
    "quantity_over_contract": 9,
    "missing_signoff": 8,
    "test_after_acceptance": 9,
    "missing_diary": 5,
    "reused_batch_conflict": 8,
    "incomplete_handover": 6,
}
RULESET_VERSION = "1.0.0"
DEFAULT_RULES = {d: {"rule_id": f"MESQA-{i:03d}", "defect_type": d,
                     "version": "1.0.0", "effective_from": "2026-12-30",
                     "effective_to": None, "enabled": True,
                     "severity": SEVERITY[d]}
                 for i, d in enumerate(DEFECT_TYPES, 1)}


def load_rules(path=None):
    """Load versioned rules from config/rules.json (or $RULES_PATH).

    Falls back to DEFAULT_RULES if no config exists. Returns
    (ruleset_version, {defect_type: rule}). Unknown defect types in the
    config are ignored; missing types fall back to defaults so a partial
    config cannot silently disable the whole engine."""
    candidates = [path, os.environ.get("RULES_PATH"),
                  os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "..", "config", "rules.json")]
    for cand in candidates:
        if cand and os.path.exists(cand):
            with open(cand) as f:
                cfg = json.load(f)
            merged = dict(DEFAULT_RULES)
            for rule in cfg.get("rules", []):
                if rule.get("defect_type") in merged:
                    merged[rule["defect_type"]] = {**merged[rule["defect_type"]], **rule}
            return cfg.get("ruleset_version", RULESET_VERSION), merged
    return RULESET_VERSION, dict(DEFAULT_RULES)


MATERIALS = ["cement", "steel", "aggregate", "bitumen", "bricks", "cable", "paint", "timber"]
WORK_ITEMS = [
    "RCC foundation", "Brick masonry", "Plastering", "Road surfacing",
    "Drainage works", "Electrical wiring", "Roof waterproofing",
    "Floor tiling", "Boundary wall", "Water supply line",
]


def _d(d):
    return d.isoformat()


def generate(seed=SEED):
    """Return (dataset, ground_truth). 3 projects, 50 BOQ items,
    200 evidence records, 30 seeded defects (3 per type)."""
    rng = random.Random(seed)
    projects = [
        {"project_id": f"P{i+1}", "name": name, "station": station}
        for i, (name, station) in enumerate([
            ("Married accommodation block", "Station A (synthetic)"),
            ("Technical building extension", "Station B (synthetic)"),
            ("Internal road and drainage", "Station C (synthetic)"),
        ])
    ]
    boq_items = []
    for i in range(50):
        boq_items.append({
            "boq_id": f"BOQ-{i+1:03d}",
            "project_id": projects[i % 3]["project_id"],
            "work_item": WORK_ITEMS[i % len(WORK_ITEMS)],
            "material": MATERIALS[i % len(MATERIALS)],
            "contract_qty": 100 + (i * 37) % 900,
            "unit": "unit",
            "acceptance_date": _d(date(2026, 9, 1) + timedelta(days=i * 2)),
        })
    boq_by_id = {b["boq_id"]: b for b in boq_items}

    records = []
    fourth_types = ["photo", "approval", "diary", "handover"]
    for i, boq in enumerate(boq_items):
        acc = date.fromisoformat(boq["acceptance_date"])
        base = acc - timedelta(days=30)
        records.append({
            "record_id": f"EV-{len(records)+1:04d}", "type": "material_batch",
            "boq_id": boq["boq_id"], "project_id": boq["project_id"],
            "batch_id": f"BATCH-{i+1:03d}", "material": boq["material"],
            "quantity": int(boq["contract_qty"] * 0.9),
            "date": _d(base),
        })
        records.append({
            "record_id": f"EV-{len(records)+1:04d}", "type": "test_report",
            "boq_id": boq["boq_id"], "project_id": boq["project_id"],
            "cert_id": f"CERT-{i+1:03d}",
            "test_date": _d(base + timedelta(days=10)),
            "calibration_expiry": _d(base + timedelta(days=180)),
            "result": "pass",
        })
        records.append({
            "record_id": f"EV-{len(records)+1:04d}", "type": "inspection",
            "boq_id": boq["boq_id"], "project_id": boq["project_id"],
            "inspector": f"Inspector-{1 + i % 5}",
            "date": _d(base + timedelta(days=20)),
            "diary_present": True,
            "outcome": "accepted",
        })
        fourth = fourth_types[i % 4]
        rec = {
            "record_id": f"EV-{len(records)+1:04d}", "type": fourth,
            "boq_id": boq["boq_id"], "project_id": boq["project_id"],
            "date": _d(base + timedelta(days=25)),
        }
        if fourth == "photo":
            rec["photo_hash"] = hashlib.sha256(f"photo-{i}".encode()).hexdigest()
        elif fourth == "approval":
            rec["signed_by"] = f"Approver-{1 + i % 4}"
        elif fourth == "diary":
            rec["diary_present"] = True
            rec["entries"] = 12
        elif fourth == "handover":
            rec["checklist_total"] = 20
            rec["checklist_done"] = 20
        records.append(rec)

    assert len(records) == 200, len(records)

    # Near-miss clean records (should NOT be flagged): quantity exactly at
    # contract, calibration expiring the day after test, test on acceptance
    # day, handover 19/20 with waiver noted as complete-by-waiver flag off.
    # (Kept simple: exact-boundary values that rules must treat as clean.)
    batches = [r for r in records if r["type"] == "material_batch"]
    tests = [r for r in records if r["type"] == "test_report"]
    batches[0]["quantity"] = boq_by_id[batches[0]["boq_id"]]["contract_qty"]
    tests[0]["calibration_expiry"] = _d(date.fromisoformat(tests[0]["test_date"]) + timedelta(days=1))
    tests[1]["test_date"] = boq_by_id[tests[1]["boq_id"]]["acceptance_date"]

    # --- Seed 30 defects, 3 per type, on distinct records where possible.
    ground_truth = []
    used = set()

    def pick(pool, n=3):
        chosen = []
        for r in pool:
            if r["record_id"] in used:
                continue
            chosen.append(r)
            used.add(r["record_id"])
            if len(chosen) == n:
                break
        assert len(chosen) == n, pool
        return chosen

    def seed_defect(rec, dtype):
        ground_truth.append({"record_id": rec["record_id"], "defect_type": dtype,
                             "boq_id": rec.get("boq_id")})

    # Skip first two tests (near-miss clean) by starting pools later.
    for rec in pick(tests[5:]):
        rec["cert_id"] = None
        seed_defect(rec, "missing_test_cert")
    for rec in pick(tests[5:]):
        rec["boq_id"] = "BOQ-999"
        seed_defect(rec, "orphaned_report")
    for rec in pick(tests[5:]):
        rec["calibration_expiry"] = _d(date.fromisoformat(rec["test_date"]) - timedelta(days=5))
        seed_defect(rec, "expired_calibration")
    photos = [r for r in records if r["type"] == "photo"]
    for rec in pick(photos[1:]):
        rec["photo_hash"] = photos[0]["photo_hash"]
        seed_defect(rec, "duplicate_photo_hash")
    for rec in pick(batches[2:]):
        rec["quantity"] = boq_by_id[rec["boq_id"]]["contract_qty"] + 50
        seed_defect(rec, "quantity_over_contract")
    approvals = [r for r in records if r["type"] == "approval"]
    for rec in pick(approvals):
        rec["signed_by"] = None
        seed_defect(rec, "missing_signoff")
    for rec in pick(tests[5:]):
        rec["test_date"] = _d(date.fromisoformat(
            boq_by_id[rec["boq_id"]]["acceptance_date"]) + timedelta(days=7))
        seed_defect(rec, "test_after_acceptance")
    diaries = [r for r in records if r["type"] == "diary"]
    for rec in pick(diaries):
        rec["diary_present"] = False
        rec["entries"] = 0
        seed_defect(rec, "missing_diary")
    # Reused batch: copy an early batch_id+material conflict onto later
    # batches in a different project with a different material.
    for rec in pick(batches[20:]):
        rec["batch_id"] = batches[1]["batch_id"]
        rec["material"] = "steel" if batches[1]["material"] != "steel" else "cement"
        seed_defect(rec, "reused_batch_conflict")
    handovers = [r for r in records if r["type"] == "handover"]
    for rec in pick(handovers):
        rec["checklist_done"] = 14
        seed_defect(rec, "incomplete_handover")

    assert len(ground_truth) == 30, len(ground_truth)
    rng.shuffle(records)  # deterministic shuffle; ids stay stable

    # Hash chain over records in record_id order (tamper evidence).
    _apply_hash_chain(records)

    dataset = {"projects": projects, "boq_items": boq_items, "records": records,
               "seed": seed, "synthetic": True}
    return dataset, ground_truth


def _canonical(rec):
    return json.dumps({k: v for k, v in rec.items() if k != "chain_hash"},
                      sort_keys=True, separators=(",", ":"))


def _apply_hash_chain(records):
    prev = "GENESIS"
    for rec in sorted(records, key=lambda r: r["record_id"]):
        rec["chain_hash"] = hashlib.sha256((prev + _canonical(rec)).encode()).hexdigest()
        prev = rec["chain_hash"]


def verify_hash_chain(records):
    """Return list of record_ids whose chain hash does not verify."""
    bad = []
    prev = "GENESIS"
    for rec in sorted(records, key=lambda r: r["record_id"]):
        expected = hashlib.sha256((prev + _canonical(rec)).encode()).hexdigest()
        if rec.get("chain_hash") != expected:
            bad.append(rec["record_id"])
        prev = rec.get("chain_hash", expected)
    return bad


def detect(dataset, rules=None, ruleset_version=None):
    """Deterministic rule engine. Returns ranked exceptions list.

    Rules come from config/rules.json via load_rules() unless supplied.
    Each exception records rule_id, rule_version and ruleset_version so
    a historical audit pack stays reproducible after rules change."""
    boq_by_id = {b["boq_id"]: b for b in dataset["boq_items"]}
    records = sorted(dataset["records"], key=lambda r: r["record_id"])
    exceptions = []
    if rules is None:
        ruleset_version, rules = load_rules()
    elif ruleset_version is None:
        ruleset_version = RULESET_VERSION

    def flag(rec, dtype, detail):
        rule = rules.get(dtype, DEFAULT_RULES[dtype])
        if not rule.get("enabled", True):
            return
        exceptions.append({
            "record_id": rec["record_id"], "defect_type": dtype,
            "boq_id": rec.get("boq_id"), "project_id": rec.get("project_id"),
            "severity": rule.get("severity", SEVERITY[dtype]), "detail": detail,
            "rule_id": rule.get("rule_id"), "rule_version": rule.get("version"),
            "ruleset_version": ruleset_version,
        })

    seen_photo_hash = {}
    seen_batch = {}
    for rec in records:
        t = rec["type"]
        boq = boq_by_id.get(rec.get("boq_id"))
        if t == "test_report":
            if boq is None:
                flag(rec, "orphaned_report", f"BOQ {rec.get('boq_id')} not in contract BOQ list")
            if not rec.get("cert_id"):
                flag(rec, "missing_test_cert", "Test report has no certificate id")
            if rec.get("calibration_expiry") and rec["calibration_expiry"] < rec["test_date"]:
                flag(rec, "expired_calibration",
                     f"Calibration expired {rec['calibration_expiry']} before test {rec['test_date']}")
            if boq and rec["test_date"] > boq["acceptance_date"]:
                flag(rec, "test_after_acceptance",
                     f"Test {rec['test_date']} after acceptance {boq['acceptance_date']}")
        elif t == "material_batch":
            if boq and rec["quantity"] > boq["contract_qty"]:
                flag(rec, "quantity_over_contract",
                     f"Quantity {rec['quantity']} exceeds contract {boq['contract_qty']}")
            prev = seen_batch.get(rec["batch_id"])
            if prev and (prev["material"] != rec["material"]
                         or prev["project_id"] != rec["project_id"]):
                flag(rec, "reused_batch_conflict",
                     f"Batch {rec['batch_id']} already used in {prev['project_id']} "
                     f"as {prev['material']}")
            else:
                seen_batch.setdefault(rec["batch_id"], rec)
        elif t == "photo":
            if rec["photo_hash"] in seen_photo_hash:
                flag(rec, "duplicate_photo_hash",
                     f"Photo hash duplicates {seen_photo_hash[rec['photo_hash']]}")
            else:
                seen_photo_hash[rec["photo_hash"]] = rec["record_id"]
        elif t == "approval":
            if not rec.get("signed_by"):
                flag(rec, "missing_signoff", "Approval has no sign-off")
        elif t == "diary":
            if not rec.get("diary_present"):
                flag(rec, "missing_diary", "Site diary missing for this work item")
        elif t == "handover":
            if rec.get("checklist_done", 0) < rec.get("checklist_total", 0):
                flag(rec, "incomplete_handover",
                     f"Handover checklist {rec['checklist_done']}/{rec['checklist_total']}")
    exceptions.sort(key=lambda e: (-e["severity"], e["record_id"], e["defect_type"]))
    return exceptions


def evaluate(dataset, ground_truth, exceptions):
    gt = {(g["record_id"], g["defect_type"]) for g in ground_truth}
    det = {(e["record_id"], e["defect_type"]) for e in exceptions}
    per_type = {}
    for dtype in DEFECT_TYPES:
        g = {x for x in gt if x[1] == dtype}
        d = {x for x in det if x[1] == dtype}
        tp = len(g & d)
        per_type[dtype] = {
            "seeded": len(g), "detected": len(d), "true_positives": tp,
            "precision": round(tp / len(d), 4) if d else None,
            "recall": round(tp / len(g), 4) if g else None,
        }
    tp = len(gt & det)
    clean_records = len(dataset["records"]) - len({g["record_id"] for g in ground_truth})
    fp = len(det - gt)
    # Tamper test: mutate a copy of one record, chain must flag it.
    import copy
    tampered = copy.deepcopy(dataset["records"])
    victim = sorted(tampered, key=lambda r: r["record_id"])[10]
    victim["quantity"] = victim.get("quantity", 0) + 999 if "quantity" in victim else 999
    victim["tampered_field"] = True
    tamper_bad = verify_hash_chain(tampered)
    # Repeatability: run engine twice, compare canonical output hash.
    run1 = hashlib.sha256(json.dumps(detect(dataset), sort_keys=True).encode()).hexdigest()
    run2 = hashlib.sha256(json.dumps(detect(dataset), sort_keys=True).encode()).hexdigest()
    return {
        "ruleset_version": load_rules()[0],
        "projects": len(dataset["projects"]),
        "boq_items": len(dataset["boq_items"]),
        "evidence_records": len(dataset["records"]),
        "seeded_defects": len(gt),
        "detections": len(det),
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": len(gt - det),
        "precision": round(tp / len(det), 4) if det else None,
        "recall": round(tp / len(gt), 4) if gt else None,
        "clean_records": clean_records,
        "false_positive_rate_on_clean": round(fp / clean_records, 4) if clean_records else None,
        "per_defect_type": per_type,
        "hash_chain_valid_on_original": verify_hash_chain(dataset["records"]) == [],
        "tamper_test": {
            "tampered_record": victim["record_id"],
            "detected": victim["record_id"] in tamper_bad,
            "records_flagged": tamper_bad,
        },
        "repeatability": {"identical_output_hash": run1 == run2, "output_hash": run1},
    }


def audit_pack(dataset, exceptions, metrics):
    by_project = defaultdict(list)
    for e in exceptions:
        by_project[e["project_id"]].append(e)
    return {
        "generated_by": "MES-QA TRACE prototype (synthetic data)",
        "metrics": metrics,
        "exceptions_ranked": exceptions,
        "exceptions_by_project": dict(by_project),
        "boq_coverage": {
            b["boq_id"]: {
                "project_id": b["project_id"], "work_item": b["work_item"],
                "evidence_records": sum(1 for r in dataset["records"]
                                         if r.get("boq_id") == b["boq_id"]),
                "exceptions": sum(1 for e in exceptions if e["boq_id"] == b["boq_id"]),
            } for b in dataset["boq_items"]
        },
    }


def dashboard_html(dataset, exceptions, metrics):
    rows = "\n".join(
        f"<tr><td>{e['severity']}</td><td>{html.escape(e['defect_type'])}</td>"
        f"<td>{html.escape(e['record_id'])}</td><td>{html.escape(str(e['boq_id']))}</td>"
        f"<td>{html.escape(str(e['project_id']))}</td><td>{html.escape(e['detail'])}</td></tr>"
        for e in exceptions)
    per_type = "\n".join(
        f"<tr><td>{html.escape(k)}</td><td>{v['seeded']}</td><td>{v['detected']}</td>"
        f"<td>{v['precision']}</td><td>{v['recall']}</td></tr>"
        for k, v in metrics["per_defect_type"].items())
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>MES-QA TRACE — synthetic demo dashboard</title>
<style>body{{font-family:system-ui,sans-serif;margin:2rem;max-width:1100px}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #ccc;padding:6px;text-align:left}}
.note{{background:#fff8e1;padding:1rem;border:1px solid #e0c36a}}</style></head><body>
<h1>MES-QA TRACE — quality-evidence assurance (synthetic demo)</h1>
<p class="note">Prototype on synthetic data only. Not defence-grade, not user-validated.
Deterministic rules on structured records; real-world performance will differ.</p>
<h2>Summary</h2>
<ul>
<li>Projects: {metrics['projects']} · BOQ items: {metrics['boq_items']} ·
Evidence records: {metrics['evidence_records']}</li>
<li>Seeded defects: {metrics['seeded_defects']} · Detections: {metrics['detections']} ·
Precision: {metrics['precision']} · Recall: {metrics['recall']}</li>
<li>False positives: {metrics['false_positives']} on {metrics['clean_records']} clean records
(rate {metrics['false_positive_rate_on_clean']})</li>
<li>Hash chain valid: {metrics['hash_chain_valid_on_original']} ·
Tamper detected: {metrics['tamper_test']['detected']} ·
Repeatable: {metrics['repeatability']['identical_output_hash']}</li>
</ul>
<h2>Per defect type</h2>
<table><tr><th>Type</th><th>Seeded</th><th>Detected</th><th>Precision</th><th>Recall</th></tr>
{per_type}</table>
<h2>Ranked exceptions</h2>
<table><tr><th>Severity</th><th>Type</th><th>Record</th><th>BOQ</th><th>Project</th><th>Detail</th></tr>
{rows}</table>
</body></html>
"""


def results_md(metrics):
    lines = [
        "# MES-QA TRACE — measured results (synthetic data)",
        "",
        "Generated by `python3 src/mes_qa_trace.py run`. All data synthetic;",
        "deterministic rules on structured records. Not defence-grade,",
        "not user-validated, no real MES data used.",
        "",
        f"- Projects: {metrics['projects']}",
        f"- BOQ items: {metrics['boq_items']}",
        f"- Evidence records: {metrics['evidence_records']}",
        f"- Seeded defects: {metrics['seeded_defects']}",
        f"- Detections: {metrics['detections']}",
        f"- True positives: {metrics['true_positives']}",
        f"- False positives: {metrics['false_positives']}",
        f"- False negatives: {metrics['false_negatives']}",
        f"- Precision: {metrics['precision']}",
        f"- Recall: {metrics['recall']}",
        f"- False-positive rate on clean records: "
        f"{metrics['false_positive_rate_on_clean']} "
        f"({metrics['false_positives']}/{metrics['clean_records']})",
        f"- Hash chain valid on original data: {metrics['hash_chain_valid_on_original']}",
        f"- Tamper test: record {metrics['tamper_test']['tampered_record']} "
        f"modified after hashing; detected: {metrics['tamper_test']['detected']}",
        f"- Repeatability: identical output hash across two runs: "
        f"{metrics['repeatability']['identical_output_hash']}",
        "",
        "## Per defect type",
        "",
        "| Type | Seeded | Detected | Precision | Recall |",
        "|---|---:|---:|---:|---:|",
    ]
    for k, v in metrics["per_defect_type"].items():
        lines.append(f"| {k} | {v['seeded']} | {v['detected']} | {v['precision']} | {v['recall']} |")
    lines += [
        "",
        "## Honest interpretation",
        "",
        "High scores are expected here: defects were seeded into structured",
        "fields and rules check those same fields. This proves the evidence-",
        "linking, rule, ranking, hash-chain and audit-pack pipeline works end",
        "to end; it does not prove detection performance on real, messy,",
        "scanned or adversarial MES records. That requires real data, user",
        "validation and independent testing — none claimed here.",
        "",
    ]
    return "\n".join(lines)


def run_all(out_dir):
    dataset, ground_truth = generate()
    exceptions = detect(dataset)
    metrics = evaluate(dataset, ground_truth, exceptions)
    os.makedirs(out_dir, exist_ok=True)
    root = os.path.dirname(os.path.abspath(out_dir))
    with open(os.path.join(out_dir, "metrics.json"), "w") as f:
        json.dump(metrics, f, indent=2)
    with open(os.path.join(out_dir, "audit_pack.json"), "w") as f:
        json.dump(audit_pack(dataset, exceptions, metrics), f, indent=2)
    with open(os.path.join(out_dir, "exceptions.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["severity", "defect_type", "record_id",
                                          "boq_id", "project_id", "detail",
                                          "rule_id", "rule_version",
                                          "ruleset_version"],
                           extrasaction="ignore")
        w.writeheader()
        w.writerows(exceptions)
    with open(os.path.join(out_dir, "synthetic_dataset.json"), "w") as f:
        json.dump(dataset, f, indent=2)
    with open(os.path.join(out_dir, "ground_truth.json"), "w") as f:
        json.dump(ground_truth, f, indent=2)
    with open(os.path.join(root, "dashboard.html"), "w") as f:
        f.write(dashboard_html(dataset, exceptions, metrics))
    with open(os.path.join(root, "RESULTS.md"), "w") as f:
        f.write(results_md(metrics))
    return dataset, ground_truth, exceptions, metrics


def main(argv=None):
    parser = argparse.ArgumentParser(description="MES-QA TRACE prototype (synthetic data)")
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("run", help="generate data, detect defects, write results + dashboard")
    sub.add_parser("summary", help="print metrics summary only")
    args = parser.parse_args(argv)
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.path.join(os.path.dirname(here), "results")
    dataset, gt, exceptions, metrics = run_all(out_dir)
    print(f"Projects {metrics['projects']} | BOQ {metrics['boq_items']} | "
          f"records {metrics['evidence_records']} | seeded {metrics['seeded_defects']}")
    print(f"Detections {metrics['detections']} | precision {metrics['precision']} | "
          f"recall {metrics['recall']} | FP {metrics['false_positives']} | "
          f"FN {metrics['false_negatives']}")
    print(f"Tamper detected {metrics['tamper_test']['detected']} | "
          f"repeatable {metrics['repeatability']['identical_output_hash']}")
    print("Top exceptions:")
    for e in exceptions[:5]:
        print(f"  sev{e['severity']} {e['defect_type']} {e['record_id']} {e['boq_id']}")
    print(f"Wrote results to {out_dir}, dashboard.html and RESULTS.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
