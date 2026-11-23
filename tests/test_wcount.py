import io, os, sys, json, time, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import fn_bench, fn_run, fn_handler, fn_auto
import shutil, glob
ROOT = os.path.join(tempfile.gettempdir(), "fake_s3_wc"); shutil.rmtree(ROOT, ignore_errors=True)
class FakeS3:
    def _p(self, Bucket, Key):
        p = os.path.join(ROOT, Bucket, Key); os.makedirs(os.path.dirname(p), exist_ok=True); return p
    def put_object(self, Bucket, Key, Body): open(self._p(Bucket, Key), "wb").write(bytes(Body))
    def get_object(self, Bucket, Key): return {"Body": io.BytesIO(open(self._p(Bucket, Key), "rb").read())}
S3 = FakeS3(); orig = fn_bench.make_ctx
fn_bench.make_ctx = lambda bucket="", tag="t", s3=None, scratch="/tmp": orig(bucket, tag, s3=S3, scratch=scratch)
class Ctx: memory_limit_in_mb = 1769
def fake_invoke(function, version, payload):
    return json.loads(json.dumps(fn_handler.handler(payload, Ctx()))), 1234
fn_run.EXPECTED_DIR = os.path.join(tempfile.gettempdir(), "wc_expected"); fn_run._invoke = fake_invoke
n = 8
t = time.time(); ref = fn_run.reference("wcount", "b", n); print("reference", ref["sha256"][:12], round(time.time() - t, 2), "s")
res = []
for share, sl in ((0.25, 4), (0.0, 3), (1.0, 0), (0.5, 2)):
    r = fn_run.run("wcount", "b", 0.0832, share, sl, "3", "test", 2, n, tag=f"t{share}")
    res.append(r)
    print(f"share {share} slices {sl}: parts {r['parts']} reduce {r['reduce_seconds']}s hash_ok {r['hash_matches_expected']} items {r['items']}/{r['items_expected']}")
assert all(r["hash_matches_expected"] for r in res), "hash differs between splits"
# tampered partial must change the reduce digest
files = sorted(glob.glob(ROOT + "/b/fnbench/mr/t0.5/part_*.json"))
rng = [tuple(map(int, os.path.basename(f)[5:-5].split("_"))) for f in files]
ctx = fn_bench.make_ctx("b", "t0.5")
good = fn_bench.reduce_wcount(ctx, rng)
d = json.load(open(files[0])); d[0][1] += 1; json.dump(d, open(files[0], "w"))
bad = fn_bench.reduce_wcount(ctx, rng)
print("tampered partial detected:", good != bad)
# model: reduce term
cal = {"ec2": (40, 20.0), "lam": (40, 6.0), "red_pp": 0.5}
p = fn_auto.predict(cal, 400, workers=2, slices=8)
p0 = fn_auto.predict({"ec2": (40, 20.0), "lam": (40, 6.0)}, 400, workers=2, slices=8)
print("pred wall s=0.0: %.2f vs %.2f (+%.1f = 8 parts x 0.5)" % (p[0.0][2], p0[0.0][2], p[0.0][2] - p0[0.0][2]))
print("pred wall s=0.2: %.2f vs %.2f (+%.1f = 10 parts x 0.5)" % (p[0.2][2], p0[0.2][2], p[0.2][2] - p0[0.2][2]))
