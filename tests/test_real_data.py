import os,sys,unittest
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','ml'))
from real_data import validate_records,deduplicate,group_split,assert_no_group_leakage,ingest,quality_report
def rec(i,p=None,t='test_report',text=None):
    return {"record_id":f"R{i}","project_id":p or f"P{i//5}","doc_type":t,
            "text":text or f"material test report number {i} cement strength pass laboratory"}
class TestRealData(unittest.TestCase):
    def test_validation_errors_not_silent(self):
        clean,err=validate_records([rec(1),{"record_id":"X"},rec(1),dict(rec(2),date="31-12-2026")])
        self.assertEqual(len(clean),1);self.assertEqual(len(err),3)
    def test_dedupe(self):
        kept,dropped=deduplicate([rec(1),rec(2,text=rec(1)["text"]),rec(3)])
        self.assertEqual((len(kept),dropped),(2,1))
    def test_group_split_no_leakage(self):
        splits=group_split([rec(i) for i in range(100)])
        self.assertTrue(assert_no_group_leakage(splits))
        self.assertEqual(sum(len(v) for v in splits.values()),100)
        self.assertTrue(all(len(v)>0 for v in splits.values()))
    def test_zero_ratio_split_empty(self):
        splits=group_split([rec(i) for i in range(50)],ratios=(0.85,0.15,0.0))
        self.assertEqual(len(splits["test"]),0)
    def test_ingest_sample_csv(self):
        path=os.path.join(os.path.dirname(__file__),'..','data','sample_evidence.csv')
        splits,report,errors=ingest(path)
        self.assertEqual(report["n_records"],60);self.assertFalse(report["group_leakage"])
    def test_quality_report(self):
        r=quality_report([rec(i) for i in range(10)])
        self.assertEqual(r["n_projects"],2)
if __name__=="__main__":unittest.main()
