"""Real relay run on a t3.large (Smartpick Sec. 2.2 relay-instances): Lambda starts working at once while a NEW VM
boots; when the VM is ready the work is handed over. Run ON THE CONTROLLER, from the project root:

  python3.11 src/relay_run.py --bucket smartpick-ext-4731ef21 --ami AMI --subnet SUBNET --sg SG --key KEY \
      --profile PROFILE --repeats 3

Job: 80 chunks of 1,250 postings (the x10 job from relay_prepare.py). Modes, shuffled within each round:
  lambda   : 8 concurrent Lambda workers (1769 MB) take chunks from the front; no VM
  vm_cold  : launch a VM, wait until ready, the VM does everything
  static   : VM launched at t=0 with a fixed share of the chunks (no relay); Lambda does the rest
  relay    : Lambda works while the VM boots; at handover the VM takes ALL remaining chunks, Lambda stops (paper)
  keep     : at handover the VM takes a share of the remaining chunks, Lambda keeps working on the rest
EC2 cost = max(60 s, launch -> terminate) x price (per-second billing, 60 s minimum); EBS not counted.
Writes results/relay_runs.csv (resumable) and prints a summary.
"""
import argparse
import base64
import csv
import hashlib
import json
import os
import random
import re
import statistics as st
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor

import boto3
from botocore.exceptions import ClientError

import hybrid_run as hr

MODES = ["lambda", "vm_cold", "static", "relay", "keep"]
FIELDS = ["mode", "rep", "chunks_lambda", "chunks_vm", "boot_s", "lambda_done_s", "wall_s", "ec2_billed_s",
          "ec2_cost_usd", "lambda_billed_ms", "lambda_cost_usd", "total_cost_usd", "hash_ok", "instance_id",
          "timestamp"]


def put_json(bucket, key, obj):
    boto3.client("s3").put_object(Bucket=bucket, Key=key, Body=json.dumps(obj).encode())


def get_json(bucket, key):
    try:
        return json.loads(boto3.client("s3").get_object(Bucket=bucket, Key=key)["Body"].read())
    except ClientError as e:
        if e.response["Error"]["Code"] in ("NoSuchKey", "404"):
            return None
        raise


def launch_vm(a, run_id, rp):
    ud = ("#!/bin/bash\n(sleep 2700; shutdown -h now) &\n"
          "sudo -u ec2-user -H bash -c 'cd /home/ec2-user/smartpick-ext && nohup python3.11 src/relay_worker.py "
          f"--bucket {a.bucket} --run-prefix {rp} --chunks-prefix {a.prefix}/chunks --chunk-size {a.chunk_size} "
          "> /tmp/relay_worker.log 2>&1 &'\n")
    r = boto3.client("ec2", region_name="us-east-1").run_instances(
        ImageId=a.ami, InstanceType=a.type, KeyName=a.key, MinCount=1, MaxCount=1, SubnetId=a.subnet,
        SecurityGroupIds=[a.sg], IamInstanceProfile={"Name": a.profile}, UserData=ud,
        InstanceInitiatedShutdownBehavior="terminate",
        TagSpecifications=[{"ResourceType": "instance",
                            "Tags": [{"Key": "Name", "Value": "relay-worker"}, {"Key": "run", "Value": run_id}]}])
    return r["Instances"][0]["InstanceId"]


def terminate_vm(iid):
    boto3.client("ec2", region_name="us-east-1").terminate_instances(InstanceIds=[iid])


def invoke_chunk(a, i):
    resp = hr.lambda_client().invoke(
        FunctionName=a.function, Qualifier=str(a.lambda_version), LogType="Tail",
        Payload=json.dumps({"bucket": a.bucket, "key": f"{a.prefix}/chunks/chunk_{i:03d}.csv",
                            "start": 0, "end": a.chunk_size, "workload": "skills"}))
    body = json.loads(resp["Payload"].read())
    if resp.get("FunctionError") or "errorMessage" in body:
        raise RuntimeError(f"chunk {i}: {body}")
    log = base64.b64decode(resp["LogResult"]).decode("utf-8", "replace")
    m = re.search(r"Billed Duration: (\d+) ms", log)
    body["billed_ms"] = int(m.group(1)) if m else 0
    return body


