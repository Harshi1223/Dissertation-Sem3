"""AWS Lambda handler for the function workloads (one deployment serves every function).

Event: {"fn": "gzip", "start": 0, "end": 40, "bucket": "...", "tag": "run1"}
Returns the rows [[item, value], ...] for items [start, end) plus timing and the memory size.
"""
import time

import fn_bench


def handler(event, context):
    t0 = time.perf_counter()
    ctx = fn_bench.make_ctx(event.get("bucket", ""), event.get("tag", "t"))
    start, end = int(event["start"]), int(event["end"])
    rows = fn_bench.process(event["fn"], start, end, ctx)
    return {"fn": event["fn"], "start": start, "end": end, "items": len(rows), "rows": rows,
            "total_seconds": round(time.perf_counter() - t0, 4),
            "memory_mb": int(context.memory_limit_in_mb)}
