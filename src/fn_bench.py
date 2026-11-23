"""Representative function workloads for the EC2/Lambda split study.

Every function works on numbered work items. process(fn, start, end, ctx) runs items [start, end)
and returns [[item, value], ...]. The value is a short string that does not depend on the machine,
so merging the rows from EC2 and Lambda and hashing the CSV proves that the split gave the right result.

Functions (what they stress, where the idea comes from):
  matmul_s  small float matrix multiply          CPU           FunctionBench "MatMul"
  matmul_l  large float matrix multiply          CPU + memory  FunctionBench "MatMul"
  gzip      write, gzip, read back, gunzip       disk + CPU    FunctionBench "gzip-compression", SeBS "compression"
  pyaes     AES-CTR in pure Python               CPU           FunctionBench "pyaes"
  s3xfer    S3 download then upload              network + I/O FunctionBench "cloud storage download-upload"
  thumb     S3 image download, decode, resize    CPU + I/O     SeBS "thumbnailer"
  forkjob   many short child processes (sha256sum) forking + processes   FunctionBench "linpack"/shell-style, SeBS-style process spawn
  nodejson  JSON serialise/parse/sort in Node.js  CPU + memory, 2nd language   FunctionBench "json-serdes"
  sortint   sort a list of 200,000 integers       CPU + memory   ninth function, added 22 Nov 2026 as an UNSEEN function for the live tool (never used in any grid or model)
  wcount    two-stage word count (map-reduce)     CPU + memory + S3 shuffle + a serial reduce stage   tenth function, added 23 Nov 2026 for limitation 7 (jobs with a shuffle and a final stage)

Matrices hold small whole numbers, so every sum is exact in float64 and does not depend on the BLAS build.
"""
import hashlib
import io
import os
import time
import zlib

# One BLAS thread per process, set before numpy is imported, so EC2 and Lambda are compared per core.
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

IN_PREFIX = "fnbench/in/"
OUT_PREFIX = "fnbench/out/"
S3_OBJECTS = 16          # input objects for s3xfer
S3_OBJECT_BYTES = 2 * 1024 * 1024
IMAGES = 16              # input images for thumb
IMAGE_SIZE = (1600, 1200)
THUMB_SIZE = (128, 96)

# Default number of items per job. Tune with:  python3 src/fn_run.py calibrate --fn NAME
DEFAULT_ITEMS = {"matmul_s": 80000, "matmul_l": 360, "gzip": 700, "pyaes": 2500, "s3xfer": 900, "thumb": 1000,
                 "forkjob": 800, "nodejson": 1100, "sortint": 1000, "wcount": 3000}


def make_ctx(bucket="", tag="t", s3=None, scratch="/tmp"):
    """Context shared by the items: S3 client, bucket, run tag and a scratch directory."""
    if s3 is None and bucket:
        import boto3
        s3 = boto3.client("s3")
    return {"bucket": bucket, "tag": tag, "s3": s3, "scratch": scratch}


def _lcg_bytes(n, seed):
    """Deterministic pseudo-random bytes (no dependence on library versions)."""
    out = bytearray(n)
    x = (seed * 2654435761 + 12345) & 0x7FFFFFFF
    for j in range(n):
        x = (x * 1103515245 + 12345) & 0x7FFFFFFF
        out[j] = (x >> 16) & 0xFF
    return bytes(out)


# ---------------- items ----------------
def _matmul(i, ctx, n):
    import numpy as np
    r = np.arange(n, dtype=np.float64)
    a = (r[:, None] * 31 + r[None, :] * 17 + i * 7) % 10
    b = (r[:, None] * 13 + r[None, :] * 29 + i * 3) % 10
    return str(int((a @ b).sum()))


def item_matmul_s(i, ctx):
    return _matmul(i, ctx, 120)


def item_matmul_l(i, ctx):
    return _matmul(i, ctx, 1500)


