"""Make a SYNTHETIC postings file so the skills / tokens workloads can be run without the Kaggle data.
The text is random filler words with skill terms from data/skills.txt mixed in; description lengths are irregular (log-normal) like real postings.
It is NOT the benchmark sample: the output hash differs from the one recorded for the real sample, so use it only to check that the pipeline runs.
Usage: python src/make_synthetic_postings.py data/sample_postings_synthetic.csv 10000 --seed 42
Then:  python src/workload.py --input data/sample_postings_synthetic.csv   (see workload.py --help for the other options)"""
import argparse, csv, math, random

FILLER = ("experience team work company role responsibilities required skills ability strong years knowledge build develop design support "
          "manage deliver customers projects environment working position candidate degree related field preferred benefits "
          "opportunity growth collaborate technical solutions systems analysis quality process improve lead plan report").split()

a = argparse.ArgumentParser()
a.add_argument("dst"); a.add_argument("n", type=int)
a.add_argument("--seed", type=int, default=42); a.add_argument("--skills", default="data/skills.txt")
args = a.parse_args()
rng = random.Random(args.seed)
skills = [s.strip() for s in open(args.skills, encoding="utf-8") if s.strip()]
with open(args.dst, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n"); w.writerow(["job_id", "description"])
    for i in range(args.n):
        n_words = max(20, int(rng.lognormvariate(math.log(150), 0.6)))
        words = [rng.choice(FILLER) for _ in range(n_words)]
        for _ in range(rng.randint(0, 8)):                      # a few skill terms per posting, at random positions
            words.insert(rng.randrange(len(words) + 1), rng.choice(skills))
        w.writerow([i, " ".join(words)])
print(f"Wrote {args.n} synthetic postings to {args.dst} (seed={args.seed})")
