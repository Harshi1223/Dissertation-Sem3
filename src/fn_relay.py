"""Relay run for the function workloads (same protocol and modes as relay_run.py, Smartpick Sec. 2.2).
Lambda starts at once while a NEW VM boots; when the VM is ready the work is handed over.
The job is cut into --chunks contiguous item ranges. Modes, shuffled within each round:
  lambda   : 8 Lambda workers take chunks from the front; no VM
  vm_cold  : launch a VM, wait until ready, the VM does everything
  static   : VM launched at t=0 with a fixed share of the chunks (no relay); Lambda does the rest
  relay    : Lambda works while the VM boots; at handover the VM takes ALL remaining chunks, Lambda stops
  keep     : at handover the VM takes a share of the remaining chunks, Lambda keeps working on the rest
EC2 cost = max(60 s, launch -> terminate) x price (EBS not counted). Boot time INCLUDES the user-data script (package installs,
code download from S3, start of the worker). The image is whatever --ami says: with the project image (ami-08049081755f6d4e1) boots were
12 to 33 s; with ami-0c230065b91270bc6 (17 Nov runs) 64 to 89 s.

Commands (run on the controller, project root):
  python3.11 src/fn_relay.py run --fn gzip --bucket B --ami A --subnet S --sg G --key K --profile P --repeats 2
  python3.11 src/fn_relay.py worker --fn gzip --bucket B --run-prefix P --total T --chunks N   (started by the VM itself)
"""
import argparse, csv, hashlib, json, multiprocessing as mp, os, random, statistics as st, sys, threading, time
from collections import deque
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_bench, fn_run

MODES = ["lambda", "vm_cold", "static", "relay", "keep"]
FIELDS = ["fn", "mode", "rep", "chunks_lambda", "chunks_vm", "boot_s", "lambda_done_s", "wall_s", "ec2_billed_s",
          "ec2_cost_usd", "lambda_billed_ms", "lambda_cost_usd", "total_cost_usd", "hash_ok", "instance_id", "timestamp"]


# ---------- S3 / EC2 helpers (replaced in tests) ----------
def put_json(bucket, key, obj):
    import boto3
    boto3.client("s3").put_object(Bucket=bucket, Key=key, Body=json.dumps(obj).encode())


def get_json(bucket, key):
    import boto3
    from botocore.exceptions import ClientError
    try:
        return json.loads(boto3.client("s3").get_object(Bucket=bucket, Key=key)["Body"].read())
    except ClientError as e:
        if e.response["Error"]["Code"] in ("NoSuchKey", "404"):
            return None
        raise


def launch_vm(a, run_id, rp):
    import boto3
    pre = getattr(a, "prebaked", False)
    code = getattr(a, "code_tgz", "fn_code3.tgz")
    lines = ["#!/bin/bash", "exec > /var/log/relay_boot.log 2>&1", "(sleep 2400; shutdown -h now) &",
             "export AWS_DEFAULT_REGION=us-east-1"]
    if not pre:                                             # plain image: install the software at boot
        lines.append("dnf install -y python3.11 python3.11-pip tar nodejs")
    lines += ["mkdir -p /root/w && cd /root/w", f"aws s3 cp s3://{a.bucket}/{code} . && tar xzf {code}"]
    if not pre:
        lines.append("python3.11 -m pip install numpy==1.26.4 Pillow==10.4.0 pyaes==1.6.1 boto3")
    lines += [f"python3.11 src/fn_relay.py worker --fn {a.fn} --bucket {a.bucket} --run-prefix {rp} "
              f"--total {a.total} --chunks {a.chunks}", "shutdown -h now", ""]
    ud = "\n".join(lines)
    r = boto3.client("ec2", region_name="us-east-1").run_instances(
        ImageId=a.ami, InstanceType=a.type, KeyName=a.key, MinCount=1, MaxCount=1, SubnetId=a.subnet,
        SecurityGroupIds=[a.sg], IamInstanceProfile={"Name": a.profile}, UserData=ud,
        InstanceInitiatedShutdownBehavior="terminate",
        TagSpecifications=[{"ResourceType": "instance",
                            "Tags": [{"Key": "Name", "Value": f"fn-relay-{a.fn}"}, {"Key": "run", "Value": run_id}]}])
    return r["Instances"][0]["InstanceId"]


def terminate_vm(iid):
    import boto3
    boto3.client("ec2", region_name="us-east-1").terminate_instances(InstanceIds=[iid])


