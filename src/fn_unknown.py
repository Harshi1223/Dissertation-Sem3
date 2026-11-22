"""(Extended 22 Nov 2026: adds "metadata" = nearest by a hand-written resource profile with cosine similarity, like the paper's similarity checker that uses query metadata only, with no run of the new function.)
Unknown function: how well can the Lambda-only time (and so the best share) be guessed without a Lambda probe?
For each held-out function and EC2 type, with T_ec2 known from the 10% calibration run:
  probe     : Lambda time measured by a probe (here the measured value; upper bound)
  nearest   : Lambda/EC2 time ratio copied from the catalogue function with the closest EC2 time per item scale (log distance) on that type
  average   : mean Lambda/EC2 ratio of the other functions on that type
Evaluation uses the continuous formula wall(s) = max(s*T_ec2, (1-s)*T_lam): the share is chosen from the guessed T_lam, the time is then
read off the true T_lam. Usage: python3 -I fn_unknown.py <data_dir> [out_dir]"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc
OUT = sys.argv[2] if len(sys.argv) > 2 else "."
g = fc.load(); g = g[((g.lambda_memory_mb == fc.MEM) | np.isclose(g.ec2_share, 1.0)) & g.lambda_slices.isin([0, 8])]
rows = []
for (wl, t), s in g.groupby(["workload", "ec2_type"]):
    e = s[np.isclose(s.ec2_share, 1.0)]; l = s[np.isclose(s.ec2_share, 0.0)]
    if len(e) and len(l): rows.append(dict(fn=wl, type=t, Te=float(e.wall.iloc[0]), Tl=float(l.wall.iloc[0])))
d = pd.DataFrame(rows); d["r"] = d.Tl / d.Te
ITEMS = {"matmul_s": 80000, "matmul_l": 360, "gzip": 700, "pyaes": 2500, "s3xfer": 900, "thumb": 1000, "forkjob": 800, "nodejson": 1100}
d["per_item"] = d.Te / d.fn.map(ITEMS)
# resource profile tags per function, from the function descriptions in fn_bench.py: cpu, memory, disk, network, subprocess, node
PROFILE = {"matmul_s": [1, 0, 0, 0, 0, 0], "matmul_l": [1, 1, 0, 0, 0, 0], "gzip": [1, 0, 1, 0, 0, 0], "pyaes": [1, 0, 0, 0, 0, 0],
           "s3xfer": [0, 0, 1, 1, 0, 0], "thumb": [1, 0, 0, 1, 0, 0], "forkjob": [1, 0, 0, 0, 1, 0], "nodejson": [1, 1, 0, 0, 0, 1]}
def cos(a, b):
    a, b = np.array(a, float), np.array(b, float); return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))
def wall(s, Te, Tl): return max(s * Te, (1 - s) * Tl)
out = []
for _, x in d.iterrows():
    o = d[(d.type == x.type) & (d.fn != x.fn)]
    near = o.iloc[(np.log(o.per_item) - np.log(x.per_item)).abs().argsort().iloc[0]]
    o2 = o.assign(sim=[cos(PROFILE[x.fn], PROFILE[f]) for f in o.fn], d=(np.log(o.per_item) - np.log(x.per_item)).abs())
    meta = o2.sort_values(["sim", "d"], ascending=[False, True]).iloc[0]
    guess = {"probe": x.Tl, "nearest": near.r * x.Te, "metadata": meta.r * x.Te, "average": o.r.mean() * x.Te}
    best = wall(x.Tl / (x.Te + x.Tl), x.Te, x.Tl)
    for m, tl in guess.items():
        sg = tl / (x.Te + tl); w = wall(sg, x.Te, x.Tl)
        out.append(dict(fn=x.fn, type=x.type, method=m, nearest_fn=near.fn if m == "nearest" else (meta.fn if m == "metadata" else ""), lam_err=abs(tl / x.Tl - 1) * 100,
                        time_over_best=(w / best - 1) * 100, in_bound_025=int(w <= 1.25 * best), in_bound_05=int(w <= 1.5 * best)))
r = pd.DataFrame(out); os.makedirs(OUT, exist_ok=True); r.to_csv(f"{OUT}/fn_unknown_by_case.csv", index=False)
t = r.groupby("method").agg(cases=("fn", "size"), lam_err_pct=("lam_err", "mean"), time_over_best_pct=("time_over_best", "mean"),
    in_bound_025=("in_bound_025", lambda v: v.mean() * 100), in_bound_05=("in_bound_05", lambda v: v.mean() * 100)).round(1)
t.to_csv(f"{OUT}/fn_unknown.csv"); print(t.to_string())
print(r[r.method == "nearest"].groupby("fn").agg(lam_err=("lam_err", "mean"), over=("time_over_best", "mean"), match=("nearest_fn", lambda v: v.value_counts().index[0])).round(1).to_string())
