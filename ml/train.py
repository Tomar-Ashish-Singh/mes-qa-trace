#!/usr/bin/env python3
"""Train MES-QA TRACE ML baselines. Colab T4: uses torch+CUDA if available.
Local/CPU: numpy fallback. Usage: python3 ml/train.py --device auto --n 1200"""
import argparse, json, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dataset import generate, extract_fields, TYPES
from model import TfidfSoftmax, RankingModel, ranking_features, metrics
import numpy as np

def torch_train(docs, labels, device, epochs=60):
    import torch, torch.nn as nn
    from model import tokenize
    n=len(docs); tr,va=int(n*0.7),int(n*0.85)
    vocab={}
    for d in docs[:tr]:  # train split only: no val/test leakage into vocab
        for w in set(tokenize(d["text"])): vocab[w]=vocab.get(w,0)+1
    vocab={w:i for i,w in enumerate(sorted(vocab))}
    X=np.zeros((len(docs),len(vocab)),dtype=np.float32)
    for i,d in enumerate(docs):
        for w in tokenize(d["text"]):
            if w in vocab: X[i,vocab[w]]+=1
    y=np.array([labels.index(d["label"]) for d in docs])
    xt=torch.tensor(X[:tr]).to(device); yt=torch.tensor(y[:tr]).to(device)
    xv=torch.tensor(X[tr:va]).to(device); yv=y[tr:va]
    xte=torch.tensor(X[va:]).to(device)
    net=nn.Linear(len(vocab),len(labels)).to(device)
    opt=torch.optim.AdamW(net.parameters(),lr=0.01,weight_decay=1e-4)
    best=(-1,None,0); bad=0
    for ep in range(epochs):
        net.train(); opt.zero_grad()
        loss=nn.CrossEntropyLoss()(net(xt),yt); loss.backward(); opt.step()
        net.eval()
        with torch.no_grad(): vacc=float((net(xv).argmax(1).cpu().numpy()==yv).mean())
        if vacc>best[0]: best=(vacc,{k:v.detach().clone() for k,v in net.state_dict().items()},ep+1); bad=0
        else:
            bad+=1
            if bad>=8: break
    if best[1] is not None: net.load_state_dict(best[1])
    net.eval()
    with torch.no_grad(): pred=net(xte).argmax(1).cpu().numpy()  # test touched once
    return [labels[i] for i in pred], {"backend":"torch","device":str(device),
            "cuda":bool(torch.cuda.is_available()),"final_loss":round(loss.item(),4),
            "best_epoch_by_validation":best[2],"validation_accuracy":round(best[0],4),
            "vocab":len(vocab)}, net, vocab

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--device",default="auto",choices=["auto","cuda","cpu"])
    ap.add_argument("--n",type=int,default=1200); ap.add_argument("--out",default="models")
    a=ap.parse_args()
    if a.n<60: ap.error("--n must be >= 60")
    os.makedirs(a.out,exist_ok=True)
    docs=generate(a.n); _tr,_va=int(len(docs)*0.7),int(len(docs)*0.85); train,val,test=docs[:_tr],docs[_tr:_va],docs[_va:]
    info={"backend":"numpy","device":"cpu","cuda":False}
    pred=None
    if a.device in ("auto","cuda"):
        try:
            import torch
            dev="cuda" if torch.cuda.is_available() else "cpu"
            if a.device=="cuda" and dev=="cpu": print("CUDA requested but unavailable; CPU fallback")
            pred,info,net,vocab=torch_train(docs,TYPES,dev)
            import torch as t; t.save({"state_dict":net.state_dict(),"vocab":vocab,"labels":TYPES},
                                        os.path.join(a.out,"doc_classifier.pt"))
        except ImportError:
            print("torch not installed; numpy fallback (Colab: pip install torch)")
    if pred is None:
        m=TfidfSoftmax(TYPES).fit([d["text"] for d in train],[d["label"] for d in train],
            val_docs=[d["text"] for d in val],val_y=[d["label"] for d in val])
        info["best_epoch_by_validation"]=m.best_epoch
        pred,conf=m.predict([d["text"] for d in test])
        np.savez(os.path.join(a.out,"doc_classifier.npz"),W=m.W,b=m.b,idf=m.idf,
                 vocab=np.array(sorted(m.vocab)),labels=np.array(TYPES))
        info["mean_confidence"]=round(float(conf.mean()),4)
    doc_metrics=metrics([d["label"] for d in test],pred,TYPES)
    # field extraction accuracy
    fe=[extract_fields(d["text"]) for d in test]
    field_acc={k:round(sum(f[k]==d[k] for f,d in zip(fe,test) if d[k])/max(sum(d[k] is not None for d in test),1),4)
               for k in ("cert_id","date","material")}
    # ranking model on synthetic exceptions
    rng=random.Random(7); exc=[]; y=[]
    for i in range(600):
        sev=rng.randint(3,10); age=rng.randint(0,90); qr=rng.uniform(0.5,2); value=rng.uniform(0,50)
        exc.append({"severity":sev,"age_days":age,"quantity_ratio":qr,"value_lakh":value})
        y.append(1 if sev*0.5+age*0.03+value*0.04+rng.gauss(0,2)>6 else 0)
    X=ranking_features(exc); rm=RankingModel().fit(X[:480],y[:480]); p=rm.predict(X[480:])
    rank_acc=round(float(((p>0.5).astype(int)==np.array(y[480:])).mean()),4)
    np.savez(os.path.join(a.out,"ranking_model.npz"),w=rm.w,b=np.array([rm.b]))
    out={"info":info,"doc_classifier":doc_metrics,"field_extraction_accuracy":field_acc,
         "ranking_accuracy":rank_acc,"n_train":len(train),"n_validation":len(val),"n_test":len(test),
         "note":"Synthetic data; proves pipeline, not real-world performance."}
    json.dump(out,open(os.path.join(a.out,"training_metrics.json"),"w"),indent=2)
    print(json.dumps(out,indent=2))
if __name__=="__main__": main()