def chunk_ranges(total, n):
    size = -(-total // n)
    return [(i * size, min((i + 1) * size, total)) for i in range(n) if i * size < total]


# ---------- worker (runs on the new VM) ----------
def worker(a):
    ranges = chunk_ranges(a.total, a.chunks)
    pool = mp.Pool(os.cpu_count() or 1)
    ctx_ok = fn_bench.make_ctx(a.bucket, "relay")                # loads boto3 / libraries before we say "ready"
    if a.fn == "nodejson":
        fn_bench.process_nodejson(0, 1)
    put_json(a.bucket, f"{a.run_prefix}/ready.json", {"t": time.time()})
    assign = None
    end = time.time() + 1500
    while assign is None and time.time() < end:
        assign = get_json(a.bucket, f"{a.run_prefix}/assign.json")
        if assign is None:
            time.sleep(0.5)
    ids = (assign or {}).get("chunks", [])
    if ids:
        parts = pool.map(fn_run.ec2_task, [(a.fn, ranges[i][0], ranges[i][1], a.bucket, "relay") for i in ids])
        put_json(a.bucket, f"{a.run_prefix}/result.json", {"rows": [r for p in parts for r in p["rows"]]})
    pool.close()


# ---------- orchestrator ----------
def run_one(a, mode, rep, expect):
    run_id = f"{a.fn}-{mode}-r{rep}-{int(time.time())}"
    rp = f"{a.prefix}/{a.fn}/runs/{run_id}"
    ranges = chunk_ranges(a.total, a.chunks)
    n = len(ranges)
    queue, lock = deque(range(n)), threading.Lock()
    S = {"vm_chunks": None, "t_ready": None}
    stop = threading.Event()
    lam, errors = [], []
    need_vm = mode != "lambda"
    iid, t_launch = None, None

    def assign(ids):
        S["vm_chunks"] = list(ids)
        put_json(a.bucket, f"{rp}/assign.json", {"chunks": S["vm_chunks"]})

    def watch():
        while not stop.is_set():
            if get_json(a.bucket, f"{rp}/ready.json") is not None:
                with lock:
                    S["t_ready"] = time.perf_counter()
                    if mode in ("relay", "keep") and not stop.is_set():
                        if mode == "relay":
                            ids = list(queue); queue.clear()
                        else:
                            k = round(len(queue) * a.vm_share)
                            ids = [queue.pop() for _ in range(k)][::-1]
                        assign(ids)
                return
            time.sleep(0.5)

    def call(i):
        s, e = ranges[i]
        body, billed = fn_run._invoke(fn_run.lambda_for(a.fn), a.lambda_version,
                                      {"fn": a.fn, "start": s, "end": e, "bucket": a.bucket, "tag": "relay"})
        body["billed_ms"] = billed
        return body

    def lam_worker():
        while True:
            with lock:
                if not queue:
                    return
                i = queue.popleft()
            try:
                lam.append(call(i))
            except Exception as ex:                            # noqa: BLE001
                errors.append(ex); return

    t0 = time.perf_counter(); vm_res = None; t_term = None; wall = 0
    try:
        if need_vm:
            t_launch = time.perf_counter()
            iid = launch_vm(a, run_id, rp)
            if mode == "vm_cold":
                queue.clear(); assign(range(n))
            elif mode == "static":
                k = round(n * a.vm_share)
                assign([queue.pop() for _ in range(k)][::-1])
            threading.Thread(target=watch, daemon=True).start()
        if queue:
            with ThreadPoolExecutor(a.lambda_slices) as ex:
                list(ex.map(lambda _: lam_worker(), range(a.lambda_slices)))
        t_lam = time.perf_counter() - t0
        if errors:
            raise errors[0]
        if need_vm:
            with lock:
                if S["vm_chunks"] is None:
                    stop.set(); S["vm_chunks"] = []
            if S["vm_chunks"]:
                end = time.time() + a.timeout
                while vm_res is None:
                    vm_res = get_json(a.bucket, f"{rp}/result.json")
                    if vm_res is None:
                        if time.time() > end:
                            raise TimeoutError("VM result did not appear")
                        time.sleep(0.5)
        wall = time.perf_counter() - t0
    finally:
        stop.set()
        if iid:
            try:
                terminate_vm(iid)
            except Exception as ex:                            # noqa: BLE001
                print("!! could not terminate", iid, ex, flush=True)
            t_term = time.perf_counter()
    rows = [r for p in lam for r in p["rows"]] + (vm_res["rows"] if vm_res else [])
    sha = fn_bench.result_sha(rows)
    complete = sorted(r[0] for r in rows) == list(range(a.total))
    billed = sum(r["billed_ms"] for r in lam)
    mem = lam[0]["memory_mb"] if lam else 0
    lam_cost = billed / 1000 * mem / 1024 * fn_run.PRICE_PER_GB_S + len(lam) * fn_run.PRICE_PER_REQUEST
    ec2_s = max(60.0, t_term - t_launch) if iid else 0.0
    ec2_cost = ec2_s / 3600 * a.ec2_price
    return {"fn": a.fn, "mode": mode, "rep": rep, "chunks_lambda": len(lam), "chunks_vm": len(S["vm_chunks"] or []),
            "boot_s": round(S["t_ready"] - t_launch, 2) if S["t_ready"] and t_launch else "",
            "lambda_done_s": round(t_lam, 2), "wall_s": round(wall, 2), "ec2_billed_s": round(ec2_s, 1),
            "ec2_cost_usd": round(ec2_cost, 6), "lambda_billed_ms": billed, "lambda_cost_usd": round(lam_cost, 6),
            "total_cost_usd": round(ec2_cost + lam_cost, 6), "hash_ok": (sha == expect and complete) if expect else complete,
            "instance_id": iid or "", "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"), "_sha": sha if complete else "INCOMPLETE"}


