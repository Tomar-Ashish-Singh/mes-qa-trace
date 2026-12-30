import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import mes_qa_trace as m


class TestMesQaTrace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dataset, cls.gt = m.generate()
        cls.exceptions = m.detect(cls.dataset)
        cls.metrics = m.evaluate(cls.dataset, cls.gt, cls.exceptions)

    def test_dataset_shape(self):
        self.assertEqual(len(self.dataset["projects"]), 3)
        self.assertEqual(len(self.dataset["boq_items"]), 50)
        self.assertEqual(len(self.dataset["records"]), 200)
        self.assertEqual(len(self.gt), 30)

    def test_three_defects_per_type(self):
        from collections import Counter
        counts = Counter(g["defect_type"] for g in self.gt)
        self.assertEqual(set(counts), set(m.DEFECT_TYPES))
        self.assertTrue(all(v == 3 for v in counts.values()))

    def test_detection_quality(self):
        self.assertGreaterEqual(self.metrics["recall"], 0.9)
        self.assertGreaterEqual(self.metrics["precision"], 0.9)

    def test_no_false_positives_on_near_miss_boundaries(self):
        # Quantity == contract, calibration expiry day after test, and
        # test on acceptance day are clean boundary cases.
        flagged = {(e["record_id"], e["defect_type"]) for e in self.exceptions}
        gt = {(g["record_id"], g["defect_type"]) for g in self.gt}
        self.assertEqual(flagged - gt, set())

    def test_hash_chain_and_tamper(self):
        self.assertEqual(m.verify_hash_chain(self.dataset["records"]), [])
        tampered = copy.deepcopy(self.dataset["records"])
        victim = sorted(tampered, key=lambda r: r["record_id"])[5]
        victim["injected"] = True
        self.assertIn(victim["record_id"], m.verify_hash_chain(tampered))

    def test_repeatability(self):
        self.assertEqual(m.detect(self.dataset), m.detect(self.dataset))
        self.assertTrue(self.metrics["repeatability"]["identical_output_hash"])

    def test_ranked_exceptions(self):
        severities = [e["severity"] for e in self.exceptions]
        self.assertEqual(severities, sorted(severities, reverse=True))

    def test_audit_pack_and_dashboard(self):
        pack = m.audit_pack(self.dataset, self.exceptions, self.metrics)
        self.assertEqual(len(pack["boq_coverage"]), 50)
        html = m.dashboard_html(self.dataset, self.exceptions, self.metrics)
        self.assertIn("MES-QA TRACE", html)
        self.assertIn("synthetic", html.lower())

    def test_deterministic_generation(self):
        d2, gt2 = m.generate()
        self.assertEqual(
            [(g["record_id"], g["defect_type"]) for g in self.gt],
            [(g["record_id"], g["defect_type"]) for g in gt2])


if __name__ == "__main__":
    unittest.main()