def item_gzip(i, ctx):
    import gzip
    base = _lcg_bytes(256 * 1024, i)
    data = base * 8                                  # 2 MB, matches are farther apart than the gzip window
    path = os.path.join(ctx["scratch"], f"fn_{os.getpid()}_{i}.gz")
    with open(path, "wb") as f:
        f.write(gzip.compress(data, 6))
    with open(path, "rb") as f:
        back = gzip.decompress(f.read())
    os.remove(path)
    if back != data:
        raise RuntimeError(f"gzip round trip failed for item {i}")
    return str(zlib.crc32(back))


def item_pyaes(i, ctx):
    import pyaes
    key = bytes((i * 7 + j) % 256 for j in range(16))
    data = bytes((i * 131 + j * 17) % 251 for j in range(16 * 1024))
    aes = pyaes.AESModeOfOperationCTR(key, pyaes.Counter(initial_value=i + 1))
    return hashlib.sha256(aes.encrypt(data)).hexdigest()[:16]


def item_s3xfer(i, ctx):
    k = i % S3_OBJECTS
    body = ctx["s3"].get_object(Bucket=ctx["bucket"], Key=f"{IN_PREFIX}obj_{k}.bin")["Body"].read()
    ctx["s3"].put_object(Bucket=ctx["bucket"], Key=f"{OUT_PREFIX}{ctx['tag']}/{i}.bin", Body=body)
    return str(zlib.crc32(body))


def item_thumb(i, ctx):
    from PIL import Image
    k = i % IMAGES
    body = ctx["s3"].get_object(Bucket=ctx["bucket"], Key=f"{IN_PREFIX}img_{k}.jpg")["Body"].read()
    img = Image.open(io.BytesIO(body)).convert("RGB").resize(THUMB_SIZE, Image.LANCZOS)
    return hashlib.sha256(img.tobytes()).hexdigest()[:16]


FORKS_PER_ITEM = 40


def item_sortint(i, ctx):
    """Generate 200,000 integers with an LCG, sort them, hash every 997th value (machine independent)."""
    x = (i * 2654435761 + 12345) & 0x7FFFFFFF
    vals = []
    for _ in range(200000):
        x = (x * 1103515245 + 12345) & 0x7FFFFFFF
        vals.append(x)
    vals.sort()
    return hashlib.sha256(",".join(map(str, vals[::997])).encode()).hexdigest()[:16]


def item_forkjob(i, ctx):
    """Forking: 40 short child processes per item, each hashes the previous digest plus 4 KB of data."""
    import subprocess
    h = b"seed%d" % i
    data = bytes((i * 31 + j * 7) % 251 for j in range(4096))
    for _ in range(FORKS_PER_ITEM):
        out = subprocess.run(["sha256sum"], input=h + data, capture_output=True, check=True).stdout
        h = out.split()[0]
    return h.decode()[:16]


NODE_JOB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "nodejob.js")


def process_nodejson(start, end):
    """Node.js function: one node process handles the whole range. Needs `node` on the machine."""
    import json
    import subprocess
    out = subprocess.run(["node", NODE_JOB, str(start), str(end)], capture_output=True, check=True).stdout
    return [[int(i), v] for i, v in json.loads(out)]


MR_PREFIX = "fnbench/mr/"
MR_VOCAB = 100000        # distinct words
MR_WORDS = 20000         # words per item


def _wc_counts(i):
    """Word counts of item i: 20,000 words drawn from a 100,000-word vocabulary with an LCG (machine independent)."""
    x = (i * 2654435761 + 12345) & 0x7FFFFFFF
    c = {}
    for _ in range(MR_WORDS):
        x = (x * 1103515245 + 12345) & 0x7FFFFFFF
        w = (x >> 8) % MR_VOCAB
        c[w] = c.get(w, 0) + 1
    return c


