"""Modelled relay-instances (Smartpick Sec. 2.2/4.3): Lambda works while a NEW VM boots, then hands over.
This is a MODEL built from your measured rates, not a measurement. Run from the project root:
    python src\\relay_model.py            (uses the paper's 55 s boot time and a few alternatives)
    python src\\relay_model.py 38         (add your own measured boot time in seconds)
Job size: your measured job is short (about 8-11 s on Lambda), shorter than a VM boot, so relay cannot matter.
The model therefore also scales the job by a factor F (more input, same Lambda slices): F = 1, 10, 50.
Assumes work scales linearly with input.

Work is normalised to 1 job. From the grid, per EC2 type:
    T_e  = measured all-EC2 time          -> EC2 rate  = 1 / (T_e - o)
    T_L  = measured all-Lambda time for the chosen slices/memory (Lambda does not depend on EC2 type)
                                          -> Lambda rate = 1 / (T_L - o)
    o    = fixed overhead (mean of wall - max(EC2 part, Lambda part) over the grid)
Scenarios, with the VM becoming usable after B seconds (billed from boot):
    VM only (cold)   : wait B, then everything on the VM
    hybrid, no relay : static split chosen to balance the two rates; the EC2 share cannot start before B
    hybrid, relay    : Lambda works during [0, B]; the VM then takes all remaining work
    all-Lambda       : no VM
    relay (paper)    : Lambda stops at the handover; the VM finishes alone
    relay + keep     : Lambda keeps working after the handover, together with the VM (fastest possible)
    relay + adaptive : after the handover only k of the Lambda slices keep going; k is chosen to
                       minimise cost while staying within (1 + EPS) of the fastest time (the epsilon knob)
"""
import sys
import numpy as np
import pandas as pd
import smartpick_style as sp

SLICES, MEM = 8, 1769
FS = [1, 10, 50]
EPS = 0.25
REQ, RATE = sp.LAMBDA_USD_PER_REQUEST, sp.LAMBDA_USD_PER_GB_S


def lam_cost(sl, mem, busy_s):
    return sl * (mem / 1024.0) * busy_s * RATE + sl * REQ


def main():
    Bs = [30, 55, 90, 120]
    if len(sys.argv) > 1:
        Bs = sorted(set(Bs + [float(sys.argv[1])]))
    g = sp.load()
    feat = pd.read_csv("data/instance_features.csv").set_index("ec2_type")
    T_L = g[(g.ec2_share == 0.0) & (g.lambda_slices == SLICES) & (g.lambda_memory_mb == MEM)]["wall"].mean()
    rows = []
    for t, d in g.groupby("ec2_type"):
        price = feat.loc[t, "price_hr"] / 3600.0
        o = (d["wall"] - np.maximum(d["ec2_t"], d["lam_t"])).mean()
        T_e0 = d[d.ec2_share == 1.0]["wall"].mean()
        for F in FS:
            T_e, T_Lf = o + F * (T_e0 - o), o + F * (T_L - o)
            rE, rL = 1.0 / (T_e - o), 1.0 / (T_Lf - o)
            s_ = rE / (rE + rL)                      # balanced static EC2 share
            for B in Bs:
                rows.append((t, F, B, "VM only (cold)", B + T_e, price * (B + T_e - o)))
                lam_part, ec2_part = (1 - s_) * (T_Lf - o), s_ * (T_e - o)
                wall = max(lam_part, B + ec2_part) + o
                rows.append((t, F, B, "hybrid, no relay", wall, price * (B + ec2_part) + lam_cost(SLICES, MEM, lam_part)))
                if B * rL >= 1:
                    wall, ec2_s, lam_s = T_Lf, 0.0, T_Lf - o
                else:
                    rem = 1 - B * rL
                    wall, ec2_s, lam_s = B + rem / rE + o, B + rem / rE, B
                rows.append((t, F, B, "relay (paper)", wall, price * ec2_s + lam_cost(SLICES, MEM, lam_s)))
                if B * rL >= 1:
                    rows.append((t, F, B, "relay + keep", T_Lf, lam_cost(SLICES, MEM, T_Lf - o)))
                    rows.append((t, F, B, "relay + adaptive", T_Lf, lam_cost(SLICES, MEM, T_Lf - o)))
                else:
                    rem = 1 - B * rL
                    opts = []
                    for k in range(0, SLICES + 1):
                        rate = rE + rL * k / SLICES
                        tail = rem / rate
                        w = B + tail + o
                        c = price * (B + tail) + lam_cost(SLICES, MEM, B) + (k * (MEM / 1024.0) * tail * RATE + k * REQ * 0)
                        opts.append((k, w, c))
                    keep = opts[-1]
                    rows.append((t, F, B, "relay + keep", keep[1], keep[2]))
                    best = min(opts, key=lambda x: x[2] if x[1] <= opts[-1][1] * (1 + EPS) else 1e9)
                    rows.append((t, F, B, "relay + adaptive", best[1], best[2]))
                rows.append((t, F, B, "all-Lambda", T_Lf, lam_cost(SLICES, MEM, T_Lf - o)))
    r = pd.DataFrame(rows, columns=["type", "job_scale", "boot_s", "scenario", "wall_s", "cost"])
    r["cost_x1000"] = r["cost"] * 1000
    for F in FS:
        m = r[r.job_scale == F].groupby(["boot_s", "scenario"])[["wall_s", "cost_x1000"]].mean().round(3)
        print(f"\nJob scale x{F:g} (VM-only job would take about {r[(r.job_scale == F) & (r.scenario == 'VM only (cold)') & (r.boot_s == Bs[0])].wall_s.mean() - Bs[0]:.0f} s once the VM is up)")
        print(m.to_string())
    print("\nVersus VM-only cold start and versus hybrid without relay (mean over types, %; negative = relay better):")
    for F in FS:
        for B in Bs:
            q = r[(r.job_scale == F) & (r.boot_s == B)]
            ref = q[q.scenario == "VM only (cold)"].groupby("type")[["wall_s", "cost"]].mean()
            nr = q[q.scenario == "hybrid, no relay"].groupby("type")[["wall_s", "cost"]].mean()
            for name in ("relay (paper)", "relay + keep", "relay + adaptive"):
                b_ = q[q.scenario == name].groupby("type")[["wall_s", "cost"]].mean()
                print(f"  job x{F:<3g} boot {B:>4.0f}s {name:17s} vs cold VM: time {((b_.wall_s / ref.wall_s - 1) * 100).mean():+7.1f} cost {((b_.cost / ref.cost - 1) * 100).mean():+7.1f}"
                      f" | vs hybrid no relay: time {((b_.wall_s / nr.wall_s - 1) * 100).mean():+7.1f} cost {((b_.cost / nr.cost - 1) * 100).mean():+7.1f}")
    r.to_csv("results/relay_model.csv", index=False)
    print("\nsaved results/relay_model.csv")


if __name__ == "__main__":
    main()