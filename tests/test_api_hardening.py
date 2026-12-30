import copy, json, os, sys, threading, unittest, urllib.request, urllib.error
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "api"))
import mes_qa_trace as m
import server


class TestRuleVersioning(unittest.TestCase):
    def test_rules_config_loads_with_versions(self):
        version, rules = m.load_rules()
        self.assertEqual(version, "1.0.0")
        self.assertEqual(set(rules), set(m.DEFECT_TYPES))
        for rule in rules.values():
            self.assertTrue(rule["rule_id"].startswith("MESQA-"))
            self.assertEqual(rule["version"], "1.0.0")
            self.assertEqual(rule["effective_from"], "2026-12-30")

    def test_exceptions_carry_rule_version(self):
        dataset, _ = m.generate()
        exc = m.detect(dataset)
        self.assertTrue(exc)
        for e in exc:
            self.assertTrue(e["rule_id"].startswith("MESQA-"))
            self.assertEqual(e["rule_version"], "1.0.0")
            self.assertEqual(e["ruleset_version"], "1.0.0")

    def test_disabled_rule_suppresses_only_that_type(self):
        dataset, _ = m.generate()
        _, rules = m.load_rules()
        rules = copy.deepcopy(rules)
        rules["missing_diary"]["enabled"] = False
        exc = m.detect(dataset, rules=rules, ruleset_version="test")
        self.assertNotIn("missing_diary", {e["defect_type"] for e in exc})
        self.assertEqual(len(exc), 27)  # 30 seeded - 3 diary


class TestIdempotentSync(unittest.TestCase):
    def setUp(self):
        server._seen.clear()
        self.rec = {"client_uuid": "u-replay-1", "type": "photo", "sha256": "a" * 64}

    def test_replay_is_duplicate_not_reaccepted(self):
        first = server.process_batch([dict(self.rec)])[0]
        second = server.process_batch([dict(self.rec)])[0]
        self.assertEqual(first["status"], "accepted")
        self.assertEqual(second["status"], "duplicate")
        self.assertTrue(second["idempotent_replay"])

    def test_uuid_reuse_with_different_content_conflicts(self):
        server.process_batch([dict(self.rec)])
        clash = dict(self.rec, sha256="b" * 64)
        ack = server.process_batch([clash])[0]
        self.assertEqual(ack["status"], "rejected")
        self.assertEqual(ack["error"]["code"], "idempotency_conflict")

    def test_duplicate_within_one_batch(self):
        acks = server.process_batch([dict(self.rec), dict(self.rec)])
        self.assertEqual([a["status"] for a in acks], ["accepted", "duplicate"])


class TestStructuredErrors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.H)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _get(self, path):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_404_is_structured(self):
        code, body = self._get("/nope")
        self.assertEqual(code, 404)
        self.assertEqual(body["error"]["code"], "not_found")
        self.assertIn("message", body["error"])

    def test_invalid_json_is_structured(self):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/sync/batch", data=b"{not json",
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            urllib.request.urlopen(req, timeout=5)
            self.fail("expected HTTPError")
        except urllib.error.HTTPError as e:
            body = json.loads(e.read())
            self.assertEqual(e.code, 400)
            self.assertEqual(body["error"]["code"], "invalid_json")


if __name__ == "__main__":
    unittest.main()
