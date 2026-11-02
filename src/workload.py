"""Job-posting analytics workloads.

skills : for each skill in data/skills.txt, the number of postings that mention it
         (a posting counts once per skill). CPU-heavy: many pattern searches per posting.
tokens : how often each word appears over all postings; reports the TOP_N most frequent.
         One pass per posting but builds a large table (memory-heavy).
Both are deterministic: same input -> identical CSV.
"""
import csv, json, re, sys, time, platform
from collections import Counter
from pathlib import Path

TEXT_COLUMNS = ("job_description", "description", "job_summary", "job_skills", "text")
TOKEN_RE = re.compile(r"[a-z][a-z0-9+#]+")      # starts with a letter, at least 2 characters
TOP_N = 50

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

def tokens_of(text):
    return TOKEN_RE.findall(text)

def token_rows(counts, top=TOP_N):
    """The TOP_N most frequent tokens, ordered by (-count, token)."""
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:top]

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

def run_tokens(input_csv, out_csv, out_json, limit=None):
    t0 = time.perf_counter()
    counts = Counter()
    n = 0
    for raw in read_postings(input_csv):
        if limit and n >= limit:
            break
        counts.update(tokens_of(clean(raw)))
        n += 1
    Path(out_csv).parent.mkdir(parents=True, exist_ok=True)
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["token", "count"])
        w.writerows(token_rows(counts))
    summary = {"input": str(input_csv), "postings_processed": n, "distinct_tokens": len(counts),
               "total_tokens": sum(counts.values()), "runtime_seconds": round(time.perf_counter() - t0, 4)}
    Path(out_json).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary

if __name__ == "__main__":
    import argparse, hashlib
    a = argparse.ArgumentParser()
    a.add_argument("--workload", choices=("skills", "tokens"), default="skills")
    a.add_argument("--input", default="data/sample_postings.csv")
    a.add_argument("--skills", default="data/skills.txt")
    a.add_argument("--out-csv", default=None)
    a.add_argument("--out-json", default=None)
    a.add_argument("--limit", type=int)
    args = a.parse_args()
    out_csv = args.out_csv or ("results/skill_counts.csv" if args.workload == "skills" else "results/token_counts.csv")
    out_json = args.out_json or ("results/summary.json" if args.workload == "skills" else "results/token_summary.json")
    if args.workload == "skills":
        print(json.dumps(run(args.input, args.skills, out_csv, out_json, args.limit), indent=2))
    else:
        print(json.dumps(run_tokens(args.input, out_csv, out_json, args.limit), indent=2))
    print("sha256", hashlib.sha256(Path(out_csv).read_bytes()).hexdigest())