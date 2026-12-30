"""Real-data ingestion for authorized MES pilot data + public proxy data.

No real MES data is bundled or claimed. This module imports evidence records
supplied by an authorized pilot (CSV/JSON), validates them against a documented
schema, deduplicates, and makes leakage-safe group splits.

Schema (one record per evidence document):
  record_id   str, required, unique
  project_id  str, required  (group key: never split a project across sets)
  template_id str, optional  (group key fallback)
  doc_type    str, required  (label, e.g. test_report)
  text        str, required, >=10 chars (OCR/plain text of the document)
  cert_id     str, optional
  date        str, optional, YYYY-MM-DD
  material    str, optional
  source      str, optional  (provenance, e.g. pilot-site-a)
"""
import csv, hashlib, json, random, re
from collections import Counter, defaultdict

REQUIRED = ("record_id", "project_id", "doc_type", "text")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

def _norm_text(t): return re.sub(r"\s+", " ", str(t).strip().lower())

def load_records(path):
    """Load .csv or .json (list of objects). Returns list of dicts."""
    path = str(path)
    if path.endswith(".csv"):
        with open(path, newline="", encoding="utf-8") as f:
            return [dict(r) for r in csv.DictReader(f)]
    if path.endswith(".json"):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            raise ValueError("JSON must be a list of record objects")
        return data
    raise ValueError("only .csv and .json are supported")

def validate_records(records):
    """Return (clean, errors). Errors are per-record dicts, never silent."""
    clean, errors, seen_ids = [], [], set()
    for i, r in enumerate(records):
        if not isinstance(r, dict):
            errors.append({"index": i, "error": "not an object"}); continue
        r = {k: (v.strip() if isinstance(v, str) else v) for k, v in r.items()}
        missing = [k for k in REQUIRED if not r.get(k)]
        if missing:
            errors.append({"index": i, "record_id": r.get("record_id"),
                           "error": f"missing required: {','.join(missing)}"}); continue
        if len(str(r["text"])) < 10:
            errors.append({"index": i, "record_id": r["record_id"], "error": "text too short"}); continue
        if r["record_id"] in seen_ids:
            errors.append({"index": i, "record_id": r["record_id"], "error": "duplicate record_id"}); continue
        if r.get("date") and not DATE_RE.match(str(r["date"])):
            errors.append({"index": i, "record_id": r["record_id"], "error": "date must be YYYY-MM-DD"}); continue
        seen_ids.add(r["record_id"]); clean.append(r)
    return clean, errors

def deduplicate(records):
    """Drop exact-text duplicates (normalized hash). Returns (kept, n_dropped)."""
    seen, kept = set(), []
    for r in records:
        h = hashlib.sha256(_norm_text(r["text"]).encode()).hexdigest()
        if h in seen: continue
        seen.add(h); kept.append(r)
    return kept, len(records) - len(kept)

def group_split(records, group_key="project_id", ratios=(0.7, 0.15, 0.15), seed=42):
    """Train/val/test split by group: a project/template never crosses sets.

    Groups are shuffled deterministically and assigned greedily to the split
    furthest below its target share. Returns dict with train/validation/test.
    """
    if abs(sum(ratios) - 1.0) > 1e-6: raise ValueError("ratios must sum to 1")
    groups = defaultdict(list)
    for r in records:
        groups[str(r.get(group_key) or r.get("template_id") or r["record_id"])].append(r)
    names = list(groups); random.Random(seed).shuffle(names)
    # largest groups first for balanced fills, shuffle breaks ties deterministically
    names.sort(key=lambda g: -len(groups[g]))
    total = len(records); targets = [ratios[i] * total for i in range(3)]
    splits = [[], [], []]
    for g in names:
        idx = max((i for i in range(3) if ratios[i] > 0), key=lambda i: (targets[i] - len(splits[i])) / max(targets[i], 1))
        splits[idx].extend(groups[g])
    return {"train": splits[0], "validation": splits[1], "test": splits[2]}

def assert_no_group_leakage(splits, group_key="project_id"):
    seen = {}
    for name, recs in splits.items():
        for r in recs:
            g = str(r.get(group_key) or r.get("template_id") or r["record_id"])
            if g in seen and seen[g] != name:
                raise AssertionError(f"group {g} leaks across {seen[g]} and {name}")
            seen[g] = name
    return True

def quality_report(records, errors=None, duplicates_dropped=0, splits=None):
    labels = Counter(r["doc_type"] for r in records)
    report = {
        "n_records": len(records),
        "n_projects": len({r["project_id"] for r in records}),
        "label_distribution": dict(sorted(labels.items())),
        "missing_optional": {k: sum(1 for r in records if not r.get(k))
                             for k in ("cert_id", "date", "material", "source")},
        "text_chars": {"min": min((len(r["text"]) for r in records), default=0),
                       "max": max((len(r["text"]) for r in records), default=0),
                       "mean": round(sum(len(r["text"]) for r in records) / max(len(records), 1), 1)},
        "validation_errors": len(errors or []),
        "duplicates_dropped": duplicates_dropped,
    }
    if splits:
        report["split_sizes"] = {k: len(v) for k, v in splits.items()}
        report["split_labels"] = {k: dict(sorted(Counter(r["doc_type"] for r in v).items()))
                                  for k, v in splits.items()}
        report["group_leakage"] = not assert_no_group_leakage(splits)
    return report

def ingest(path, seed=42):
    """Full pipeline: load -> validate -> dedupe -> group split -> report."""
    raw = load_records(path)
    clean, errors = validate_records(raw)
    clean, dropped = deduplicate(clean)
    splits = group_split(clean, seed=seed)
    return splits, quality_report(clean, errors, dropped, splits), errors
