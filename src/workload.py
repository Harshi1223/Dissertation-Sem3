"""Job-posting analytics workload: keyword skill extraction.

Counts, for each skill in data/skills.txt, the number of postings that mention it
(a posting counts once per skill). Deterministic: same input -> identical CSV.
"""
import csv, json, re, sys, time, platform
from pathlib import Path

TEXT_COLUMNS = ("job_description", "description", "job_summary", "job_skills", "text")

def load_skills(path):
    skills = [s.strip().lower() for s in Path(path).read_text(encoding="utf-8").splitlines()
              if s.strip() and not s.startswith("#")]
    return sorted(set(skills))

def compile_patterns(skills):
    # Word-boundary match that also works for c++, c#, node.js, ci/cd
    return {s: re.compile(r"(?<![a-z0-9+#])" + re.escape(s) + r"(?![a-z0-9+#])") for s in skills}

def clean(text):
    text = re.sub(r"<[^>]+>", " ", text or "")      # strip HTML tags
    return re.sub(r"\s+", " ", text.lower()).strip()

def read_postings(path):
    csv.field_size_limit(sys.maxsize)
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        cols = [c for c in TEXT_COLUMNS if c in (reader.fieldnames or [])]
        if not cols:
            raise SystemExit(f"None of {TEXT_COLUMNS} found in {path}; columns: {reader.fieldnames}")
        for row in reader:
            yield " ".join(row[c] or "" for c in cols)

def run(input_csv, skills_file, out_csv, out_json, limit=None):
    t0 = time.perf_counter()
    patterns = compile_patterns(load_skills(skills_file))
    counts = {s: 0 for s in patterns}
    n = 0
    for raw in read_postings(input_csv):
        if limit and n >= limit:
            break
        text = clean(raw)
        n += 1
        for s, p in patterns.items():
            if p.search(text):
                counts[s] += 1
    rows = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    Path(out_csv).parent.mkdir(parents=True, exist_ok=True)
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["skill", "count"])
        w.writerows(rows)
    runtime = time.perf_counter() - t0
    summary = {"input": str(input_csv), "postings_processed": n, "skills_checked": len(patterns),
               "runtime_seconds": round(runtime, 4), "python": platform.python_version(),
               "machine": platform.platform()}
    Path(out_json).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary

if __name__ == "__main__":
    import argparse
    a = argparse.ArgumentParser()
    a.add_argument("--input", default="data/sample_postings.csv")
    a.add_argument("--skills", default="data/skills.txt")
    a.add_argument("--out-csv", default="results/skill_counts.csv")
    a.add_argument("--out-json", default="results/summary.json")
    a.add_argument("--limit", type=int)
    args = a.parse_args()
    print(json.dumps(run(args.input, args.skills, args.out_csv, args.out_json, args.limit), indent=2))