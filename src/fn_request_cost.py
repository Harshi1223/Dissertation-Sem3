"""S3 request and EBS cost not in the model. Usage: python3 -I fn_request_cost.py <data_dir> <out_dir>
Prices (us-east-1): S3 GET 0.0004 USD/1000, PUT 0.005 USD/1000; gp3 0.08 USD/GB-month, 8 GB root volume."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc, smartpick_style as sp
fc.DATA = sys.argv[1]; OUT = sys.argv[2]
GET, PUT, EBS_S = 0.0004 / 1000, 0.005 / 1000, 8 * 0.08 / (30 * 24 * 3600)
REQ = {"s3xfer": (900, 900), "thumb": (1000, 0)}
g = fc.load(); rows = []
for wl in fc.FNS:
    gw = g[g.workload == wl]; ng, npu = REQ.get(wl, (0, 0)); extra = ng * GET + npu * PUT
    ch = tot = 0; n = 0; mc = []; rel = []
    for t, s in gw.groupby("ec2_type"):
        s = s.reset_index(drop=True); w, c = s.wall.values, s.cost.values; c2 = c + extra + w * EBS_S
        for eps in (0.25, 0.5, 1.0):
            a, b = sp.oracle(w, c, eps), sp.oracle(w, c2, eps); n += 1; ch += a != b
        a = sp.oracle(w, c, 0.5); rel.append((1 - c2[a] / c2[find] ) if (find := fc.find(s, 0.0, 8, 1769)) is not None else np.nan)
        mc.append(c[a])
    rows.append((wl, extra * 1000, np.mean(mc) * 1000, extra / np.mean(mc) * 100, ch / n * 100, np.nanmean(rel) * 100))
R = pd.DataFrame(rows, columns=["function", "request_cost_x1000", "modelled_cost_x1000", "request_%_of_cost", "best_pick_changes_%", "saving_vs_lambda_with_requests_%"]).round(2)
R.to_csv(f"{OUT}/extra_F_request_costs.csv", index=False); print(R.to_string(index=False))
print("EBS per second for 8 GB gp3:", EBS_S, " per 60 s run:", EBS_S * 60)
