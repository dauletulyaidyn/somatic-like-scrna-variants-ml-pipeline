#!/usr/bin/env python3
"""VAR / EXP / COMBINED on the rebuilt (true UMI) expression matrix.

Same six model templates, folds and 0.5 threshold as the published benchmark.
Designs: SRR-CV (stratified 4-fold x 5 repeats, run level), GSM-LOGO global loci,
GSM-LOGO training-only loci, person-LOGO training-only loci; exact null over all
35 labelings for the three grouped designs. `--runs 14` keeps the two runs whose
STARsolo quantification is defective, `--runs 12` (primary) drops them.
"""
import argparse, itertools, sys, warnings
from pathlib import Path
import numpy as np, pandas as pd
from joblib import Parallel, delayed
from scipy import sparse
from sklearn.base import clone
from sklearn.metrics import balanced_accuracy_score as ba
from sklearn.model_selection import StratifiedKFold
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from run_combined_three_design_benchmark import model_templates
from light_03_exact_null import build_training_only, enc, SAME_PERSON
warnings.filterwarnings("ignore")
BAD = {"SRR14762244", "SRR14762251"}
ap = argparse.ArgumentParser()
for k in ("--cache-dir", "--analysis-dir", "--outdir"): ap.add_argument(k, type=Path, required=True)
ap.add_argument("--runs", type=int, default=12); ap.add_argument("--jobs", type=int, default=9)
ap.add_argument("--models", default="all"); ap.add_argument("--matrix", default="expression_log1p_cpm_repaired.tsv")
a = ap.parse_args()
meta = pd.read_csv(a.analysis_dir / "metadata.cleaned.tsv", sep="\t")
allruns = meta.sample_id.tolist()
use = np.array([i for i, s in enumerate(allruns) if a.runs == 14 or s not in BAD])
gsm = meta.gsm.to_numpy()[use]; person = np.array([SAME_PERSON.get(g, g) for g in gsm])
y0 = (meta.condition.to_numpy()[use] == "wound").astype(int)
obs = "|".join(sorted(set(gsm[y0 == 1])))
E = pd.read_csv(a.outdir / a.matrix, sep="\t")[allruns].T.to_numpy(np.float32)[use]
comb = pd.read_csv(a.analysis_dir / "feature_set_comparison/combined_gatk_variant_plus_expression_matrix.tsv", sep="\t")
G = comb[comb.gene_id.str.startswith("gatk_variant__")][allruns].T.to_numpy(np.float32)[use]
# training-only loci: mutation calls of all runs are valid, defect concerns only expression counts
caches = [dict(np.load(a.cache_dir / f"{s}.npz")) for s in allruns]
union = np.unique(np.concatenate([c["key"] for c in caches]))
vg = pd.read_csv(a.analysis_dir / "variant_to_gene/variant_gene_long.tsv", sep="\t", usecols=["chrom", "pos", "ref", "alt", "gene_id"]).drop_duplicates()
ui = np.searchsorted(union, np.array([enc(*r) for r in vg[["chrom", "pos", "ref", "alt"]].itertuples(index=False)], dtype=np.int64))
genes, gi = np.unique(vg.gene_id.to_numpy(), return_inverse=True)
L = sparse.csr_matrix((np.ones(len(ui), np.float32), (ui, gi)), shape=(len(union), len(genes))); L.data[:] = 1
def logo(g): return [(np.flatnonzero(g != h), np.flatnonzero(g == h)) for h in sorted(set(g))]
def tonly(folds):
    # local fold indices -> indices in caches; all runs of the held-out group are excluded from locus selection
    out = []
    full_g = meta.gsm.to_numpy()
    for tr, te in folds:
        held = set(gsm[te]); tr_full = np.array([i for i in range(len(allruns)) if full_g[i] not in held])
        out.append(build_training_only(caches, union, L, tr_full, 4, 0.05)[0][use])
    return out
gf, pf = logo(gsm), logo(person)
D = {}
gT, pT = tonly(gf), tonly(pf)
for d, f, mats in [("GSM-LOGO global", gf, [G] * 7), ("GSM-LOGO training-only", gf, gT), ("Person-LOGO training-only", pf, pT)]:
    D[d, "VAR"] = (f, mats); D[d, "EXP"] = (f, [E] * len(f)); D[d, "COMBINED"] = (f, [np.hstack([m, E]) for m in mats])
del D["GSM-LOGO training-only", "EXP"]
T = model_templates(42, 1)
if a.models == "L2": T = {k: v for k, v in T.items() if "L2" in k}
def fitone(d, fs, m, lab):
    folds, mats = D[d, fs]; W = set(lab); y = np.array([g in W for g in gsm]).astype(int); t, p = [], []
    for (tr, te), X in zip(folds, mats):
        if len(set(y[tr])) < 2: continue
        q = clone(T[m]).fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
        for g in sorted(set(gsm[te])): t.append(g in W); p.append(q[gsm[te] == g].mean() >= .5)
    return dict(design=d, features=fs, model=m, labeling="|".join(sorted(lab)), BA=ba(t, p), n=len(t))
def srr(fs, m):
    X = {"VAR": G, "EXP": E, "COMBINED": np.hstack([G, E])}[fs]; r = []
    for rep in range(5):
        for tr, te in StratifiedKFold(4, shuffle=True, random_state=42 + rep).split(X, y0):
            r.append(ba(y0[te], clone(T[m]).fit(X[tr], y0[tr]).predict(X[te])))
    return dict(design="SRR-CV", features=fs, model=m, BA=np.mean(r), BA_sd=np.std(r))
labs = list(itertools.combinations(sorted(set(gsm)), 3))
S = pd.DataFrame(Parallel(a.jobs)(delayed(srr)(f, m) for f in ("VAR", "EXP", "COMBINED") for m in T))
R = pd.DataFrame(Parallel(a.jobs, backend="threading")(delayed(fitone)(d, f, m, l) for (d, f) in D for m in T for l in labs))
tag = f"{a.runs}runs_{a.models}" + ("_calibrated" if "calibrated" in a.matrix else "")
R.to_csv(a.outdir / f"exact_null_{tag}.tsv", sep="\t", index=False)
rows = [dict(r, p_exact=np.nan) for r in S.to_dict("records")]
for (d, f, m), g in R.groupby(["design", "features", "model"], sort=False):
    o = g[g.labeling == obs].BA.iloc[0]
    rows.append(dict(design=d, features=f, model=m, BA=o, p_exact=(g.BA >= o - 1e-12).mean(), null_mean=g.BA.mean()))
out = pd.DataFrame(rows); out.to_csv(a.outdir / f"summary_{tag}.tsv", sep="\t", index=False)
print(out.round(3).to_string(index=False))
