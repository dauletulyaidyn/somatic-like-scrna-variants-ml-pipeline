#!/usr/bin/env python3
"""Sensitivity of the main L2 model to the regularisation parameter C.
Same 14 calibrated runs, folds, 0.5 threshold and GSM aggregation as run_expression_benchmark.py;
only C changes. Observed labeling only (BA and ROC-AUC per GSM)."""
import argparse, sys, warnings
from pathlib import Path
import numpy as np, pandas as pd
from scipy import sparse
from sklearn.base import clone
from sklearn.metrics import balanced_accuracy_score as ba, roc_auc_score
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from run_combined_three_design_benchmark import model_templates
from light_03_exact_null import build_training_only, enc
warnings.filterwarnings("ignore")
ap = argparse.ArgumentParser()
for k in ("--cache-dir", "--analysis-dir", "--outdir"): ap.add_argument(k, type=Path, required=True)
ap.add_argument("--matrix", default="expression_log1p_cpm_calibrated.tsv")
a = ap.parse_args()
meta = pd.read_csv(a.analysis_dir / "metadata.cleaned.tsv", sep="\t")
runs = meta.sample_id.tolist(); gsm = meta.gsm.to_numpy()
y = (meta.condition.to_numpy() == "wound").astype(int)
E = pd.read_csv(a.outdir / a.matrix, sep="\t")[runs].T.to_numpy(np.float32)
comb = pd.read_csv(a.analysis_dir / "feature_set_comparison/combined_gatk_variant_plus_expression_matrix.tsv", sep="\t")
G = comb[comb.gene_id.str.startswith("gatk_variant__")][runs].T.to_numpy(np.float32)
caches = [dict(np.load(a.cache_dir / f"{s}.npz")) for s in runs]
union = np.unique(np.concatenate([c["key"] for c in caches]))
vg = pd.read_csv(a.analysis_dir / "variant_to_gene/variant_gene_long.tsv", sep="\t", usecols=["chrom", "pos", "ref", "alt", "gene_id"]).drop_duplicates()
ui = np.searchsorted(union, np.array([enc(*r) for r in vg[["chrom", "pos", "ref", "alt"]].itertuples(index=False)], dtype=np.int64))
genes, gi = np.unique(vg.gene_id.to_numpy(), return_inverse=True)
L = sparse.csr_matrix((np.ones(len(ui), np.float32), (ui, gi)), shape=(len(union), len(genes))); L.data[:] = 1
folds = [(np.flatnonzero(gsm != h), np.flatnonzero(gsm == h)) for h in sorted(set(gsm))]
T = [build_training_only(caches, union, L, tr, 4, 0.05)[0] for tr, _ in folds]
designs = {("GSM-LOGO global", "VAR"): [G]*7, ("GSM-LOGO global", "EXP"): [E]*7, ("GSM-LOGO global", "COMBINED"): [np.hstack([G, E])]*7,
           ("GSM-LOGO training-only", "VAR"): T, ("GSM-LOGO training-only", "COMBINED"): [np.hstack([m, E]) for m in T]}
base = model_templates(42, 1)["Logistic regression (L2)"]
rows = []
for C in (0.01, 0.1, 1, 10, 100):
    for (d, fs), mats in designs.items():
        t, s = [], []
        for (tr, te), X in zip(folds, mats):
            q = clone(base).set_params(clf__C=C).fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
            t.append(y[te][0]); s.append(q.mean())
        t, s = np.array(t), np.array(s)
        rows.append(dict(C=C, design=d, features=fs, BA=ba(t, s >= .5), AUC=roc_auc_score(t, s)))
        print(rows[-1], flush=True)
pd.DataFrame(rows).to_csv(a.outdir / "c_sensitivity_14runs_L2.tsv", sep="\t", index=False)