def run_one(a, mode, rep, expect):
    run_id = f"{mode}-r{rep}-{int(time.time())}"
    rp = f"{a.prefix}/runs/{run_id}"
    n = a.chunks
    queue, lock = deque(range(n)), threading.Lock()
    st_ = {"vm_chunks": None, "t_ready": None}
    stop_watch = threading.Event()
    lam_results, errors = [], []
    need_vm = mode != "lambda"
    iid, t_launch = None, None

    def assign(ids):                                   # call with the lock held, or before any thread starts
        st_["vm_chunks"] = list(ids)
        put_json(a.bucket, f"{rp}/assign.json", {"chunks": st_["vm_chunks"]})

    def watch():
        while not stop_watch.is_set():
            if get_json(a.bucket, f"{rp}/ready.json") is not None:
                with lock:
                    st_["t_ready"] = time.perf_counter()
                    if mode in ("relay", "keep") and not stop_watch.is_set():
                        if mode == "relay":
                            ids = list(queue)
                            queue.clear()
                        else:
                            k = round(len(queue) * a.vm_share)
                            ids = [queue.pop() for _ in range(k)][::-1]
                        assign(ids)
                return
            time.sleep(0.5)

    def lam_worker():
        while True:
            with lock:
                if not queue:
                    return
                i = queue.popleft()
            try:
                lam_results.append(invoke_chunk(a, i))
            except Exception as e:                      # noqa: BLE001
                errors.append(e)
                return

    t0 = time.perf_counter()
    vm_res, t_term = None, None
    try:
        if need_vm:
            t_launch = time.perf_counter()
            iid = launch_vm(a, run_id, rp)
            if mode == "vm_cold":
                queue.clear()
                assign(range(n))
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
                if st_["vm_chunks"] is None:           # Lambda finished before the VM was ready: nothing to hand over
                    stop_watch.set()
                    st_["vm_chunks"] = []
            if st_["vm_chunks"]:
                end = time.time() + a.timeout
                while vm_res is None:
                    vm_res = get_json(a.bucket, f"{rp}/result.json")
                    if vm_res is None:
                        if time.time() > end:
                            raise TimeoutError("VM result did not appear")
                        time.sleep(0.5)
        wall = time.perf_counter() - t0
    finally:
        stop_watch.set()
        if iid:
            try:
                terminate_vm(iid)
            except Exception as e:                      # noqa: BLE001
                print("!! could not terminate", iid, e, flush=True)
            t_term = time.perf_counter()

    merged, posts = {}, 0
    for r in lam_results + ([vm_res] if vm_res else []):
        posts += r["postings"]
        for s, c in r["counts"].items():
            merged[s] = merged.get(s, 0) + c
    sha = hashlib.sha256(hr.result_csv(merged, "skills").encode("utf-8")).hexdigest()
    billed = sum(r["billed_ms"] for r in lam_results)
    mem = lam_results[0]["memory_mb"] if lam_results else 0
    lam_cost = billed / 1000 * mem / 1024 * hr.PRICE_PER_GB_S + len(lam_results) * hr.PRICE_PER_REQUEST
    ec2_s = max(60.0, t_term - t_launch) if iid else 0.0
    ec2_cost = ec2_s / 3600 * a.ec2_price
    ok = (sha == expect) and posts == n * a.chunk_size
    return {"mode": mode, "rep": rep, "chunks_lambda": len(lam_results), "chunks_vm": len(st_["vm_chunks"] or []),
            "boot_s": round(st_["t_ready"] - t_launch, 2) if st_["t_ready"] and t_launch else "",
            "lambda_done_s": round(t_lam, 2), "wall_s": round(wall, 2), "ec2_billed_s": round(ec2_s, 1),
            "ec2_cost_usd": round(ec2_cost, 6), "lambda_billed_ms": billed, "lambda_cost_usd": round(lam_cost, 6),
            "total_cost_usd": round(ec2_cost + lam_cost, 6), "hash_ok": ok, "instance_id": iid or "",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S")}


def summarise(path):
    rows = list(csv.DictReader(open(path, newline="", encoding="utf-8")))
    print("\nmode        n  boot_s  wall_s   sd    cost_x1000  lam_chunks vm_chunks  hash_ok")
    for m in MODES:
        x = [r for r in rows if r["mode"] == m]
        if not x:
            continue
        w = [float(r["wall_s"]) for r in x]
        c = [float(r["total_cost_usd"]) * 1000 for r in x]
        b = [float(r["boot_s"]) for r in x if r["boot_s"] != ""]
        ok = sum(r["hash_ok"] == "True" for r in x)
        print(f"{m:<10}{len(x):>3}  {st.mean(b) if b else float('nan'):6.1f} {st.mean(w):7.1f} {st.pstdev(w):5.1f}"
              f"  {st.mean(c):9.3f}  {st.mean(float(r['chunks_lambda']) for r in x):9.1f}"
              f" {st.mean(float(r['chunks_vm']) for r in x):8.1f}  {ok}/{len(x)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bucket", required=True)
    ap.add_argument("--prefix", default="relay")
    ap.add_argument("--chunks", type=int, default=80)
    ap.add_argument("--chunk-size", type=int, default=1250)
    ap.add_argument("--lambda-slices", type=int, default=8)
    ap.add_argument("--lambda-version", default="3")
    ap.add_argument("--function", default="smartpick-skillcount")
    ap.add_argument("--ec2-price", type=float, default=0.0832)
    ap.add_argument("--vm-share", type=float, default=0.14, help="share of chunks given to the VM (static, keep)")
    ap.add_argument("--type", default="t3.large")
    ap.add_argument("--ami", required=True)
    ap.add_argument("--subnet", required=True)
    ap.add_argument("--sg", required=True)
    ap.add_argument("--key", required=True)
    ap.add_argument("--profile", required=True)
    ap.add_argument("--modes", default=",".join(MODES))
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--out", default="results/relay_runs.csv")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--timeout", type=int, default=1800)
    a = ap.parse_args()
    modes = [m for m in a.modes.split(",") if m]
    expect = (boto3.client("s3").get_object(Bucket=a.bucket, Key=f"{a.prefix}/expected_sha.txt")["Body"].read()
              .decode().strip())
    done = set()
    new_file = not os.path.exists(a.out)
    if not new_file:
        with open(a.out, newline="", encoding="utf-8") as fh:
            done = {(r["mode"], int(r["rep"])) for r in csv.DictReader(fh)}
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "a", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        if new_file:
            wr.writeheader()
        for rep in range(1, a.repeats + 1):
            order = modes[:]
            random.Random(a.seed + rep).shuffle(order)
            for m in order:
                if (m, rep) in done:
                    continue
                r = run_one(a, m, rep, expect)
                wr.writerow(r)
                fh.flush()
                flag = "" if r["hash_ok"] else "  <-- HASH MISMATCH"
                print(f"rep {rep} {m}: wall {r['wall_s']}s boot {r['boot_s']}s cost ${r['total_cost_usd']}"
                      f" (lambda {r['chunks_lambda']} / vm {r['chunks_vm']} chunks){flag}", flush=True)
    summarise(a.out)


if __name__ == "__main__":
    main()
