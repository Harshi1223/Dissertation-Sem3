"""AWS Lambda handler: process a slice of postings stored in S3.

Event: {"bucket": "...", "key": "sample_postings.csv", "start": 0, "end": 10000, "workload": "skills"}
workload "skills" (default) counts the skills in skills.txt; "tokens" counts every word.
Returns the counts for postings [start, end) plus timing and the SHA-256 of the CSV that
workload.py would write for that slice (full range = same hash as local/EC2).
"""
import csv, hashlib, io, itertools, os, time
import boto3
import workload as w
from collections import Counter

s3 = boto3.client("s3")
HERE = os.path.dirname(os.path.abspath(__file__))
_PATTERNS = None


def patterns():
    global _PATTERNS
    if _PATTERNS is None:
        _PATTERNS = w.compile_patterns(w.load_skills(os.path.join(HERE, "skills.txt")))
    return _PATTERNS


def handler(event, context):
    t0 = time.perf_counter()
    bucket, key = event["bucket"], event["key"]
    start, end = int(event["start"]), int(event["end"])
    workload = event.get("workload", "skills")
    local = "/tmp/" + key.split("/")[-1]
    if not os.path.exists(local):
        s3.download_file(bucket, key, local)
    t_dl = time.perf_counter() - t0

    n = 0
    buf = io.StringIO(newline="")
    wr = csv.writer(buf, lineterminator="\n")
    if workload == "tokens":
        counts = Counter()
        for raw in itertools.islice(w.read_postings(local), start, end):
            counts.update(w.tokens_of(w.clean(raw)))
            n += 1
        wr.writerow(["token", "count"])
        wr.writerows(w.token_rows(counts))
        counts = dict(counts)
    else:
        pats = patterns()
        counts = {s: 0 for s in pats}
        for raw in itertools.islice(w.read_postings(local), start, end):
            text = w.clean(raw)
            n += 1
            for s, p in pats.items():
                if p.search(text):
                    counts[s] += 1
        wr.writerow(["skill", "count"])
        wr.writerows(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))
    sha = hashlib.sha256(buf.getvalue().encode("utf-8")).hexdigest()

    return {
        "start": start, "end": end, "postings": n, "workload": workload,
        "csv_sha256": sha, "counts": counts,
        "download_seconds": round(t_dl, 4),
        "total_seconds": round(time.perf_counter() - t0, 4),
        "memory_mb": int(context.memory_limit_in_mb),
    }