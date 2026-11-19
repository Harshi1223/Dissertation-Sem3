"""Figures for the report. Usage: python3 fn_figures.py <data_dir> <rep_summary_txt> <out_dir>
 data_dir holds fn_results/*/fn_grid_*.csv (measured grids); rep_summary_txt is results/fn_auto/rep_summary_18runs.txt.
 1 in-bound share, ours (10% calibration) vs Smartpick-style (values from the headline table in the working doc)
 2 wall time against EC2 share for gzip on t3.large: measured points and the formula curve
 3 live tool, 18 runs: time of the pick against Lambda only, per function and bound (mean and spread over 3 runs)"""
import glob, re, sys, os
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
data, rep, out = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(out, exist_ok=True)
INK, TEAL, AMB, GREY = "#17202B", "#0F6E7A", "#C2410C", "#8A93A0"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": INK, "axes.labelcolor": INK,
                     "xtick.color": INK, "ytick.color": INK, "figure.dpi": 150})
# 1
eps = ["0.25", "0.5", "1.0"]; sp = [62, 58, 75]; ours = [93, 92, 98]
fig, ax = plt.subplots(figsize=(6.4, 4)); x = np.arange(3); w = 0.36
b1 = ax.bar(x - w / 2, sp, w, color=AMB, label="Smartpick-style (random forest)")
b2 = ax.bar(x + w / 2, ours, w, color=TEAL, label="Ours, 10% calibration run")
for b in list(b1) + list(b2): ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 1, f"{b.get_height():.0f}%", ha="center", fontsize=10)
ax.set_xticks(x); ax.set_xticklabels([f"ε = {e}" for e in eps]); ax.set_ylim(0, 112); ax.set_ylabel("Cases inside the time bound (%)")
ax.set_title("Share of cases inside the time bound (60 cases)", fontsize=11, loc="left"); ax.legend(frameon=False, loc="upper left", fontsize=9, ncol=1)
ax.set_ylim(0, 125); fig.tight_layout(); fig.savefig(f"{out}/fig_inbound.png"); plt.close(fig)
# 2
g = pd.concat([pd.read_csv(f) for f in glob.glob(f"{data}/fn_results/*/fn_grid_*.csv")], ignore_index=True)
g = g[(g.workload == "gzip") & (g.ec2_type == "t3.large") & (g.lambda_memory_mb.isin([1769, 0]) | (g.ec2_share == 1.0)) & g.lambda_slices.isin([0, 8])]
m = g.groupby("ec2_share").wall_seconds.agg(["mean", "std"]).reset_index()
Te = float(m[m.ec2_share == 1.0]["mean"].iloc[0]); Tl = float(m[m.ec2_share == 0.0]["mean"].iloc[0]); sstar = Tl / (Te + Tl)
s = np.linspace(0, 1, 201); f = np.maximum(s * Te, (1 - s) * Tl) + 0.3
fig, ax = plt.subplots(figsize=(6.4, 4))
ax.plot(s, f, color=GREY, lw=1.6, label="max(s·T_ec2, (1−s)·T_lam) + 0.3 s")
ax.errorbar(m.ec2_share, m["mean"], yerr=m["std"].fillna(0), fmt="o", color=TEAL, capsize=3, label="Measured (mean ± sd)")
ax.axvline(sstar, color=AMB, ls="--", lw=1.2); ax.text(sstar + 0.02, Te * 0.8, f"s* = {sstar:.2f}", color=AMB)
ax.set_xlabel("Share of items on EC2 (s)"); ax.set_ylabel("Wall time (s)"); ax.set_title("gzip on t3.large: the V shape and its minimum", fontsize=11, loc="left")
ax.legend(frameon=False, fontsize=9); fig.tight_layout(); fig.savefig(f"{out}/fig_curve_gzip.png"); plt.close(fig)
# 3
rows = []; cur = None
for line in open(rep):
    mm = re.match(r"== rep/(\w+?)_e([\d.]+)_r(\d)\.log", line)
    if mm: cur = dict(fn=mm[1], eps=mm[2]); rows.append(cur); continue
    if cur is None: continue
    mm = re.search(r"measured ([\d.]+) s", line)
    if mm: cur["t"] = float(mm[1])
    mm = re.search(r"Lambda only: ([\d.]+) s", line)
    if mm: cur["lt"] = float(mm[1])
d = pd.DataFrame(rows).groupby(["fn", "eps"]).agg(pick=("t", "mean"), pick_sd=("t", "std"), lam=("lt", "mean"), lam_sd=("lt", "std")).reset_index()
fig, ax = plt.subplots(figsize=(7, 4)); lab = [f"{r.fn}\nε = {r.eps}" for r in d.itertuples()]; x = np.arange(len(d)); w = 0.36
ax.bar(x - w / 2, d["lam"], w, yerr=d["lam_sd"], color=GREY, capsize=3, label="Lambda only")
ax.bar(x + w / 2, d["pick"], w, yerr=d["pick_sd"], color=TEAL, capsize=3, label="Tool's pick")
ax.set_xticks(x); ax.set_xticklabels(lab, fontsize=9); ax.set_ylabel("Wall time (s), mean ± sd of 3 runs")
ax.set_title("Live tool, 18 runs on a t3.large: pick against Lambda only", fontsize=11, loc="left"); ax.legend(frameon=False, fontsize=9)
fig.tight_layout(); fig.savefig(f"{out}/fig_live_repeats.png"); plt.close(fig)
print("written", os.listdir(out))
