import glob
import pandas as pd

files = sorted(glob.glob("results/new/grid_t3*_2026*.csv") + glob.glob("results/new/grid_[cmr]*_2026*.csv") + glob.glob("results/new_v5/grid_v5_*.csv"))
df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
df = df[df["hash_ok"] == True]
keys = ["ec2_type", "ec2_share", "lambda_slices", "lambda_memory_mb"]
agg = df.groupby(keys, as_index=False, dropna=False).agg(
    wall=("wall_seconds", "mean"), cost=("total_cost_usd", "mean"))
best = agg.wall.min()
print(f"fastest overall: {best:.1f}s\n")
print("Cheapest configuration within (1+eps) of the fastest time:")
for eps in (0, 0.1, 0.25, 0.5, 1.0, 2.0):
    ok = agg[agg.wall <= (1 + eps) * best]
    r = ok.loc[ok.cost.idxmin()]
    print(f"  eps={eps:<4} -> {r.ec2_type} share={r.ec2_share} slices={r.lambda_slices} "
          f"mem={r.lambda_memory_mb}: {r.wall:.1f}s  ${r.cost:.5f}")
print("\nTop 8 fastest (check for near-ties):")
print(agg.sort_values("wall").head(8).to_string(index=False))
