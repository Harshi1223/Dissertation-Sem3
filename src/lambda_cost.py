"""Lambda cost per Spark run, from CloudWatch REPORT lines. Run on the SplitServe VM:
    python3 ~/scripts/lambda_cost.py
Reads ~/results/spark_runs.csv, writes ~/results/spark_runs_cost.csv.
Lambda executors report AFTER their run ends, so time windows mix runs up. Instead each run that
launched L Lambda executors takes the next L reports in time order (one invocation per executor).
"""
import csv, os, re, datetime, sys
RATE, REQ = 0.0000166667, 0.0000002
HOME = os.path.expanduser("~")
SRC, OUT = HOME + "/results/spark_runs.csv", HOME + "/results/spark_runs_cost.csv"
PAT = re.compile(r"Billed Duration: (\d+) ms\s+Memory Size: (\d+) MB")
UTC = datetime.timezone.utc


def assign(rows, events):
    """rows sorted by start; events = [(ts, billed_ms, mem_mb)] sorted by ts. Returns leftover count."""
    i = 0
    for r in rows:
        r["n"], r["ms"], r["gbs"] = 0, 0, 0.0
        need = int(r["lambda"])
        while need > 0 and i < len(events):
            if events[i][0] < r["start"]:
                i += 1
                continue
            ts, ms, mb = events[i]
            r["n"] += 1; r["ms"] += ms; r["gbs"] += ms / 1000 * mb / 1024
            i += 1; need -= 1
    return len(events) - i


def main():
    rows = list(csv.DictReader(open(SRC)))
    for r in rows:
        end = datetime.datetime.fromisoformat(r["timestamp"]).replace(tzinfo=UTC)
        r["start"] = end - datetime.timedelta(seconds=float(r["wall_s"]) + 2)
    rows = [r for r in rows if r["hash_ok"] == "True"]
    rows.sort(key=lambda r: r["start"])
    import boto3
    logs = boto3.client("logs", region_name="us-east-1")
    t0 = int((rows[0]["start"] - datetime.timedelta(seconds=30)).timestamp() * 1000)
    events, tok = [], None
    while True:
        kw = dict(logGroupName="/aws/lambda/splitserve-exec", startTime=t0, filterPattern="REPORT")
        if tok:
            kw["nextToken"] = tok
        resp = logs.filter_log_events(**kw)
        for e in resp["events"]:
            m = PAT.search(e["message"])
            if m:
                events.append((datetime.datetime.fromtimestamp(e["timestamp"] / 1000, tz=UTC), int(m.group(1)), int(m.group(2))))
        tok = resp.get("nextToken")
        if not tok:
            break
    events.sort(key=lambda x: x[0])
    left = assign(rows, events)
    need = sum(int(r["lambda"]) for r in rows)
    print(f"Lambda executors expected: {need}   REPORT lines found: {len(events)}   unassigned: {left}")
    if left or len(events) < need:
        print("WARNING: counts differ. Wait a minute for CloudWatch to catch up and run again.")
    w = csv.writer(open(OUT, "w", newline=""))
    w.writerow(["timestamp", "vm", "lambda", "partitions", "job_s", "wall_s", "hash_ok", "lambda_invocations", "lambda_billed_ms", "lambda_gb_s", "lambda_cost_usd"])
    for r in rows:
        w.writerow([r["timestamp"], r["vm"], r["lambda"], r["partitions"], r["job_s"], r["wall_s"], r["hash_ok"],
                    r["n"], r["ms"], round(r["gbs"], 3), round(r["gbs"] * RATE + r["n"] * REQ, 7)])
    print("saved", OUT)


if __name__ == "__main__":
    main()