"""Rebuild run-level pseudobulk expression from STARsolo filtered matrices (UMI counts summed over called cells)."""
import sys,json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
R=Path("V:/! ! ! PAD/starsolo"); O=Path(__file__).parent
RUNS=[f"SRR147622{i}" for i in (38,39,40,41,42,43,44,45,46,47,48,50,51,52)]
def one(s):
    d=R/s/"Solo.out/Gene/filtered"
    feat=pd.read_csv(d/"features.tsv",sep="\t",header=None,dtype=str)
    skip=0
    with open(d/"matrix.mtx") as f:
        for l in f:
            skip+=1
            if l[0]!="%": hdr=[int(x) for x in l.split()]; break
    m=pd.read_csv(d/"matrix.mtx",sep=" ",header=None,skiprows=skip,dtype={0:np.int32,1:np.int32,2:np.float64},engine="c")
    c=np.bincount(m[0].to_numpy()-1,weights=m[2].to_numpy(),minlength=len(feat))
    q=dict(run=s,header=hdr,rows_read=len(m),complete=hdr[2]==len(m),n_features=len(feat),n_cells=int(m[1].nunique()),umi=float(c.sum()),first_id=feat.iloc[0,0])
    ids=feat[0].str.replace(r"\.\d+$","",regex=True)
    return s,pd.DataFrame({"gene_id":ids,"gene_name":feat[1],s:c}).groupby(["gene_id","gene_name"],as_index=False)[s].sum(),q
if __name__=="__main__":
    with ProcessPoolExecutor(5) as p: res=list(p.map(one,RUNS))
    for _,_,q in res: print(q)
    json.dump([q for *_,q in res],open(O/"build_qc.json","w"),indent=1)
    M=None
    for s,d,_ in res: M=d if M is None else M.merge(d,on=["gene_id","gene_name"],how="outer")
    M=M.fillna(0); M=M[M[RUNS].sum(axis=1)>0]; M.to_csv(O/"pseudobulk_umi_counts.tsv",sep="\t",index=False)
    L=np.log1p(M[RUNS]/M[RUNS].sum()*1e6); print("genes",len(M)); print(L.corr().round(3).to_string())
    X=M[["gene_id","gene_name"]].join(L); X.to_csv(O/"expression_log1p_cpm.tsv",sep="\t",index=False)
