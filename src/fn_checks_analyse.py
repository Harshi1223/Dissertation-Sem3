"""Summarise the overnight checks written by src/fn_checks.py (23-24 Nov 2026, t3.large controller).

    python3 src/fn_checks_analyse.py [checks_dir]        # default results/checks

Prints, and writes results/checks/checks_summary.csv:
  noise  - how often the calibration repeat gives the same pick, and the spread of the two calibration times
  grid   - mean wall time and cost of every EC2 share on the full job; best share in the grid; how the tool's modal pick compares
  serial - serial reference of the 14,000-item job against the Lambda-only run
"""
import csv, json, os, statistics as st, sys
from collections import Counter, defaultdict

D = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "checks")
out = []

def cv(x):
    return st.pstdev(x) / st.mean(x) * 100

for fn in ("sortint", "wcount"):
    R = list(csv.DictReader(open(os.path.join(D, f"noise_{fn}.csv"))))
    e = [float(r["ec2_cal_s"]) for r in R]; l = [float(r["lambda_cal_s"]) for r in R]
    p25 = Counter(r["pick_eps025"] for r in R); p50 = Counter(r["pick_eps050"] for r in R)
    print(f"\n[noise {fn}] {len(R)} repeats, {R[0]['cal_items']} calibration items")
    print(f"  EC2 calibration time  mean {st.mean(e):.3f} s, spread (CV) {cv(e):.1f}%, range {min(e):.2f}-{max(e):.2f}")
    print(f"  Lambda probe time     mean {st.mean(l):.3f} s, spread (CV) {cv(l):.1f}%, range {min(l):.2f}-{max(l):.2f}")
    print(f"  pick at eps 0.25: {dict(p25)}   pick at eps 0.5: {dict(p50)}")
    out.append(dict(check="noise", fn=fn, item="pick eps0.25 modal share", value=p25.most_common(1)[0][0], detail=f"{p25.most_common(1)[0][1]}/{len(R)} repeats"))
    out.append(dict(check="noise", fn=fn, item="pick eps0.5 modal share", value=p50.most_common(1)[0][0], detail=f"{p50.most_common(1)[0][1]}/{len(R)} repeats"))
    out.append(dict(check="noise", fn=fn, item="EC2 calibration CV %", value=round(cv(e), 2), detail=""))
    out.append(dict(check="noise", fn=fn, item="Lambda probe CV %", value=round(cv(l), 2), detail=""))
    modal = {fn: (float(p25.most_common(1)[0][0]), float(p50.most_common(1)[0][0]))}

    G = list(csv.DictReader(open(os.path.join(D, f"grid_{fn}.csv"))))
    assert all(r["hash_ok"] == "True" for r in G)
    W, C = defaultdict(list), defaultdict(list)
    for r in G:
        W[float(r["share"])].append(float(r["wall_s"])); C[float(r["share"])].append(float(r["cost_usd"]))
    mw = {s: st.mean(v) for s, v in W.items()}; mc = {s: st.mean(v) for s, v in C.items()}
    best = min(mw, key=mw.get)
    print(f"\n[grid {fn}] {len(G)} runs ({len(G)//len(W)} repeats x {len(W)} shares), all hashes ok")
    print("  share  wall_s (range over repeats)   cost_usd")
    for s in sorted(mw):
        print(f"  {s:4.2f}  {mw[s]:7.2f}  ({min(W[s]):.2f}-{max(W[s]):.2f})       {mc[s]:.6f}")
    print(f"  fastest share in the grid: {best} ({mw[best]:.2f} s, ${mc[best]:.6f})")
    out.append(dict(check="grid", fn=fn, item="fastest share", value=best, detail=f"{mw[best]:.2f} s"))
    for eps, pick in zip((0.25, 0.5), modal[fn]):
        bound = mw[best] * (1 + eps)
        ok = [s for s in mw if mw[s] <= bound]
        cheapest = min(ok, key=mc.get)
        print(f"  eps {eps}: tool pick {pick} -> {mw[pick]:.2f} s ({(mw[pick]/mw[best]-1)*100:+.1f}% vs fastest), ${mc[pick]:.6f}; "
              f"in bound {mw[pick] <= bound}; cheapest share inside the bound: {cheapest} ({mw[cheapest]:.2f} s, ${mc[cheapest]:.6f}); "
              f"pick cost vs that: {(mc[pick]/mc[cheapest]-1)*100:+.1f}%")
        out.append(dict(check="grid", fn=fn, item=f"eps {eps} pick vs grid", value=pick,
                        detail=f"{mw[pick]:.2f} s ({(mw[pick]/mw[best]-1)*100:+.1f}% vs fastest); in bound {mw[pick] <= bound}; cheapest in bound {cheapest} (cost {(mc[pick]/mc[cheapest]-1)*100:+.1f}% vs it)"))

s = json.load(open(os.path.join(D, "serial_gzip_14000.json")))
print(f"\n[serial] {s['items']} {s['fn']} items: serial reference {s['serial_seconds']} s; Lambda-only ({s['lambda_only_slices']} slices) {s['lambda_only_wall_s']} s")
print(f"  hash match {s['hash_matches_serial']}, all items present {s['all_items_present']}, sha256 {s['serial_sha256'][:16]}...")
out.append(dict(check="serial", fn=s["fn"], item="hash match", value=s["hash_matches_serial"],
                detail=f"serial {s['serial_seconds']} s, Lambda-only {s['lambda_only_wall_s']} s, {s['items']} items"))
with open(os.path.join(D, "checks_summary.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["check", "fn", "item", "value", "detail"], lineterminator="\n"); w.writeheader(); w.writerows(out)
