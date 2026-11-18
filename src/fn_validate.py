"""Phase 9: fresh paired validation + drift check on m6i.large and c7i.large.
Usage: python3 -I fn_validate.py <validate_dir> <old_grid_dir> <picks_csv> [out_dir]
  validate_dir  = results/fn_raw/validate_m6i_c7i      old_grid_dir = results/fn_raw/grid_10types_8fn
  picks_csv     = results/fn_new/fn_picks_m6i_c7i.csv (made by fn_picks.py, e = 0.5)"""
import glob, os, sys
import numpy as np, pandas as pd
V, O, P = sys.argv[1:4]; OUT = sys.argv[4] if len(sys.argv) > 4 else "."
new = pd.concat([pd.read_csv(f) for f in glob.glob(f"{V}/*/*.csv")])
assert new.hash_ok.astype(str).eq("True").all(), "a validation row failed the hash check"
old = pd.concat([pd.read_csv(f) for f in glob.glob(f"{O}/*/fn_grid_*.csv")])
old = old[old.ec2_type.isin(new.ec2_type.unique())]
K = ["workload", "ec2_type", "ec2_share", "lambda_slices", "lambda_memory_mb"]
agg = lambda d: d.groupby(K, as_index=False).agg(wall=("wall_seconds", "mean"), cost=("total_cost_usd", "mean"))
n, o = agg(new), agg(old); m = n.merge(o, on=K, suffixes=("_new", "_old")); m["ratio"] = m.wall_new / m.wall_old
print("configs compared", len(m), "| mean ratio %.3f | within 10%%: %.0f%% | within 20%%: %.0f%%" %
      (m.ratio.mean(), (abs(m.ratio - 1) <= .1).mean() * 100, (abs(m.ratio - 1) <= .2).mean() * 100))
rows = []
for _, p in pd.read_csv(P).iterrows():
    d = n[(n.workload == p.fn) & (n.ec2_type == p.type)]
    pk = d[(d.ec2_share == 0) & (d.lambda_memory_mb == p.mem)] if p.share == 0 else d[np.isclose(d.ec2_share, p.share) & (d.lambda_memory_mb == p.mem)]
    ec, lam = d[d.ec2_share == 1.0], d[(d.ec2_share == 0) & (d.lambda_memory_mb == 1769)]
    best = d.wall.min(); ok = d[d.wall <= best * 1.5]
    rows.append(dict(fn=p.fn, type=p.type, pick_wall=pk.wall.iloc[0], best_wall=best, ec2_wall=ec.wall.iloc[0], lam_wall=lam.wall.iloc[0],
                     pick_cost=pk.cost.iloc[0], ec2_cost=ec.cost.iloc[0], lam_cost=lam.cost.iloc[0],
                     in_bound_0_5=pk.wall.iloc[0] <= best * 1.5, extra_cost_pct=(pk.cost.iloc[0] / ok.cost.min() - 1) * 100))
r = pd.DataFrame(rows); os.makedirs(OUT, exist_ok=True)
r.to_csv(f"{OUT}/fn_validate_summary.csv", index=False); m.to_csv(f"{OUT}/fn_validate_drift.csv", index=False)
print("pick in bound (e=0.5): %.0f%% | extra cost %.1f%% | vs EC2 only: %.2fx faster, %.2fx cost | vs Lambda only: %.2fx time, %.2fx cost" %
      (r.in_bound_0_5.mean() * 100, r.extra_cost_pct.mean(), (r.ec2_wall / r.pick_wall).mean(), (r.pick_cost / r.ec2_cost).mean(),
       (r.pick_wall / r.lam_wall).mean(), (r.pick_cost / r.lam_cost).mean()))
