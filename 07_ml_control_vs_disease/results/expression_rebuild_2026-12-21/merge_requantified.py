"""Replace SRR14762244/SRR14762251 (STAR index built with transcript ids as gene_id) by UMI counts
re-derived from their BAMs with GENCODE v43 gene assignment; report validation on paired runs."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
O=Path(__file__).parent; T=Path(sys.argv[1]); A=Path(sys.argv[2])
M=pd.read_csv(O/"pseudobulk_umi_counts.tsv",sep="\t"); R=[c for c in M if c.startswith("SRR")]
def rd(i): 
    d=pd.read_csv(T/f"own{i}.tsv",sep="\t",names=["g","n"]); d.g=d.g.str.replace(r"\.\d+$","",regex=True); return d.groupby("g").n.sum()
lg=lambda x: np.log1p(x/x.sum()*1e6)
cc=lambda a,b: round(float(np.corrcoef(lg(a),lg(b))[0,1]),4)
M=M.set_index("gene_id"); ids=M.index
own={i:rd(i).reindex(ids).fillna(0) for i in (44,45,51,52)}
for i in (45,52): print("method check SRR147622%d: recount vs STARsolo r=%s, UMI %d vs %d"%(i,cc(own[i],M[f"SRR147622{i}"]),own[i].sum(),M[f"SRR147622{i}"].sum()))
for a,b in ((44,45),(51,52)): print(f"SRR147622{a} repaired vs its pair: recount r={cc(own[a],own[b])}, vs pair STARsolo r={cc(own[a],M[f'SRR147622{b}'])}, UMI {own[a].sum():.0f}")
for i in (44,51): M[f"SRR147622{i}"]=own[i]
M=M[M[R].sum(axis=1)>0].reset_index(); M.to_csv(O/"pseudobulk_umi_counts_repaired.tsv",sep="\t",index=False)
L=lg(M[R]); L=np.log1p(M[R]/M[R].sum()*1e6); M[["gene_id","gene_name"]].join(L).to_csv(O/"expression_log1p_cpm_repaired.tsv",sep="\t",index=False)
print("genes with UMI",len(M)); print(L.corr().round(3).to_string())
# burden vs true expression, per common gene name (was 17,235 genes, median |rho| 0.280, 47.1%)
c=pd.read_csv(A/"feature_set_comparison/combined_gatk_variant_plus_expression_matrix.tsv",sep="\t"); v=c[c.gene_id.str.startswith("gatk_variant__")]
V=v.groupby("gene_name")[R].sum(); E=L.assign(n=M.gene_name.values).groupby("n")[R].sum(); g=V.index.intersection(E.index)
a=V.loc[g].rank(axis=1); b=E.loc[g].rank(axis=1); k=(V.loc[g].nunique(axis=1)>1)&(E.loc[g].nunique(axis=1)>1); a,b=a[k],b[k]
a=a.sub(a.mean(axis=1),axis=0); b=b.sub(b.mean(axis=1),axis=0); r=(a*b).sum(axis=1)/np.sqrt((a**2).sum(axis=1)*(b**2).sum(axis=1))
print("burden~expression: genes",len(r),"median|rho|",round(r.abs().median(),3),"median rho",round(r.median(),3),"share>=0.3",round((r.abs()>=.3).mean()*100,1))
