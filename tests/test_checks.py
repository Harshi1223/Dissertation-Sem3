import io, os, sys, json, tempfile, shutil, csv
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import fn_bench, fn_run, fn_handler, fn_auto, fn_checks
ROOT = os.path.join(tempfile.gettempdir(), "fake_s3_chk"); shutil.rmtree(ROOT, ignore_errors=True)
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
fn_run.EXPECTED_DIR = os.path.join(tempfile.gettempdir(), "chk_expected"); shutil.rmtree(fn_run.EXPECTED_DIR, ignore_errors=True)
fn_run._invoke = fake_invoke
OUT = os.path.join(tempfile.gettempdir(), "chk_out"); shutil.rmtree(OUT, ignore_errors=True)
base = ["--bucket", "b", "--ec2-price", "0.0832", "--ec2-type", "test"]

# small jobs so the test runs in seconds
fn_bench.DEFAULT_ITEMS["wcount"] = 40
fn_bench.DEFAULT_ITEMS["sortint"] = 20
fn_run.reference("wcount", "b", 40); fn_run.reference("sortint", "b", 20)

# noise: 3 repeats, then a restart must add nothing
p = os.path.join(OUT, "noise.csv")
fn_checks.main(["noise", "--fn", "sortint", "--reps", "3", "--out", p] + base)
rows = list(csv.DictReader(open(p)))
assert len(rows) == 3 and all(float(r["pick_eps025"]) in fn_auto.SHARES for r in rows), rows
fn_checks.main(["noise", "--fn", "sortint", "--reps", "3", "--out", p] + base)
assert len(list(csv.DictReader(open(p)))) == 3, "restart repeated finished repeats"
fn_checks.main(["noise", "--fn", "wcount", "--reps", "2", "--out", p] + base)       # reduce stage path (red_pp)
rows = list(csv.DictReader(open(p)))
assert len(rows) == 5 and float(rows[-1]["red_pp"]) >= 0
print("noise ok:", [(r["fn"], r["pick_eps025"]) for r in rows])

# grid: every share once per repeat, all hashes ok, restart adds nothing
p = os.path.join(OUT, "grid.csv")
fn_checks.main(["grid", "--fn", "wcount", "--reps", "2", "--out", p] + base)
rows = list(csv.DictReader(open(p)))
assert len(rows) == 2 * len(fn_auto.SHARES), len(rows)
assert all(r["hash_ok"] == "True" for r in rows), [r for r in rows if r["hash_ok"] != "True"]
assert {r["share"] for r in rows} == {str(s) for s in fn_auto.SHARES}
fn_checks.main(["grid", "--fn", "wcount", "--reps", "2", "--out", p] + base)
assert len(list(csv.DictReader(open(p)))) == len(rows)
orders = [[r["share"] for r in rows if r["rep"] == k] for k in ("1", "2")]
assert orders[0] != orders[1], "shares not shuffled between repeats"
print("grid ok:", len(rows), "rows, shuffled")

# grid must refuse a job without a stored reference
try:
    fn_checks.main(["grid", "--fn", "gzip", "--reps", "1", "--total", "5", "--out", os.path.join(OUT, "g2.csv")] + base)
    raise AssertionError("grid ran without a reference")
except SystemExit as e:
    assert "reference" in str(e)

# serial: reference then Lambda-only with many slices must give the same hash
p = os.path.join(OUT, "serial.json")
fn_checks.main(["serial", "--fn", "gzip", "--total", "30", "--serial-slices", "6", "--out", p] + base)
d = json.load(open(p))
assert d["hash_matches_serial"] is True and d["all_items_present"] and d["lambda_only_slices"] == 6, d
assert d["serial_sha256"] == d["lambda_only_sha256"]
print("serial ok:", d["serial_sha256"][:12], "== lambda-only", d["lambda_only_sha256"][:12])
print("ALL OK")
