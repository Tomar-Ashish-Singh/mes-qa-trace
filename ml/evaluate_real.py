#!/usr/bin/env python3
"""Real public proxy evaluation: AG News text classification.

IMPORTANT: AG News is real public news text, NOT MES/defence data. It proves
the classifier pipeline on real (non-synthetic) text with train/validation/test
discipline. It does not prove MES field performance. Data is downloaded at
runtime from Hugging Face datasets-server and is NOT redistributed in this repo
(HF card license: unknown; research evaluation only).

CORD v2 (real receipts, CC-BY-4.0) was tried first: datasets-server rows API
fails with scan-size limit on its image parquet, so it is documented in
docs/DATA_CARD.md as the preferred future proxy once parquet tooling is used.

Usage: python3 ml/evaluate_real.py --train-n 6000 --test-n 2000
"""
import argparse, json, os, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from model import TfidfSoftmax, metrics
from real_data import deduplicate, group_split, quality_report, validate_records

LABELS = ["World", "Sports", "Business", "Sci/Tech"]
API = "https://datasets-server.huggingface.co/rows?dataset=fancyzhx%2Fag_news&config=default&split={split}&offset={off}&length=100"

TOTALS = {"train": 120000, "test": 7600}
def fetch(split, n):
    # spaced offsets across the whole split: avoids ordered-block label skew
    pages = max(1, n // 100); step = max(100, (TOTALS[split] - 100) // pages)
    rows = []
    for i in range(pages):
        off = min(i * step, TOTALS[split] - 100)
        with urllib.request.urlopen(API.format(split=split, off=off), timeout=60) as r:
            data = json.load(r)
        rows.extend(x["row"] for x in data["rows"])
    return rows[:n]

def to_records(rows, split_name):
    # group by headline source token prefix is weak; use 100-row block as group
    # so near-duplicate wire updates in one block never cross splits.
    return [{"record_id": f"agnews-{split_name}-{i}", "project_id": f"block-{split_name}-{i//100}",
             "doc_type": LABELS[r["label"]], "text": r["text"], "source": "AG News (HF fancyzhx/ag_news)"}
            for i, r in enumerate(rows)]

def calibration(y_true, pred, conf, labels, bins=10):
    correct = np.array([a == b for a, b in zip(y_true, pred)], dtype=float)
    ece, table = 0.0, []
    for lo in np.linspace(0, 1, bins, endpoint=False):
        m = (conf >= lo) & (conf < lo + 1 / bins)
        if m.sum():
            gap = abs(conf[m].mean() - correct[m].mean())
            ece += gap * m.mean()
            table.append({"bin": round(float(lo), 2), "n": int(m.sum()),
                          "mean_confidence": round(float(conf[m].mean()), 4),
                          "accuracy": round(float(correct[m].mean()), 4)})
    abst = {}
    for t in (0.5, 0.7, 0.9):
        m = conf >= t
        abst[str(t)] = {"coverage": round(float(m.mean()), 4),
                        "accuracy_on_covered": round(float(correct[m].mean()), 4) if m.sum() else None}
    return {"ece": round(float(ece), 4), "bins": table, "abstention": abst}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train-n", type=int, default=6000)
    ap.add_argument("--test-n", type=int, default=2000)
    ap.add_argument("--out", default="results/real_proxy_metrics.json")
    a = ap.parse_args()
    train_rows, test_rows = fetch("train", a.train_n), fetch("test", a.test_n)
    pool, errors = validate_records(to_records(train_rows, "train"))
    pool, dropped = deduplicate(pool)
    # train/validation from official train (group split); test = official test, touched once
    tv = group_split(pool, ratios=(0.85, 0.15, 0.0), seed=42)
    train, val = tv["train"], tv["validation"]
    test, _ = validate_records(to_records(test_rows, "test"))
    test, test_dropped = deduplicate(test)
    model = TfidfSoftmax(LABELS, max_features=8000, min_df=2)
    model.fit([r["text"] for r in train], [r["doc_type"] for r in train],
              epochs=80, lr=0.5, val_docs=[r["text"] for r in val],
              val_y=[r["doc_type"] for r in val], patience=8)
    train_pred, _ = model.predict([r["text"] for r in train])
    val_pred, val_conf = model.predict([r["text"] for r in val])
    test_pred, test_conf = model.predict([r["text"] for r in test])
    out = {
        "dataset": "AG News via Hugging Face fancyzhx/ag_news (real public news text)",
        "license_note": "HF card license unknown; downloaded at runtime, not redistributed; research evaluation only",
        "is_mes_data": False,
        "warning": "Real public proxy only. NOT MES/defence data; does not prove field performance.",
        "split_sizes": {"train": len(train), "validation": len(val), "test_official": len(test)},
        "duplicates_dropped_train_pool": dropped, "duplicates_dropped_test": test_dropped,
        "validation_errors": len(errors),
        "best_epoch_by_validation": model.best_epoch,
        "validation_history": model.history,
        "train": metrics([r["doc_type"] for r in train], train_pred, LABELS),
        "validation": metrics([r["doc_type"] for r in val], val_pred, LABELS),
        "test": metrics([r["doc_type"] for r in test], test_pred, LABELS),
        "test_calibration": calibration([r["doc_type"] for r in test], test_pred, test_conf, LABELS),
        "quality": quality_report(pool, errors, dropped),
    }
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    json.dump(out, open(a.out, "w"), indent=2)
    print(json.dumps({k: out[k] for k in ("dataset", "split_sizes", "best_epoch_by_validation")}, indent=2))
    print("train acc/macroF1", out["train"]["accuracy"], out["train"]["macro_f1"])
    print("validation acc/macroF1", out["validation"]["accuracy"], out["validation"]["macro_f1"])
    print("TEST acc/macroF1", out["test"]["accuracy"], out["test"]["macro_f1"], "ECE", out["test_calibration"]["ece"])
    print(json.dumps(out["test"]["per_class"], indent=2))

if __name__ == "__main__":
    main()
