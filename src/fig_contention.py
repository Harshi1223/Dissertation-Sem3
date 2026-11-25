"""Draw results/figures/fig_contention.png from results/contention/gzip_runs.csv.
Usage: python3 -I src/fig_contention.py results/contention/gzip_runs.csv results/figures/fig_contention.png
Batch time and cost per job against the number of concurrent jobs N (gzip, t3.large; mean of 3 repeats, bars min to max)."""
import sys
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

d = pd.read_csv(sys.argv[1])
b = d.drop_duplicates(["arm", "N", "rep"])[["arm", "N", "rep", "batch_wall_s", "batch_cost_per_job_usd"]]
g = b.groupby(["arm", "N"]).agg(t=("batch_wall_s", "mean"), tmin=("batch_wall_s", "min"), tmax=("batch_wall_s", "max"),
                                 c=("batch_cost_per_job_usd", "mean"), cmin=("batch_cost_per_job_usd", "min"),
                                 cmax=("batch_cost_per_job_usd", "max")).reset_index()
style = {"ec2": ("EC2-only", "#8B95A1", "s"), "lambda": ("Lambda-only", "#C4420E", "o"), "hybrid": ("Hybrid, share 0.30", "#0E6E7B", "^")}
fig, ax = plt.subplots(1, 2, figsize=(10, 4.2), dpi=200)
for arm, (lab, col, mk) in style.items():
    s = g[g.arm == arm].sort_values("N")
    ax[0].errorbar(s.N, s.t, yerr=[s.t - s.tmin, s.tmax - s.t], color=col, marker=mk, label=lab, capsize=3)
    ax[1].errorbar(s.N, s.c * 1000, yerr=[(s.c - s.cmin) * 1000, (s.cmax - s.c) * 1000], color=col, marker=mk, label=lab, capsize=3)
ax[0].set_title("Batch time against concurrent jobs", loc="left", fontsize=11)
ax[0].set_ylabel("Batch time (s)")
ax[1].set_title("Cost per job against concurrent jobs", loc="left", fontsize=11)
ax[1].set_ylabel("Cost per job (US$ x 1000)")
for a in ax:
    a.set_xlabel("Identical jobs started together (N)")
    a.set_xticks([1, 2, 4])
    a.spines[["top", "right"]].set_visible(False)
ax[0].legend(frameon=False)
fig.text(0.01, 0.01, "gzip, t3.large, Lambda 1769 MB; mean of 3 repeats, bars min to max; VM cost counted once per batch.", fontsize=8)
fig.tight_layout(rect=(0, 0.04, 1, 1))
fig.savefig(sys.argv[2])
