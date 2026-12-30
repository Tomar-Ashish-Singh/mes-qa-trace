import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "ml"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "api"))
from dataset import extract_fields, TYPES
from model import TfidfSoftmax, RankingModel, ranking_features
from server import validate_record

class TestRegression(unittest.TestCase):
    def test_sha256_must_be_64_hex(self):
        self.assertTrue(validate_record({"client_uuid":"u","type":"photo","sha256":"abcdef123456"}))
        self.assertTrue(validate_record({"client_uuid":"u","type":"photo","sha256":"z"*64}))
        self.assertEqual(validate_record({"client_uuid":"u","type":"photo","sha256":"a"*64}), [])
    def test_client_uuid_type_and_length(self):
        self.assertTrue(validate_record({"client_uuid":123,"type":"photo","sha256":"a"*64}))
        self.assertTrue(validate_record({"client_uuid":"x"*129,"type":"photo","sha256":"a"*64}))
    def test_extract_rejects_invalid_date(self):
        self.assertIsNone(extract_fields("CERT-1 cement 2026-99-99")["date"])
        self.assertEqual(extract_fields(None)["cert_id"], None)
    def test_ranking_features_clipped(self):
        X = ranking_features([{"severity":999,"age_days":-5,"quantity_ratio":99,"value_lakh":-1}])
        self.assertTrue(all(0 <= float(v) <= 1 for v in X[0]))
    def test_unfitted_models_raise(self):
        with self.assertRaises(RuntimeError): TfidfSoftmax(TYPES).predict(["x"])
        with self.assertRaises(RuntimeError): RankingModel().predict(ranking_features([{}]))
if __name__ == "__main__": unittest.main()
