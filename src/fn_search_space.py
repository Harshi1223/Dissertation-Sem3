"""RQ5 on the function benchmark: does a wider search space (all 10 EC2 types, all Lambda sizes) find better picks than the
restricted space of the Smartpick paper (one burstable t3-family type, Lambda 2048 MB)?  Uses measured grid values (best attainable
in each space, so the question is about the space, not about a predictor). Bound is the same absolute time for both spaces:
(1+eps) x the best time found anywhere.  Usage: python3 -I fn_search_space.py <data_dir> [out_dir]"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc
OUT = sys.argv[2] if len(sys.argv) > 2 else "."
g = fc.load(); rows = []
for wl in fc.FNS:
    d = g[g.workload == wl]
    full = d
    restr = d[d.ec2_type.str.startswith("t3.") & ((d.lambda_memory_mb == 2048) | (d.ec2_share == 1.0))]
    mid = d[d.ec2_type.str.startswith("t3") & True]            # all t3-family types, all Lambda sizes (changes one dimension)
    tbest = full.wall.min()
    for eps in (0.0, 0.25, 0.5, 1.0):
        b = (1 + eps) * tbest
        r = dict(function=wl, eps=eps, best_time_full=tbest, best_time_restricted=restr.wall.min(), best_time_t3_only=mid.wall.min())
        for name, s in (("full", full), ("restricted", restr), ("t3_family", mid)):
            ok = s[s.wall <= b]
            r["cost_" + name] = ok.cost.min() * 1000 if len(ok) else np.nan
        rows.append(r)
r = pd.DataFrame(rows)
r["time_gap_restricted_%"] = (r.best_time_restricted / r.best_time_full - 1) * 100
r["cost_gap_restricted_%"] = (r.cost_restricted / r.cost_full - 1) * 100
r["cost_gap_t3_%"] = (r.cost_t3_family / r.cost_full - 1) * 100
os.makedirs(OUT, exist_ok=True); r.round(3).to_csv(f"{OUT}/fn_search_space_by_function.csv", index=False)
s = r.groupby("eps").agg(restricted_feasible_pct=("cost_restricted", lambda x: x.notna().mean() * 100),
    time_gap_restricted=("time_gap_restricted_%", "mean"), cost_gap_restricted=("cost_gap_restricted_%", "mean"),
    cost_gap_t3_family=("cost_gap_t3_%", "mean")).round(1)
s.to_csv(f"{OUT}/fn_search_space.csv"); print(s.to_string()); print(r[r.eps == 0.25][["function","best_time_full","best_time_restricted","cost_full","cost_restricted","cost_t3_family"]].round(2).to_string(index=False))
print(sorted(g.ec2_type.unique()))
