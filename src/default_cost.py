"""Lambda cost of the SplitServe default-allocation runs. Run on the SplitServe VM:
    python3 ~/scripts/default_cost.py
Reads ~/results/spark_default_runs.csv (run,start,end,job_s,hash_ok,vm_exec,lambda_exec)
and writes ~/results/spark_default_cost.csv. Runs are 90 s apart, so each run's Lambda reports fall in its own window.
"""
import csv, os, re, datetime
import boto3
RATE, REQ = 0.0000166667, 0.0000002
H = os.path.expanduser("~")
UTC = datetime.timezone.utc
PAT = re.compile(r"Billed Duration: (\d+) ms\s+Memory Size: (\d+) MB")
rows = []
for r in csv.reader(open(H + "/results/spark_default_runs.csv")):
    f = lambda s: datetime.datetime.fromisoformat(s).replace(tzinfo=UTC)
    rows.append(dict(run=r[0], start=f(r[1]), end=f(r[2]), job=r[3], ok=r[4], vm=r[5], lam=r[6]))
logs = boto3.client("logs", region_name="us-east-1")
t0 = int((min(r["start"] for r in rows) - datetime.timedelta(seconds=10)).timestamp() * 1000)
events, tok = [], None
while True:
    kw = dict(logGroupName="/aws/lambda/splitserve-exec", startTime=t0, filterPattern="REPORT")
    if tok:
        kw["nextToken"] = tok
    resp = logs.filter_log_events(**kw)
    for e in resp["events"]:
        m = PAT.search(e["message"])
        if m:
            ts = datetime.datetime.fromtimestamp(e["timestamp"] / 1000, tz=UTC)
            events.append((ts, int(m.group(1)), int(m.group(2))))
    tok = resp.get("nextToken")
    if not tok:
        break
w = csv.writer(open(H + "/results/spark_default_cost.csv", "w", newline=""))
w.writerow(["run", "start", "end", "job_s", "wall_s", "hash_ok", "vm_exec", "lambda_exec", "lambda_invocations", "lambda_billed_ms", "lambda_gb_s", "lambda_cost_usd"])
for r in rows:
    lo, hi = r["start"] - datetime.timedelta(seconds=5), r["end"] + datetime.timedelta(seconds=85)
    mine = [e for e in events if lo <= e[0] < hi]
    ms = sum(e[1] for e in mine)
    gbs = sum(e[1] / 1000 * e[2] / 1024 for e in mine)
    wall = (r["end"] - r["start"]).total_seconds()
    w.writerow([r["run"], r["start"].isoformat(), r["end"].isoformat(), r["job"], wall, r["ok"], r["vm"], r["lam"],
                len(mine), ms, round(gbs, 3), round(gbs * RATE + len(mine) * REQ, 7)])
    print(f"run {r['run']}: {len(mine)} Lambda reports (expected {r['lam']}), billed {ms} ms")
print("saved ~/results/spark_default_cost.csv")