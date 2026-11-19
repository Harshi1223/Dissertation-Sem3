"""Is the 6-point share grid hiding a better share? For each function and EC2 type: the continuous best share and time from the
measured EC2-only and Lambda-only times (s* = T_lam/(T_ec2+T_lam), wall* = T_ec2*T_lam/(T_ec2+T_lam), start-up overhead ignored)
against the best measured grid point. Usage: python3 -I fn_grid_gap.py <data_dir> [out_dir]"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc
OUT = sys.argv[2] if len(sys.argv) > 2 else "."
g = fc.load(); g = g[((g.lambda_memory_mb == fc.MEM) | np.isclose(g.ec2_share, 1.0)) & g.lambda_slices.isin([0, 8])]
rows = []
for (wl, t), s in g.groupby(["workload", "ec2_type"]):
    e = s[np.isclose(s.ec2_share, 1.0)]; l = s[np.isclose(s.ec2_share, 0.0)]
    if e.empty or l.empty: continue
    Te, Tl = float(e.wall.iloc[0]), float(l.wall.iloc[0])
    sstar = Tl / (Te + Tl); wstar = Te * Tl / (Te + Tl)
    b = s.loc[s.wall.idxmin()]
    mix = s[(s.ec2_share > 0) & (s.ec2_share < 1)]
    near = s.iloc[(s.ec2_share - sstar).abs().argsort().iloc[0]]
    rows.append(dict(function=wl, ec2_type=t, s_star=sstar, grid_best_share=b.ec2_share, nearest_grid_share=near.ec2_share,
                     wall_star=wstar, grid_best_wall=b.wall, gap_pct=(b.wall / wstar - 1) * 100,
                     grid_best_vs_lambda_only_pct=(1 - b.wall / Tl) * 100, share_match=int(np.isclose(b.ec2_share, near.ec2_share))))
r = pd.DataFrame(rows); os.makedirs(OUT, exist_ok=True); r.to_csv(f"{OUT}/fn_grid_gap.csv", index=False)
print(r.groupby("function").agg(types=("ec2_type", "size"), s_star=("s_star", "mean"), grid_best_share=("grid_best_share", "mean"),
      gap_pct=("gap_pct", "mean"), gap_max=("gap_pct", "max"), grid_beats_lambda_pct=("grid_best_vs_lambda_only_pct", "mean"),
      share_match_pct=("share_match", lambda x: x.mean() * 100)).round(2).to_string())
print("overall: cases", len(r), "mean gap %.1f%%, median %.1f%%, max %.1f%%; best grid share equals nearest-to-s* in %.0f%%" % (
      r.gap_pct.mean(), r.gap_pct.median(), r.gap_pct.max(), r.share_match.mean() * 100))
