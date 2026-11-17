import io, os, sys, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_bench, fn_run, fn_handler

class FakeS3:
    def __init__(self): self.d = {}
    def put_object(self, Bucket, Key, Body): self.d[(Bucket, Key)] = bytes(Body)
    def get_object(self, Bucket, Key): return {"Body": io.BytesIO(self.d[(Bucket, Key)])}
S3 = FakeS3()
orig = fn_bench.make_ctx
fn_bench.make_ctx = lambda bucket="", tag="t", s3=None, scratch="/tmp": orig(bucket, tag, s3=S3, scratch=scratch)

class Ctx: memory_limit_in_mb = 1769
def fake_invoke(function, version, payload):
    if payload["fn"] == "nodejson":     # the real Lambda runs index.js; test it with node directly
        import subprocess
        out = subprocess.run(["node", "-e", "require('./index.js').handler(%s,{memoryLimitInMB:'1769'}).then(r=>process.stdout.write(JSON.stringify(r)))" % json.dumps(payload)],
                             capture_output=True, check=True, cwd=os.path.dirname(os.path.abspath(__file__))).stdout
        return json.loads(out), 1234
    body = fn_handler.handler(payload, Ctx())
    return json.loads(json.dumps(body)), 1234
fn_run.EXPECTED_DIR = "/tmp/fnb_expected"
fn_run._invoke = fake_invoke

SIZES = {"matmul_s": 120, "matmul_l": 12, "gzip": 12, "pyaes": 24, "s3xfer": 16, "thumb": 8, "forkjob": 12, "nodejson": 8}
for fn, n in SIZES.items():
    if fn in fn_bench.NEEDS_S3_INPUT:
        t = time.time(); fn_bench.prepare_inputs(fn, "b", s3=S3); prep = time.time() - t
    ref = fn_run.reference(fn, "b", n)
    r1 = fn_run.run(fn, "b", 0.0832, 0.25, 4, "3", "test", 2, n)
    r2 = fn_run.run(fn, "b", 0.0832, 0.0, 3, "5", "test", 2, n)
    r3 = fn_run.run(fn, "b", 0.0832, 1.0, 0, "3", "test", 2, n)
    s = fn_bench.seconds_per_item(fn, fn_bench.make_ctx("b", "cal"), 3)
    ok = all(r["hash_matches_expected"] for r in (r1, r2, r3)) and all(r["all_items_present"] for r in (r1, r2, r3))
    print(f"{fn:9s} n={n:4d} ref={ref['sha256'][:10]} hashes_ok={ok} sec/item={s:.4f} "
          f"split(ec2 {r1['ec2_workers']}w, lam {r1['lambda_slices']}) wall={r1['wall_seconds']}s")
# a wrong result must be caught
rows = fn_bench.process("gzip", 0, 4, fn_bench.make_ctx("b", "x")); rows[2][1] = "123"
print("tampered row detected:", fn_bench.result_sha(rows) != fn_run.load_expected("gzip", 4) if fn_run.load_expected("gzip", 4) else "n/a")