def summarise(path):
    rows = list(csv.DictReader(open(path, newline="", encoding="utf-8")))
    print("\nmode        n  boot_s  wall_s   sd    cost_x1000  lam_chunks vm_chunks  hash_ok")
    for m in MODES:
        x = [r for r in rows if r["mode"] == m]
        if not x:
            continue
        w = [float(r["wall_s"]) for r in x]; c = [float(r["total_cost_usd"]) * 1000 for r in x]
        b = [float(r["boot_s"]) for r in x if r["boot_s"] != ""]
        print(f"{m:<10}{len(x):>3}  {st.mean(b) if b else float('nan'):6.1f} {st.mean(w):7.1f} {st.pstdev(w):5.1f}"
              f"  {st.mean(c):9.3f}  {st.mean(float(r['chunks_lambda']) for r in x):9.1f}"
              f" {st.mean(float(r['chunks_vm']) for r in x):8.1f}  {sum(r['hash_ok'] == 'True' for r in x)}/{len(x)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("run", "worker"))
    ap.add_argument("--fn", required=True, choices=sorted(fn_bench.ITEMS))
    ap.add_argument("--bucket", required=True)
    ap.add_argument("--prefix", default="fnrelay")
    ap.add_argument("--run-prefix", default="")
    ap.add_argument("--total", type=int, default=0)
    ap.add_argument("--chunks", type=int, default=40)
    ap.add_argument("--lambda-slices", type=int, default=8)
    ap.add_argument("--lambda-version", default="3")
    ap.add_argument("--ec2-price", type=float, default=0.0832)
    ap.add_argument("--vm-share", type=float, default=0.14)
    ap.add_argument("--type", default="t3.large")
    ap.add_argument("--ami", default=""); ap.add_argument("--subnet", default=""); ap.add_argument("--sg", default="")
    ap.add_argument("--key", default=""); ap.add_argument("--profile", default="")
    ap.add_argument("--modes", default=",".join(MODES))
    ap.add_argument("--repeats", type=int, default=2)
    ap.add_argument("--out", default="")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--prebaked", action="store_true", help="the image already has python3.11, nodejs and the libraries: skip the installs")
    ap.add_argument("--code-tgz", default="fn_code3.tgz", help="code package in the bucket")
    a = ap.parse_args()
    a.total = a.total or fn_bench.DEFAULT_ITEMS[a.fn]
    if a.cmd == "worker":
        return worker(a)
    a.out = a.out or f"results/fn_relay_{a.fn}.csv"
    expect = fn_run.load_expected(a.fn, a.total)
    if expect is None:      # big job: a serial reference would take too long; every run must give the SAME hash
        print("no stored reference for this size: the first run sets the hash, every later run must match it", flush=True)
    modes = [m for m in a.modes.split(",") if m]
    done = set(); new_file = not os.path.exists(a.out)
    if not new_file:
        with open(a.out, newline="", encoding="utf-8") as fh:
            done = {(r["mode"], int(r["rep"])) for r in csv.DictReader(fh)}
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "a", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        if new_file:
            wr.writeheader()
        for rep in range(1, a.repeats + 1):
            order = modes[:]; random.Random(a.seed + rep).shuffle(order)
            for m in order:
                if (m, rep) in done:
                    continue
                r = run_one(a, m, rep, expect)
                if expect is None and r["_sha"] != "INCOMPLETE":
                    expect = r["_sha"]; r["hash_ok"] = True
                r.pop("_sha", None)
                wr.writerow(r); fh.flush()
                print(f"{a.fn} rep {rep} {m}: wall {r['wall_s']}s boot {r['boot_s']}s cost ${r['total_cost_usd']} "
                      f"(lambda {r['chunks_lambda']} / vm {r['chunks_vm']}){'' if r['hash_ok'] else '  <-- HASH MISMATCH'}", flush=True)
    summarise(a.out)


if __name__ == "__main__":
    main()
