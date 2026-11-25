"""Contention test (Diego: test the failure mode; change ONE variable at a time).  Run on the controller from ~/auto:

    python3.11 src/fn_contention.py run --fn gzip --bucket B --ec2-price 0.0832 --ec2-type t3.large \
        --hybrid-share 0.30 --levels 1,2,4 --reps 3 --out contention/gzip_runs.csv
    python3.11 src/fn_contention.py analyse --in contention/gzip_runs.csv --out contention/gzip_summary.csv

Control variable: N, the number of jobs started at the same moment on the SAME instance (1, 2, 4). Everything else is fixed:
function, items, instance, Lambda memory (1769 MB, 8 slices), reference hash. Three arms, each run at every N:
    ec2     share 1.0  (all work on the instance: shows how the VM side saturates)
    lambda  share 0.0  (all work on Lambda: shows whether Lambda-side concurrency matters)
    hybrid  share --hybrid-share  (the split the tool chose at N = 1)
Order of the N levels is shuffled inside each repetition so that time of day does not line up with N.
Each job is a separate `fn_run.py run` process, started together; a batch ends when all N jobs have finished.
Recorded per job: wall time, EC2-part and Lambda-part time, Lambda cost, hash check. Cost per job counts the VM once per batch
(instance price x batch wall time / N) so that N jobs sharing one VM are not billed N times for the same VM seconds.
Hypotheses (written before running): ec2 arm: time per job grows about in proportion to N once the VM cores are shared; lambda arm: stays within
10% of N = 1 (8N slices is far below the default account concurrency); hybrid arm: moves with the EC2 part, so for N >= 2 the pick exceeds its
(1 + epsilon) bound. Against these: if hybrid time at N = 4 stays within 25% of N = 1, contention does not hurt on this instance and we say so.
Limits: one instance type (2 vCPU t3.large, burstable), one function, N up to 4, jobs identical and started together (a burst, not a ramp).
"""
import argparse, csv, json, os, random, subprocess, sys, tempfile, time
import numpy as np

ARMS = {"ec2": 1.0, "lambda": 0.0}
FIELDS = ["arm", "share", "N", "rep", "job", "wall_s", "ec2_part_s", "lambda_part_s", "lambda_cost_usd", "hash_ok",
          "batch_wall_s", "batch_cost_per_job_usd", "exit_code"]


def one_batch(runner, a, share, n):
    tmp = tempfile.mkdtemp(prefix="cont_")
    procs, t0 = [], time.perf_counter()
    for j in range(n):
        out = os.path.join(tmp, f"j{j}.json")
        cmd = [sys.executable, runner, "run", "--fn", a.fn, "--bucket", a.bucket, "--ec2-price", str(a.ec2_price),
               "--ec2-type", a.ec2_type, "--ec2-share", str(share), "--lambda-slices", "8", "--lambda-version", "3",
               "--out", out]
        procs.append((out, subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)))
    res = []
    for out, p in procs:
        err = p.communicate()[1]
        d = json.load(open(out)) if os.path.exists(out) else {}
        res.append((d, p.returncode, err.decode()[-300:] if p.returncode else ""))
    return res, time.perf_counter() - t0


def run(a):
    rng = random.Random(a.seed)
    levels = [int(x) for x in a.levels.split(",")]
    arms = {"ec2": 1.0, "lambda": 0.0, "hybrid": a.hybrid_share}
    plan = []
    for arm, share in arms.items():
        for rep in range(1, a.reps + 1):
            order = levels[:]; rng.shuffle(order)
            plan += [(arm, share, n, rep) for n in order]
    print(f"{len(plan)} batches, {sum(p[2] for p in plan)} jobs")
    if a.dry_run:
        for p in plan: print(p)
        return
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, FIELDS); w.writeheader()
        for arm, share, n, rep in plan:
            res, batch = one_batch(a.runner, a, share, n)
            lam = sum(d.get("lambda_cost_usd", 0.0) for d, _, _ in res)
            per_job = (a.ec2_price / 3600 * batch + lam) / n
            for j, (d, rc, err) in enumerate(res, 1):
                w.writerow(dict(arm=arm, share=share, N=n, rep=rep, job=j, wall_s=d.get("wall_seconds"),
                                ec2_part_s=d.get("ec2_part_seconds"), lambda_part_s=d.get("lambda_part_seconds"),
                                lambda_cost_usd=d.get("lambda_cost_usd"), hash_ok=d.get("hash_matches_expected"),
                                batch_wall_s=round(batch, 3), batch_cost_per_job_usd=round(per_job, 6), exit_code=rc))
                if rc: print(f"  job failed (arm {arm}, N {n}, rep {rep}): {err}")
            f.flush()
            print(f"{arm:6s} N={n} rep={rep}: batch {batch:6.1f} s, mean job "
                  f"{np.mean([d.get('wall_seconds', np.nan) for d, _, _ in res]):6.1f} s", flush=True)
            time.sleep(a.pause)


def analyse(a):
    import pandas as pd
    d = pd.read_csv(a.inp)
    ok = d[d.exit_code == 0]
    rng = np.random.default_rng(0)
    rows = []
    for arm in ["ec2", "lambda", "hybrid"]:
        base = ok[(ok.arm == arm) & (ok.N == 1)].wall_s.mean()
        for n in sorted(ok.N.unique()):
            x = ok[(ok.arm == arm) & (ok.N == n)]
            if x.empty: continue
            v = x.wall_s.values
            b = [rng.choice(v, len(v)).mean() / base for _ in range(2000)]
            allj = d[(d.arm == arm) & (d.N == n)]
            rows.append(dict(arm=arm, N=n, jobs=len(allj), failed_jobs=int((allj.exit_code != 0).sum()),
                             hash_not_ok=int((allj.hash_ok != True).sum()), mean_wall_s=round(v.mean(), 2),
                             inflation_vs_N1=round(v.mean() / base, 2),
                             inflation_ci95=f"[{np.percentile(b, 2.5):.2f}, {np.percentile(b, 97.5):.2f}]",
                             cost_per_job_usd=round(x.batch_cost_per_job_usd.mean(), 5)))
    s = pd.DataFrame(rows); s.to_csv(a.out, index=False); print(s.to_string(index=False))


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--fn", required=True); r.add_argument("--bucket", default="")
    r.add_argument("--ec2-price", type=float, required=True); r.add_argument("--ec2-type", required=True)
    r.add_argument("--hybrid-share", type=float, required=True)
    r.add_argument("--levels", default="1,2,4"); r.add_argument("--reps", type=int, default=3)
    r.add_argument("--pause", type=float, default=20.0); r.add_argument("--seed", type=int, default=7)
    r.add_argument("--runner", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "fn_run.py"))
    r.add_argument("--out", required=True); r.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("analyse"); s.add_argument("--in", dest="inp", required=True); s.add_argument("--out", required=True)
    a = ap.parse_args()
    run(a) if a.cmd == "run" else analyse(a)


if __name__ == "__main__":
    main()
