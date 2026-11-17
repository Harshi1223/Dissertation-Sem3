"""8.4  VM vs function vs hybrid, per function (Diego: choose from cost and wall time).
Usage: python3 -I fn_vm_vs_fn.py <data_dir> [out_dir]
For each function and EC2 type: EC2 only (VM), best Lambda only (function), cheapest hybrid, and which one the
cheapest-within-(1+eps) rule picks on the MEASURED grid (the oracle choice)."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc
OUT = sys.argv[2] if len(sys.argv) > 2 else "."
g = fc.load()
g["kind"] = np.where(g.ec2_share == 1.0, "VM only", np.where(g.ec2_share == 0.0, "Function only", "Hybrid"))
rows, picks = [], []
for (wl, t), s in g.groupby(["workload", "ec2_type"]):
    s = s.reset_index(drop=True); w, c = s.wall.values, s.cost.values
    for k in ("VM only", "Function only", "Hybrid"):
        d = s[s.kind == k]
        j = d.wall.idxmin() if k != "Hybrid" else d.cost.idxmin()
        i = d.cost.idxmin() if k == "Function only" else j
        rows.append(dict(function=wl, ec2_type=t, kind=k, wall_s=s.wall[i], cost_x1e3=s.cost[i] * 1e3))
    for eps in (0.25, 0.5, 1.0):
        ok = np.where(w <= (1 + eps) * w.min())[0]; j = ok[np.argmin(c[ok])]
        picks.append(dict(function=wl, ec2_type=t, eps=eps, pick=s.kind[j], best_time_kind=s.kind[int(np.argmin(w))]))
r, p = pd.DataFrame(rows), pd.DataFrame(picks)
os.makedirs(OUT, exist_ok=True); r.to_csv(f"{OUT}/fn_vm_vs_fn_by_case.csv", index=False)
tab = r.groupby(["function", "kind"])[["wall_s", "cost_x1e3"]].mean().round(2).unstack()
print(tab.to_string()); tab.to_csv(f"{OUT}/fn_vm_vs_fn.csv")
pc = p.groupby(["function", "eps"]).pick.value_counts().unstack(fill_value=0)
print("\nchoice counts (5 types each)"); print(pc.to_string()); pc.to_csv(f"{OUT}/fn_vm_vs_fn_choice.csv")
print("\nfastest option is hybrid in", (p[p.eps == .5].best_time_kind == "Hybrid").mean() * 100, "% of cases")
