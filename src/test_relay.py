import io, os, sys, time, json, threading, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_bench, fn_run, fn_handler, fn_relay
BUCKET = {}
fn_relay.put_json = lambda b, k, o: BUCKET.__setitem__(k, json.dumps(o))
fn_relay.get_json = lambda b, k: json.loads(BUCKET[k]) if k in BUCKET else None
class Ctx: memory_limit_in_mb = 1769
def fake_invoke(function, version, payload):
    time.sleep(0.05)
    return json.loads(json.dumps(fn_handler.handler(payload, Ctx()))), 500
fn_run._invoke = fake_invoke
def fake_launch(a, run_id, rp):
    def boot():
        time.sleep(1.5)                                     # "boot"
        w = types.SimpleNamespace(fn=a.fn, bucket=a.bucket, run_prefix=rp, total=a.total, chunks=a.chunks)
        fn_relay.worker(w)
    threading.Thread(target=boot, daemon=True).start()
    return "i-fake"
fn_relay.launch_vm = fake_launch; fn_relay.terminate_vm = lambda i: None
fn_run.EXPECTED_DIR = "/tmp/fnb_expected2"
a = types.SimpleNamespace(fn="gzip", bucket="b", prefix="fnrelay", total=40, chunks=20, lambda_slices=4, lambda_version="3",
    ec2_price=0.0832, vm_share=0.14, type="t3.large", ami="", subnet="", sg="", key="", profile="", timeout=60)
exp = fn_run.reference("gzip", "b", 40)["sha256"]
for m in fn_relay.MODES:
    r = fn_relay.run_one(a, m, 1, exp)
    print(f"{m:8s} hash_ok={r['hash_ok']} lam={r['chunks_lambda']} vm={r['chunks_vm']} boot={r['boot_s']} wall={r['wall_s']}")
