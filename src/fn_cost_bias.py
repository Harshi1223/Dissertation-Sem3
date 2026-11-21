"""Why is the estimated cost off? Re-computes the cost from the TRUE part times of each grid run with the model formula
(slices x GB x Lambda part seconds + EC2 for the whole wall) and compares with the measured cost. Usage: python3 -I fn_cost_bias.py <data_dir> <out_dir>"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smartpick_style as sp, fn_compare as fc
fc.DATA = sys.argv[1]; OUT = sys.argv[2]
g = fc.load(); g = g[(g.ec2_share > 0) & (g.ec2_share < 1)].copy()
pe = pd.DataFrame({"ec2_t": g.ec2_t.values, "lam_t": g.lam_t.values})
g["est"] = [sp.est_cost(g.iloc[[i]].reset_index(drop=True), np.array([g.ec2_t.iloc[i]]), np.array([g.lam_t.iloc[i]]))[0] for i in range(len(g))]
g["bias_%"] = (g.est / g.cost - 1) * 100
g["lambda_share_of_cost_%"] = 100 - (g.wall / 3600 * g.price_hr) / g.cost * 100
R = g.groupby("workload")[["bias_%", "lambda_share_of_cost_%"]].agg(["mean", "std"]).round(1)
R.to_csv(f"{OUT}/extra_G_cost_bias.csv"); print(R.to_string()); print("all:", round(g["bias_%"].mean(), 1), "+-", round(g["bias_%"].std(), 1))
