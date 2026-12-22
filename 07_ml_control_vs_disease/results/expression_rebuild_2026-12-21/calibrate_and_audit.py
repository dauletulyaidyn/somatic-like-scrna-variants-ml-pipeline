"""Remove the counting-method offset of the two re-derived runs with their technical pair:
count(run) = recount(run) * STARsolo(pair)/recount(pair) per gene; genes absent from the pair recount take STARsolo(pair) scaled to depth.
Then build the combined matrix and repeat the burden~expression audit (14 and 12 runs)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
O=Path(__file__).parent; T=Path(sys.argv[1]); A=Path(sys.argv[2])
M=pd.read_csv(O/"pseudobulk_umi_counts.tsv",sep="\t").set_index("gene_id"); R=[c for c in M if c.startswith("SRR")]
def rd(i):
    d=pd.read_csv(T/f"own{i}.tsv",sep="\t",names=["g","n"]); d.g=d.g.str.replace(r"\.\d+$","",regex=True); return d.groupby("g").n.sum().reindex(M.index).fillna(0)
for a,b in ((44,45),(51,52)):
    x,p,s=rd(a),rd(b),M[f"SRR147622{b}"]
    M[f"SRR147622{a}"]=np.where(p>=5,x*s/p.where(p>0),s*x.sum()/p.sum())
M=M[M[R].sum(axis=1)>0].reset_index(); L=np.log1p(M[R]/M[R].sum()*1e6)
print("genes",len(M),"r pair44",L["SRR14762244"].corr(L["SRR14762245"]),"r pair51",L["SRR14762251"].corr(L["SRR14762252"]))
X=M[["gene_id","gene_name"]].join(L); X.to_csv(O/"expression_log1p_cpm_calibrated.tsv",sep="\t",index=False)
c=pd.read_csv(A/"feature_set_comparison/combined_gatk_variant_plus_expression_matrix.tsv",sep="\t"); v=c[c.gene_id.str.startswith("gatk_variant__")].copy()
print("old expression features",int(c.gene_id.str.startswith("expression__").sum()),"| VAR",len(v),"| new combined",len(v)+len(X)); print(v.iloc[:2,:3].to_string())
Y=X.copy(); Y.gene_id="expression__"+Y.gene_id; pd.concat([v,Y])[["gene_id","gene_name"]+R].to_csv(O/"combined_matrix_calibrated.tsv",sep="\t",index=False)
v["n"]=v.gene_name.str.replace(r"^gatk_variant(__|:|_)","",regex=True).str.strip(); base=v.gene_id.str.replace("gatk_variant__","").str.replace(r"\.\d+$","",regex=True)
byid=base.str.startswith("ENSG").mean()>.5; v["n"]=base if byid else v.n; X["n"]=X.gene_id if byid else X.gene_name
for tag,RR in (("14",R),("12",[r for r in R if r[-2:] not in("44","51")])):
    V=v.groupby("n")[RR].sum(); E=X.groupby("n")[RR].sum(); g=V.index.intersection(E.index); V,E=V.loc[g],E.loc[g]
    k=(V.nunique(axis=1)>1)&(E.nunique(axis=1)>1); a,b=V[k].rank(axis=1),E[k].rank(axis=1); a=a.sub(a.mean(axis=1),axis=0); b=b.sub(b.mean(axis=1),axis=0)
    r=(a*b).sum(axis=1)/np.sqrt((a**2).sum(axis=1)*(b**2).sum(axis=1))
    print(tag,"runs burden~expression: genes",len(r),"median|rho| %.3f median rho %.3f share>=0.3 %.1f%%"%(r.abs().median(),r.median(),(r.abs()>=.3).mean()*100))
