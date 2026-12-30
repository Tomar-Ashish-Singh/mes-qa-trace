import json, os, sys, unittest
ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "api"))
from server import validate_record
class TestV2(unittest.TestCase):
    def test_graphs_exist(self):
        for f in ["defect-detection-by-type.png","precision-recall.png","colab-t4-ml-metrics.png",
                  "ranking-accuracy.png","architecture.png","workflow.png"]:
            p = os.path.join(ROOT, "docs/assets", f)
            self.assertTrue(os.path.exists(p) and os.path.getsize(p) > 5000, f)
    def test_hardening_files(self):
        for f in ["docker-compose.yml",".env.example","Makefile","pyproject.toml",
                  ".pre-commit-config.yaml","SECURITY.md","CODE_OF_CONDUCT.md","CHANGELOG.md",
                  "docs/INSTALL.md","docs/API.md","docs/DEPLOYMENT.md","docs/MODEL_CARD.md",
                  "docs/DATA_CARD.md","docs/BENCHMARKS.md","benchmarks/run_benchmark.py"]:
            self.assertTrue(os.path.exists(os.path.join(ROOT, f)), f)
    def test_validation_rejects(self):
        self.assertTrue(validate_record("nope"))
        self.assertTrue(validate_record({"client_uuid":"u","type":"bogus","sha256":"a"*64}))
        self.assertTrue(validate_record({"client_uuid":"u","type":"photo","sha256":"x"}))
        self.assertEqual(validate_record({"client_uuid":"u","type":"photo","sha256":"a"*64}), [])
    def test_metrics_json(self):
        m = json.load(open(os.path.join(ROOT, "results/metrics.json")))
        self.assertEqual(m["detections"], 30); self.assertEqual(m["false_positives"], 0)
    def test_no_secrets_markers(self):
        self.assertIn("change-me", open(os.path.join(ROOT, ".env.example")).read())
        compose = open(os.path.join(ROOT, "docker-compose.yml")).read()
        self.assertNotIn(":-change-me", compose)  # passwords required, no defaults
if __name__ == "__main__":
    unittest.main()
