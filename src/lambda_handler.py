"""AWS Lambda handler: skill-count a slice of postings stored in S3.

Event: {"bucket": "...", "key": "sample_postings.csv", "start": 0, "end": 10000}
Returns per-skill counts for postings [start, end) plus timing and a SHA-256 of the
CSV that workload.py would write for that slice (full range = same hash as local/EC2).
"""
import csv, hashlib, io, itertools, os, time
import boto3
import workload as w

s3 = boto3.client("s3")
HERE = os.path.dirname(os.path.abspath(__file__))
PATTERNS = w.compile_patterns(w.load_skills(os.path.join(HERE, "skills.txt")))


def handler(event, context):
    t0 = time.perf_counter()
    bucket, key = event["bucket"], event["key"]
    start, end = int(event["start"]), int(event["end"])
    local = "/tmp/" + key.split("/")[-1]
    if not os.path.exists(local):
        s3.download_file(bucket, key, local)
    t_dl = time.perf_counter() - t0

    counts = {s: 0 for s in PATTERNS}
    n = 0
    for raw in itertools.islice(w.read_postings(local), start, end):
        text = w.clean(raw)
        n += 1
        for s, p in PATTERNS.items():
            if p.search(text):
                counts[s] += 1

    rows = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    buf = io.StringIO(newline="")
    wr = csv.writer(buf, lineterminator="\n")
    wr.writerow(["skill", "count"])
    wr.writerows(rows)
    sha = hashlib.sha256(buf.getvalue().encode("utf-8")).hexdigest()

    return {
        "start": start, "end": end, "postings": n,
        "csv_sha256": sha, "counts": counts,
        "download_seconds": round(t_dl, 4),
        "total_seconds": round(time.perf_counter() - t0, 4),
        "memory_mb": int(context.memory_limit_in_mb),
    }