#!/usr/bin/env python3
"""Benchmark: time the demo pipeline and record metrics."""
import json, os, platform, subprocess, sys, time
ROOT = os.path.join(os.path.dirname(__file__), "..")
def main():
    t0 = time.perf_counter()
    subprocess.run([sys.executable, os.path.join(ROOT, "src/mes_qa_trace.py"), "run"],
                   check=True, capture_output=True, text=True)
    dt = time.perf_counter() - t0
    metrics = json.load(open(os.path.join(ROOT, "results/metrics.json")))
    out = {"demo_seconds": round(dt, 3), "python": platform.python_version(),
           "platform": platform.platform(),
           "precision": metrics["precision"], "recall": metrics["recall"],
           "detections": metrics["detections"], "false_positives": metrics["false_positives"],
           "note": "Synthetic seeded-defect benchmark; pipeline proof only."}
    p = os.path.join(ROOT, "results/benchmark.json")
    json.dump(out, open(p, "w"), indent=2)
    print(json.dumps(out, indent=2))
if __name__ == "__main__":
    main()
