import os,sys,unittest,json
sys.path.insert(0,os.path.join(os.path.dirname(__file__),"..","ml"))
sys.path.insert(0,os.path.join(os.path.dirname(__file__),"..","api"))
from dataset import generate,extract_fields,TYPES
from model import TfidfSoftmax,RankingModel,ranking_features,metrics
from server import validate_record
class TestML(unittest.TestCase):
    def test_dataset(self):
        d=generate(120); self.assertEqual(len(d),120); self.assertTrue(all(x["label"] in TYPES for x in d))
    def test_extract(self):
        f=extract_fields("test CERT-1234 cement 2026-01-02"); self.assertEqual(f["cert_id"],"CERT-1234"); self.assertEqual(f["material"],"cement")
    def test_classifier(self):
        d=generate(600); m=TfidfSoftmax(TYPES).fit([x["text"] for x in d[:480]],[x["label"] for x in d[:480]])
        p,c=m.predict([x["text"] for x in d[480:]]); self.assertGreater(metrics([x["label"] for x in d[480:]],p,TYPES)["accuracy"],0.8)
    def test_ranking(self):
        import numpy as np; X=ranking_features([{"severity":9,"age_days":80,"quantity_ratio":2,"value_lakh":40}]*20+[{"severity":3,"age_days":1,"quantity_ratio":0.5,"value_lakh":0}]*20)
        y=[1]*20+[0]*20; p=RankingModel().fit(X,y).predict(X); self.assertGreater(float(((p>0.5).astype(int)==np.array(y)).mean()),0.9)
    def test_validation(self):
        self.assertTrue(validate_record({})); self.assertEqual(validate_record({"client_uuid":"u","type":"photo","sha256":"a"*64}),[])
    def test_notebook_valid(self):
        p=os.path.join(os.path.dirname(__file__),"..","notebooks","MES_QA_TRACE_Colab_T4.ipynb")
        nb=json.load(open(p)); self.assertGreater(len(nb["cells"]),3)
if __name__=="__main__": unittest.main()
