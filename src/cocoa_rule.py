"""Cocoa (Oh and Song, IC2E 2021) decision rule, re-implemented from its Section IV, run on the measured grids.

What follows the paper:
  * Inputs (Table II): Ntask, Nmax, T_vm^task, T_sl^task = 1.3 * T_vm^task (SL_overhead default 1.3),
    T_vm_cold = 60 s (default), per-second costs C_vm, C_sl, and a Threshold >= 1.
  * Problem 1: choose (N_sl, N_vm) minimising latency. Pre-stage (first T_vm_cold seconds): only serverless
    runs, N_pre = N_sl * T_cold / T_sl tasks (capped at Ntask). Post-stage: both run, rate = N_sl/T_sl + N_vm/T_vm.
    T_pre = T_cold if N_sl = 0.
  * Problem 2: Target = Threshold * Min_lat; minimise cost = T_total * (N_sl*C_sl + N_vm*C_vm)
    subject to T_total <= Target. (Storage term dropped: no external store here.) The paper uses a MIP;
    the space is tiny, so we enumerate it, which gives the same optimum.
  * No learning, no search, no relay.
Adaptation to our grid (stated openly):
  * Our EC2 side is 2 workers, our Lambda side 0/4/8 slices, so candidates are N_sl in {0,4,8}, N_vm in {0,2}.
  * Cocoa pulls tasks dynamically; our grid fixes a split, so we snap the modelled VM task share to the nearest
    measured share (0,.1,.2,.3,.5,.7,1) and use 1769 MB (1 vCPU) as the closest grid memory to the paper's 2 GB.
  * Inputs: T_vm^task comes from the measured EC2-only run (more generous than the paper, which takes it
    from another predictor). T_sl = 1.3*T_vm as published ('published'), or from the measured Lambda-only
    run ('informed'). 'warm' sets T_cold = 0 because our EC2 workers are already running in the grid.
"""
import glob
import numpy as np
import pandas as pd

LAMBDA_GB_S = 0.0000166667
SHARES = np.array([0, .1, .2, .3, .5, .7, 1.0])
NSL, NVM, MEM = [0, 4, 8], [0, 2], 1769
NTASK = 10000
THRESH = {0.25: 1.25, 0.5: 1.5, 1.0: 2.0}


def cocoa_times(nsl, nvm, tvm, tsl, tcold):
    if nsl == 0:
        return tcold + NTASK * tvm / nvm, 0.0 if nvm == 0 else 1.0
    if nvm == 0:
        return NTASK * tsl / nsl, 0.0
    npre = min(NTASK, nsl * tcold / tsl)
    tpre = NTASK / (nsl / tsl) if npre >= NTASK else tcold
    npost = NTASK - npre
    rate = nsl / tsl + nvm / tvm
    tpost = npost / rate
    share = (npost * (nvm / tvm) / rate) / NTASK
    return tpre + tpost, share


def choose(tvm, tsl, tcold, c_vm_w, thr):
    cands = []
    for nsl in NSL:
        for nvm in NVM:
            if nsl + nvm < 1:
                continue
            t, share = cocoa_times(nsl, nvm, tvm, tsl, tcold)
            cost = t * (nsl * (MEM / 1024) * LAMBDA_GB_S + nvm * c_vm_w)
            cands.append((t, cost, nsl, nvm, share))
    tmin = min(c[0] for c in cands)
    ok = [c for c in cands if c[0] <= thr * tmin]
    return min(ok, key=lambda c: c[1])


def load_all():
    rows = []
    for wl, pats in (("skills", ["results/new/grid_t3*_2026*.csv", "results/new/grid_[cmr]*_2026*.csv", "results/new_v5/grid_v5_*.csv"]),
                     ("tokens", ["results/new/grid_tokens_*_2026*.csv", "results/new_v5/grid_v5tokens_*.csv"])):
        files = sorted(sum((glob.glob(p) for p in pats), []))
        for f in files:
            d = pd.read_csv(f)
            d["workload"] = wl
            rows.append(d)
    df = pd.concat(rows, ignore_index=True)
    return df.groupby(["workload", "ec2_type", "ec2_share", "lambda_slices", "lambda_memory_mb"], as_index=False).agg(
        wall=("wall_seconds", "mean"), cost=("total_cost_usd", "mean"), price=("ec2_price_usd_per_hour", "first"))


def main():
    g = load_all()
    out = []
    for (wl, t), s in g.groupby(["workload", "ec2_type"]):
        s = s.reset_index(drop=True)
        w, c = s["wall"].values, s["cost"].values
        vm_only = s[(s.ec2_share == 1.0) & (s.lambda_slices == 0)]
        sl_only = s[(s.ec2_share == 0.0) & (s.lambda_slices == 8) & (s.lambda_memory_mb == MEM)]
        if vm_only.empty or sl_only.empty:
            continue
        tvm = vm_only["wall"].iloc[0] * 2 / NTASK          # worker-seconds per task
        tsl_meas = sl_only["wall"].iloc[0] * 8 / NTASK
        c_vm_w = s["price"].iloc[0] / 3600 / 2            # $ per second per worker
        for variant, tsl, tcold in (("published", 1.3 * tvm, 60.0), ("informed", tsl_meas, 60.0),
                                    ("warm", 1.3 * tvm, 0.0)):
            for eps, thr in THRESH.items():
                _, _, nsl, nvm, share = choose(tvm, tsl, tcold, c_vm_w, thr)
                sh = SHARES[np.argmin(abs(SHARES - share))]
                if nsl == 0:
                    q = (s.ec2_share == 1.0) & (s.lambda_slices == 0)
                elif nvm == 0:
                    q = (s.ec2_share == 0.0) & (s.lambda_slices == nsl) & (s.lambda_memory_mb == MEM)
                else:
                    q = (s.ec2_share == sh) & (s.lambda_slices == nsl) & (s.lambda_memory_mb == MEM)
                if not q.any():
                    continue
                k = s.index[q][0]
                ok = np.where(w <= (1 + eps) * w.min())[0]
                j = ok[np.argmin(c[ok])]
                out.append((wl, t, variant, eps, nsl, nvm, sh, w[k], c[k] * 1000,
                            max(0, w[k] / ((1 + eps) * w.min()) - 1) * 100, (c[k] / c[j] - 1) * 100))
    r = pd.DataFrame(out, columns=["workload", "ec2_type", "variant", "eps", "n_sl", "n_vm", "share",
                                   "wall_s", "cost_x1000", "overrun_%", "cost_regret_%"])
    r.to_csv("results/cocoa_rule.csv", index=False)
    print("Chosen mix (most common) and mean outcome per workload / variant / eps")
    print(r.groupby(["workload", "variant", "eps"]).agg(
        types=("ec2_type", "count"), n_sl=("n_sl", "mean"), share=("share", "mean"), wall_s=("wall_s", "mean"),
        cost_x1000=("cost_x1000", "mean"), overrun=("overrun_%", "mean"),
        regret=("cost_regret_%", "mean")).round(2).to_string())


if __name__ == "__main__":
    main()