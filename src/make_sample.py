"""Take a reproducible random sample of rows from a large postings CSV.
Usage: python src/make_sample.py big.csv data/sample_postings.csv 10000 --seed 42
"""
import csv, random, sys, argparse
a = argparse.ArgumentParser()
a.add_argument("src"); a.add_argument("dst"); a.add_argument("n", type=int)
a.add_argument("--seed", type=int, default=42)
args = a.parse_args()
csv.field_size_limit(sys.maxsize)
with open(args.src, newline="", encoding="utf-8") as f:
    r = csv.DictReader(f); fields = r.fieldnames; rows = list(r)
random.Random(args.seed).shuffle(rows)
with open(args.dst, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n"); w.writeheader(); w.writerows(rows[:args.n])
print(f"Wrote {min(args.n,len(rows))} of {len(rows)} rows to {args.dst} (seed={args.seed})")