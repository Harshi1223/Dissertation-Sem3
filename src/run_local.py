"""Run the workload N times (default 3), log runtimes, and check outputs are identical."""
import hashlib, json, sys, argparse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import workload

a = argparse.ArgumentParser()
a.add_argument("--input", default="data/sample_postings.csv")
a.add_argument("--runs", type=int, default=3)
args = a.parse_args()
Path("logs").mkdir(exist_ok=True)
hashes, log = [], []
for i in range(1, args.runs + 1):
    out_csv = f"results/skill_counts_run{i}.csv"
    s = workload.run(args.input, "data/skills.txt", out_csv, f"results/summary_run{i}.json")
    h = hashlib.sha256(Path(out_csv).read_bytes()).hexdigest()
    hashes.append(h); log.append({"run": i, "runtime_seconds": s["runtime_seconds"], "sha256": h})
    print(f"run {i}: {s['runtime_seconds']}s  sha256={h[:16]}...")
identical = len(set(hashes)) == 1
Path("results/skill_counts.csv").write_bytes(Path("results/skill_counts_run1.csv").read_bytes())
Path("results/summary.json").write_text(Path("results/summary_run1.json").read_text())
Path("logs/phase1_runs.json").write_text(json.dumps({"input": args.input, "identical_outputs": identical, "runs": log}, indent=2))
print("IDENTICAL OUTPUTS" if identical else "OUTPUTS DIFFER - investigate")
sys.exit(0 if identical else 1)