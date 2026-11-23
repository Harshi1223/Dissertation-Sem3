"""Summarise the t3.large queue (queue_t3.sh). Usage: python3 -I fn_night_analysis.py <results_dir> <base_grid_dir> <out_dir>
results_dir: the copy of ~/auto/results from the controller. base_grid_dir: the earlier grid folder with gzip/matmul_l/s3xfer CSVs for t3.large.
Every part is skipped with a note if its files are missing."""
import glob, json, os, sys
import numpy as np, pandas as pd

R, BASE, OUT = sys.argv[1], sys.argv[2], sys.argv[3]; os.makedirs(OUT, exist_ok=True)
log = []


def say(s=""):
    print(s); log.append(s)


def grid(path):
    d = pd.read_csv(path)
    assert d.hash_ok.astype(str).eq("True").all(), f"hash check failed in {path}"
    return d.groupby(["ec2_share", "lambda_slices", "lambda_memory_mb"], as_index=False).agg(
        wall=("wall_seconds", "mean"), cost=("total_cost_usd", "mean"), ec2_t=("ec2_part_seconds", "mean"), lam_t=("lambda_part_seconds", "mean"))


def best(g):
    g = g[g.lambda_memory_mb == 1769]; m = g[(g.lambda_slices == 8) | (g.ec2_share == 1.0)]
    b = m.loc[m.wall.idxmin()]; return b.ec2_share, b.wall


# 1. job size
say("1. Job size: best EC2 share and time (gzip, t3.large)")
rows = []
for n, p in [(700, f"{BASE}/fn_grid_gzip.csv"), (1400, f"{R}/fn_scale_gzip_1400.csv"), (2100, f"{R}/fn_scale_gzip_2100.csv")]:
    if not os.path.exists(p): say(f"   {n} items: file missing"); continue
    g = grid(p); s, w = best(g); lam = g[(g.ec2_share == 0) & (g.lambda_memory_mb == 1769)].wall.mean(); ec = g[g.ec2_share == 1].wall.mean()
    rows.append((n, s, w, lam, ec, lam / (lam + ec)))
if rows:
    T = pd.DataFrame(rows, columns=["items", "best_share", "best_wall_s", "lambda_only_s", "ec2_only_s", "balance_share"]).round(2); T.to_csv(f"{OUT}/night_1_job_size.csv", index=False); say(T.to_string(index=False))

# 2. s3xfer repeats
say("\n2. s3xfer live tool, repeats")
J = [json.load(open(f)) for f in sorted(glob.glob(f"{R}/auto_s3xfer_*.json"))]
if J:
    T = pd.DataFrame([(j["pick_share"], j["predicted_wall"], j["run"]["wall_seconds"], j["run"]["total_cost_usd"], j["error"] * 100, j["run"]["hash_matches_expected"], j["recalibrated"]) for j in J],
                     columns=["pick_share", "pred_s", "wall_s", "cost", "error_%", "hash_ok", "recalibrated"])
    T.to_csv(f"{OUT}/night_2_s3xfer_repeats.csv", index=False)
    say(f"   runs {len(T)}; pick shares {T.pick_share.value_counts().to_dict()}; wall {T.wall_s.mean():.1f} +- {T.wall_s.std():.1f} s; error {T['error_%'].mean():.1f}% (max {T['error_%'].max():.1f}%); hash ok {T.hash_ok.all()}; recalibrated {int(T.recalibrated.sum())} times")

# 3. live tool on pyaes / thumb
say("\n3. Live tool, other functions")
for f in ("pyaes", "thumb"):
    p = f"{R}/auto_{f}.json"
    if os.path.exists(p):
        j = json.load(open(p)); say(f"   {f}: pick {j['pick_share']}, predicted {j['predicted_wall']:.1f} s, measured {j['run']['wall_seconds']:.1f} s, error {j['error']*100:.1f}%, hash ok {j['run']['hash_matches_expected']}")
    else: say(f"   {f}: file missing")

# 4. 5% calibration
say("\n4. Calibration 5% vs 10%")
for f in ("gzip", "matmul_l", "s3xfer"):
    p = f"{R}/auto_frac05_{f}.json"
    if os.path.exists(p):
        j = json.load(open(p)); say(f"   {f} (5%): pick {j['pick_share']}, error {j['error']*100:.1f}%, calibration cost ${j['calibration_cost_usd']}")
    else: say(f"   {f}: file missing")

# 5. finer grids
say("\n5. Finer share grid")
for f in ("matmul_l", "s3xfer"):
    p = f"{R}/fn_fine_{f}.csv"
    if os.path.exists(p):
        g = grid(p); s, w = best(g); m = g[(g.lambda_memory_mb == 1769) & (g.lambda_slices == 8)].sort_values("ec2_share")
        say(f"   {f}: best share {s} at {w:.1f} s; times by share: " + ", ".join(f"{a:.2f}:{b:.1f}" for a, b in zip(m.ec2_share, m.wall)))
    else: say(f"   {f}: file missing")

# 6. slices
say("\n6. Lambda slices 4, 8 (earlier grid), 16")
for f in ("gzip", "matmul_l"):
    p = f"{R}/fn_slices_{f}.csv"; b = f"{BASE}/fn_grid_{f}.csv"
    if os.path.exists(p):
        g = grid(p); g8 = grid(b); g = pd.concat([g, g8[(g8.lambda_memory_mb == 1769) & (g8.lambda_slices == 8)]])
        g = g[(g.lambda_memory_mb == 1769) & (g.ec2_share.isin([0, 0.1, 0.2, 0.3, 0.4]))]
        P = g.pivot_table(index="ec2_share", columns="lambda_slices", values="wall").round(1); C = g.pivot_table(index="ec2_share", columns="lambda_slices", values="cost").mul(1000).round(2)
        say(f"   {f} wall s:\n{P.to_string()}\n   {f} cost x1000 USD:\n{C.to_string()}"); P.to_csv(f"{OUT}/night_6_slices_wall_{f}.csv"); C.to_csv(f"{OUT}/night_6_slices_cost_{f}.csv")
    else: say(f"   {f}: file missing")

# 7. drift
say("\n7. Lambda drift (gzip 700, Lambda only, every 10 min)")
D = []
for f in sorted(glob.glob(f"{R}/drift_*.csv")):
    d = pd.read_csv(f); D.append((d.timestamp.iloc[0], d.wall_seconds.mean(), d.total_cost_usd.mean()))
if D:
    T = pd.DataFrame(D, columns=["timestamp", "wall_s", "cost"]); T.to_csv(f"{OUT}/night_7_drift.csv", index=False)
    say(T.to_string(index=False)); say(f"   mean {T.wall_s.mean():.1f} s, range {T.wall_s.min():.1f} to {T.wall_s.max():.1f} s ({(T.wall_s.max()/T.wall_s.min()-1)*100:.0f}% spread)")

# 8. retrain
say("\n8. Retrain demo (tolerance 3%)")
p = f"{R}/auto_retrain_gzip.json"
if os.path.exists(p):
    j = json.load(open(p)); say(f"   error {j['error']*100:.1f}%, recalibrated {j['recalibrated']}, factors {j.get('factors')}, new pick {j.get('new_pick_share')} (was {j['pick_share']}), rerun {'yes' if 'rerun' in j else 'no'}")
else: say("   file missing")
open(f"{OUT}/night_summary.txt", "w").write("\n".join(log))