def process_wcount(start, end, ctx):
    """Map stage for items [start, end): count words per item, combine them locally, write ONE partial to S3."""
    import json
    total, rows = {}, []
    for i in range(start, end):
        c = _wc_counts(i)
        rows.append([i, str(zlib.crc32(f"{len(c)}:{sum(k * v for k, v in c.items())}".encode()))])
        for k, v in c.items():
            total[k] = total.get(k, 0) + v
    body = json.dumps(sorted(total.items()), separators=(",", ":")).encode()
    ctx["s3"].put_object(Bucket=ctx["bucket"], Key=f"{MR_PREFIX}{ctx['tag']}/part_{start}_{end}.json", Body=body)
    return rows


def reduce_wcount(ctx, ranges):
    """Reduce stage (serial, on the orchestrating machine): read every partial of this run, merge, digest the top 20 words."""
    import json
    from concurrent.futures import ThreadPoolExecutor

    def get(r):
        return json.loads(ctx["s3"].get_object(Bucket=ctx["bucket"], Key=f"{MR_PREFIX}{ctx['tag']}/part_{r[0]}_{r[1]}.json")["Body"].read())
    with ThreadPoolExecutor(max_workers=8) as ex:
        parts = list(ex.map(get, ranges))
    merged = {}
    for p in parts:
        for k, v in p:
            merged[k] = merged.get(k, 0) + v
    top = sorted(merged.items(), key=lambda kv: (-kv[1], kv[0]))[:20]
    return hashlib.sha256(f"{sum(merged.values())}:{len(merged)}:{top}".encode()).hexdigest()[:16]


REDUCERS = {"wcount": reduce_wcount}      # functions with a final stage that runs after all map slices


ITEMS = {"matmul_s": item_matmul_s, "matmul_l": item_matmul_l, "gzip": item_gzip,
         "pyaes": item_pyaes, "s3xfer": item_s3xfer, "thumb": item_thumb,
         "forkjob": item_forkjob, "nodejson": None, "sortint": item_sortint, "wcount": None}
NEEDS_S3_INPUT = {"s3xfer", "thumb"}


def process(fn, start, end, ctx):
    """Run items [start, end) of function fn. Returns [[item, value], ...] in item order."""
    if fn == "nodejson":
        return process_nodejson(start, end)
    if fn == "wcount":
        return process_wcount(start, end, ctx)
    f = ITEMS[fn]
    return [[i, f(i, ctx)] for i in range(start, end)]


def result_csv(rows, extra=None):
    """The CSV text whose hash we check. extra = digest of the reduce stage (functions with a final stage)."""
    return "item,value\n" + "".join(f"{i},{v}\n" for i, v in sorted(rows)) + (f"reduce,{extra}\n" if extra else "")


def result_sha(rows, extra=None):
    return hashlib.sha256(result_csv(rows, extra).encode("utf-8")).hexdigest()


def prepare_inputs(fn, bucket, s3=None):
    """Create the S3 inputs for s3xfer and thumb (deterministic, run once)."""
    ctx = make_ctx(bucket, s3=s3)
    s3 = ctx["s3"]
    if fn == "s3xfer":
        for k in range(S3_OBJECTS):
            body = _lcg_bytes(S3_OBJECT_BYTES, 1000 + k)
            s3.put_object(Bucket=bucket, Key=f"{IN_PREFIX}obj_{k}.bin", Body=body)
    elif fn == "thumb":
        from PIL import Image
        w, h = IMAGE_SIZE
        for k in range(IMAGES):
            row = _lcg_bytes(w * 3, 2000 + k)
            pix = bytearray()
            for y in range(h):
                shift = (y * 5 + k * 11) % 255
                pix += bytes((b + shift) & 0xFF for b in row)
            img = Image.frombytes("RGB", (w, h), bytes(pix))
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=90)
            s3.put_object(Bucket=bucket, Key=f"{IN_PREFIX}img_{k}.jpg", Body=buf.getvalue())
    return fn


def seconds_per_item(fn, ctx, n=5):
    process(fn, 0, 1, ctx)                           # warm-up (loads libraries, starts node)
    t = time.perf_counter()
    process(fn, 0, n, ctx)
    return (time.perf_counter() - t) / n
