"""Build results/ec2_baseline.csv from logs/ec2_runs.json.
Usage: python src/make_baseline.py t3.small <price_usd_per_hour> <price_date>
"""
import csv, json, sys, statistics
itype, price, pdate = sys.argv[1], float(sys.argv[2]), sys.argv[3]
d = json.load(open("logs/ec2_runs.json"))
with open("results/ec2_baseline.csv", "w", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["instance_type","region","price_usd_per_hour","price_date","run",
                "runtime_seconds","cost_usd_compute_only","sha256_matches_local"])
    for r in d["runs"]:
        cost = r["runtime_seconds"] / 3600 * price
        w.writerow([itype,"us-east-1",price,pdate,r["run"],r["runtime_seconds"],
                    round(cost,6), r["sha256"].startswith("c07e38a23b7321fa")])
t = [r["runtime_seconds"] for r in d["runs"]]
print("median", statistics.median(t), "min", min(t), "max", max(t))