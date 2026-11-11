"""Family-level bootstrap confidence intervals for the final method comparison (step 5.3).
Reads results/comparison_by_type.csv (python src/compare_all.py first). Instance types of one family (t3.small/medium/large,
c7i.large ...) share hardware, so the bootstrap resamples FAMILIES, not types: for each resample, draw families with replacement,
average each family's types, then average over families. 95% percentile interval, 5000 resamples.
Writes results/new_analysis/bootstrap_ci.csv and prints a table of regret and overrun per workload, epsilon and method.
Also reports the paired difference (method minus Ours) so overlapping intervals are not misread as ties."""
import numpy as np
import pandas as pd

N = 5000
import os
OUT = os.environ.get("SMARTPICK_OUTDIR", "results")
d = pd.read_csv(f"{OUT}/comparison_by_type.csv")
d["family"] = d["ec2_type"].str.split(".").str[0]
rng = np.random.default_rng(0)
rows = []
for (wl, eps), g in d.groupby(["workload", "eps"]):
    fam_means = {m: gm.groupby("family")[["cost_regret_%", "overrun_%", "feasible_%"]].mean() for m, gm in g.groupby("method")}
    fams = sorted(g["family"].unique())
    idx = rng.integers(0, len(fams), size=(N, len(fams)))
    ours = fam_means["Ours"].loc[fams]
    for m, fm in fam_means.items():
        fm = fm.loc[fams]
        for col, tag in (("cost_regret_%", "regret"), ("overrun_%", "overrun"), ("feasible_%", "feasible")):
            v = fm[col].values
            boot = v[idx].mean(1)
            lo, hi = np.percentile(boot, [2.5, 97.5])
            row = dict(workload=wl, eps=eps, method=m, metric=tag, mean=v.mean(), lo=lo, hi=hi, families=len(fams))
            if m != "Ours":
                diff = (v - ours[col].values)[idx].mean(1)
                row.update(diff_vs_ours=(v - ours[col].values).mean(), diff_lo=np.percentile(diff, 2.5), diff_hi=np.percentile(diff, 97.5))
            rows.append(row)
r = pd.DataFrame(rows)
r.to_csv(("results/new_analysis" if OUT == "results" else OUT) + "/bootstrap_ci.csv", index=False)
show = r[r.metric == "regret"][["workload", "eps", "method", "mean", "lo", "hi", "diff_vs_ours", "diff_lo", "diff_hi"]].round(2)
print(show.to_string(index=False))
