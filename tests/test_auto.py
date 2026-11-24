import io, os, sys, time, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import fn_bench, fn_run, fn_handler, fn_auto
class Ctx: memory_limit_in_mb = 1769
def fake_invoke(function, version, payload):
    time.sleep(0.02)
    return json.loads(json.dumps(fn_handler.handler(payload, Ctx()))), 500
fn_run._invoke = fake_invoke
fn_run.EXPECTED_DIR = "/tmp/fnb_expected_auto"
fn_bench.DEFAULT_ITEMS["gzip"] = 400
fn_run.reference("gzip", "b", 400)
rep = fn_auto.main(["--fn", "gzip", "--bucket", "b", "--ec2-price", "0.0832", "--eps", "0.5", "--compare", "--rerun"])
assert rep["run"]["hash_matches_expected"] is True
try:
    fn_auto.main(["--fn", "nope", "--bucket", "b", "--ec2-price", "0.1"])
except SystemExit as e:
    print("unknown function refused:", e)
