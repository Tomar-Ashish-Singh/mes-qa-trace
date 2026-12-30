"""TF-IDF + softmax classifier (numpy) and exception ranking logistic model.
Torch path used in train.py when available (Colab T4/CUDA)."""
import re, math
import numpy as np
def tokenize(t): return re.findall(r"[a-z]+",t.lower())
class TfidfSoftmax:
    def __init__(self,labels,max_features=8000,min_df=2):
        self.labels=labels; self.vocab={}; self.idf=None; self.W=None; self.b=None
        self.max_features=max_features; self.min_df=min_df
    def _tfidf(self,docs,fit=False):
        toks=[tokenize(d) for d in docs]
        if fit:
            vocab={}
            for ts in toks:
                for w in set(ts): vocab[w]=vocab.get(w,0)+1
            vocab={w:c for w,c in vocab.items() if c>=self.min_df}
            if len(vocab)>self.max_features:
                vocab=dict(sorted(vocab.items(),key=lambda kv:-kv[1])[:self.max_features])
            self.vocab={w:i for i,w in enumerate(sorted(vocab))}
            df=np.zeros(len(self.vocab))
            for w,c in vocab.items(): df[self.vocab[w]]=c
            self.idf=np.log((len(docs)+1)/(df+1))+1
        X=np.zeros((len(docs),len(self.vocab)),dtype=np.float32)
        for i,ts in enumerate(toks):
            for w in ts:
                if w in self.vocab: X[i,self.vocab[w]]+=1
            if ts: X[i]/=len(ts)
        X*=self.idf
        n=np.linalg.norm(X,axis=1,keepdims=True); return X/np.maximum(n,1e-9)
    def fit(self,docs,y,epochs=60,lr=0.5,val_docs=None,val_y=None,patience=8):
        X=self._tfidf(docs,fit=True); Y=np.zeros((len(y),len(self.labels)),dtype=np.float32)
        for i,l in enumerate(y): Y[i,self.labels.index(l)]=1
        self.W=np.zeros((X.shape[1],len(self.labels)),dtype=np.float32); self.b=np.zeros(len(self.labels),dtype=np.float32)
        Xv=self._tfidf(val_docs) if val_docs else None
        best=( -1,None,None,0); bad=0; self.history=[]
        mW=np.zeros_like(self.W); vW=np.zeros_like(self.W); mb=np.zeros_like(self.b); vb=np.zeros_like(self.b)
        adam_lr=0.05 if lr==0.5 else lr
        for ep in range(epochs):
            P=self._softmax(X@self.W+self.b); G=(P-Y)/len(y)
            gW=X.T@G+1e-4*self.W; gb=G.sum(0)
            mW=0.9*mW+0.1*gW; vW=0.999*vW+0.001*gW*gW
            mb=0.9*mb+0.1*gb; vb=0.999*vb+0.001*gb*gb
            t=ep+1
            self.W-=adam_lr*(mW/(1-0.9**t))/(np.sqrt(vW/(1-0.999**t))+1e-8)
            self.b-=adam_lr*(mb/(1-0.9**t))/(np.sqrt(vb/(1-0.999**t))+1e-8)
            if Xv is not None:
                Pv=self._softmax(Xv@self.W+self.b)
                acc=float((Pv.argmax(1)==np.array([self.labels.index(l) for l in val_y])).mean())
                self.history.append({"epoch":ep+1,"val_accuracy":round(acc,4)})
                if acc>best[0]: best=(acc,self.W.copy(),self.b.copy(),ep+1); bad=0
                else:
                    bad+=1
                    if bad>=patience: break
        self.best_epoch=best[3] if Xv is not None else epochs
        if Xv is not None and best[1] is not None: self.W,self.b=best[1],best[2]
        return self
    @staticmethod
    def _softmax(z): z=z-z.max(1,keepdims=True); e=np.exp(z); return e/e.sum(1,keepdims=True)
    def predict(self,docs):
        if self.W is None: raise RuntimeError("model not fitted")
        P=self._softmax(self._tfidf(docs)@self.W+self.b)
        return [self.labels[i] for i in P.argmax(1)], P.max(1)
def _clip(v,lo,hi):
    try: v=float(v)
    except (TypeError,ValueError): v=lo
    return max(lo,min(hi,v))
def ranking_features(exceptions):
    return np.array([[_clip(e.get("severity",5),0,10)/10, _clip(e.get("age_days",0),0,90)/90,
                      _clip(e.get("quantity_ratio",1),0,2)/2, _clip(e.get("value_lakh",0),0,50)/50] for e in exceptions],dtype=np.float32)
class RankingModel:
    """Logistic regression: P(exception confirmed important)."""
    def fit(self,X,y,epochs=200,lr=0.3):
        self.w=np.zeros(X.shape[1],dtype=np.float32); self.b=0.0; y=np.array(y,dtype=np.float32)
        for _ in range(epochs):
            p=1/(1+np.exp(-np.clip(X@self.w+self.b,-30,30))); g=(p-y)/len(y)
            self.w-=lr*(X.T@g+1e-4*self.w); self.b-=lr*g.sum()
        return self
    def predict(self,X):
        if not hasattr(self,"w"): raise RuntimeError("model not fitted")
        z=np.clip(X@self.w+self.b,-30,30); return 1/(1+np.exp(-z))
def metrics(y_true,y_pred,labels):
    acc=sum(a==b for a,b in zip(y_true,y_pred))/max(len(y_true),1); per={}
    for l in labels:
        tp=sum(a==l and b==l for a,b in zip(y_true,y_pred)); fp=sum(a!=l and b==l for a,b in zip(y_true,y_pred)); fn=sum(a==l and b!=l for a,b in zip(y_true,y_pred))
        per[l]={"precision":round(tp/max(tp+fp,1),4),"recall":round(tp/max(tp+fn,1),4)}
    for l in per:
        pr,rc=per[l]["precision"],per[l]["recall"]
        per[l]["f1"]=round(2*pr*rc/max(pr+rc,1e-9),4)
    macro=round(sum(v["f1"] for v in per.values())/max(len(per),1),4)
    conf={a:{b:sum(x==a and y==b for x,y in zip(y_true,y_pred)) for b in labels} for a in labels}
    return {"accuracy":round(acc,4),"macro_f1":macro,"per_class":per,"confusion":conf,"n":len(y_true)}
