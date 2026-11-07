"""Smartpick components added for the fidelity study (run from the project root, python src/smartpick_extras.py).

  2.10  training-data expansion: ~100 measured rows expanded about 10x by +/-5% perturbation (paper Sec. 5),
        compared with the same 100 rows unexpanded and with the full measured grid.
  2.11  Eq. 4 knob sweep epsilon = 0 .. 0.8 (paper Sec. 6.4): Smartpick selector against the
        cheapest-within-time-bound rule with a hardware-aware RF, both against the exhaustive best.
  2.12  query-similarity matching: workload descriptor vector + cosine similarity (paper Sec. 4.2 uses SQL
        metadata, which does not apply to our jobs), tested on the held-out tokens workload.
Leave-one-family-out throughout, so the held-out hardware is unseen.
"""
import json
import warnings
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
import smartpick_style as sp
import workload_transfer as wt

warnings.filterwarnings("ignore")
OUT = "results/new_analysis/"


def mape(y, p):
    return float(np.mean(np.abs(p - y) / np.maximum(y, 1e-9)) * 100)


def expand(df, rng, factor=10, jitter=0.05):
    reps = []
    for _ in range(factor):
        d = df.copy()
        for c in ("wall", "ec2_t", "lam_t"):
            d[c] = d[c] * rng.uniform(1 - jitter, 1 + jitter, len(d))
        reps.append(d)
    return pd.concat(reps, ignore_index=True)


def part_2_10(g, n_raw=100, seeds=5):
    rows = []
    for fam in sorted(g["family"].unique()):
        tr, te = g[g["family"] != fam], g[g["family"] == fam]
        for fs_name, cols in (("config features", sp.cfg), ("hardware features", sp.HW)):
            for seed in range(seeds):
                rng = np.random.default_rng(seed)
                raw = tr.sample(n=min(n_raw, len(tr)), random_state=seed)
                variants = {"100 rows": raw, "100 rows x10 (+/-5%)": expand(raw, rng), "full grid": tr}
                for v, d in variants.items():
                    m = RandomForestRegressor(n_estimators=100, random_state=seed).fit(d[cols], d["wall"])
                    rows.append((fam, fs_name, v, seed, mape(te["wall"].values, m.predict(te[cols]))))
    r = pd.DataFrame(rows, columns=["family", "features", "training data", "seed", "wall_mape"])
    s = r.groupby(["features", "training data"])["wall_mape"].agg(["mean", "std"]).round(2)
    r.to_csv(OUT + "augmentation_by_family.csv", index=False)
    s.to_csv(OUT + "augmentation_summary.csv")
    print("2.10 time MAPE %, mean over held-out families and seeds\n", s.to_string())


def part_2_11(g, eps_grid=None):
    eps_grid = eps_grid if eps_grid is not None else [round(x, 1) for x in np.arange(0, 0.81, 0.1)]
    rng = np.random.default_rng(0)
    rows = []
    for fam in sorted(g["family"].unique()):
        tr = g[g["family"] != fam]
        te = g[g["family"] == fam].reset_index(drop=True)
        fit = lambda cols, y: RandomForestRegressor(n_estimators=100, random_state=0).fit(tr[cols], tr[y])
        mods = {c: {y: fit(cols, y) for y in ("wall", "ec2_t", "lam_t")}
                for c, cols in (("cfg", sp.cfg), ("hw", sp.HW))}
        for t in te["ec2_type"].unique():
            s = te[te["ec2_type"] == t].reset_index(drop=True)
            w, c = s["wall"].values, s["cost"].values
            pc = {k: {y: m[y].predict(s[sp.cfg if k == "cfg" else sp.HW]) for y in m} for k, m in mods.items()}
            tried = sp.bayes_search(s[sp.cfg].values.astype(float), pc["cfg"]["wall"], rng)
            ec_cfg = sp.est_cost(s, pc["cfg"]["ec2_t"], pc["cfg"]["lam_t"])
            ec_hw = sp.est_cost(s, pc["hw"]["ec2_t"], pc["hw"]["lam_t"])
            for eps in eps_grid:
                j = sp.oracle(w, c, eps)
                picks = {"Smartpick (RF + GP/PI + Eq. 4)": tried[sp.eq4(pc["cfg"]["wall"][tried], ec_cfg[tried], eps)],
                         "Cheapest within bound (hardware RF)": wt.min_cost(pc["hw"]["wall"], ec_hw, eps)}
                for name, k in picks.items():
                    over = max(0.0, w[k] / ((1 + eps) * w.min()) - 1) * 100
                    rows.append((fam, t, name, eps, w[k], c[k] * 1000, over, (c[k] / c[j] - 1) * 100))
    r = pd.DataFrame(rows, columns=["family", "ec2_type", "method", "eps", "wall_s", "cost_x1000", "overrun_pct", "cost_regret_pct"])
    r.to_csv(OUT + "eps_sweep_by_type.csv", index=False)
    s = r.groupby(["method", "eps"])[["wall_s", "cost_x1000", "overrun_pct", "cost_regret_pct"]].mean().round(3)
    s.to_csv(OUT + "eps_sweep_summary.csv")
    print("2.11 epsilon sweep, mean over held-out types\n", s.to_string())


def descriptor(name):
    """4-vector like Smartpick's (tables, columns, subqueries, map tasks): input bytes, patterns searched per
    posting, distinct output keys, stages. Measured from the job inputs and outputs."""
    import os
    size = os.path.getsize("data/sample_postings.csv")
    if name == "skills":
        n_pat = sum(1 for x in open("data/skills.txt", encoding="utf-8") if x.strip() and not x.startswith("#"))
        keys = n_pat
    else:
        n_pat = 1
        keys = json.load(open("results/token_summary.json"))["distinct_tokens"]
    return np.array([np.log10(size), np.log10(n_pat), np.log10(keys), 1.0])


def cosine(a, b):
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))


def part_2_12(g):
    """Alien-workload handling: tokens is unknown to a model trained on skills. Compare picking the tokens
    configuration (a) from the matched known workload's best configuration, (b) the all-EC2 default."""
    known = {"skills": descriptor("skills")}
    alien = descriptor("tokens")
    sims = {k: cosine(alien, v) for k, v in known.items()}
    match = max(sims, key=sims.get)
    print("2.12 similarity of tokens to known workloads:", {k: round(v, 4) for k, v in sims.items()}, "-> matched:", match)
    tk = wt.load_tokens()
    sk = g.copy()
    rows = []
    for eps in (0.25, 0.5, 1.0):
        for t in sorted(tk["ec2_type"].unique()):
            s_tk = tk[tk["ec2_type"] == t].reset_index(drop=True)
            s_sk = sk[sk["ec2_type"] == t].reset_index(drop=True)
            w, c = s_tk["wall"].values, s_tk["cost"].values
            j = sp.oracle(w, c, eps)
            ks = wt.min_cost(s_sk["wall"].values, s_sk["cost"].values, eps)      # matched workload's pick
            key = lambda r: (r.ec2_share, r.lambda_slices, r.lambda_memory_mb)
            pick = s_sk.iloc[ks]
            m = s_tk[(s_tk.ec2_share == pick.ec2_share) & (s_tk.lambda_slices == pick.lambda_slices) &
                     (s_tk.lambda_memory_mb == pick.lambda_memory_mb)].index[0]
            d = s_tk[(s_tk.ec2_share == 1.0)].index[0]
            for name, k in (("matched skills pick", m), ("all-EC2 default", d)):
                over = max(0.0, w[k] / ((1 + eps) * w.min()) - 1) * 100
                rows.append((t, eps, name, w[k], c[k] * 1e6, over, (c[k] / c[j] - 1) * 100))
    r = pd.DataFrame(rows, columns=["ec2_type", "eps", "choice", "wall_s", "cost_x1e6", "overrun_pct", "cost_regret_pct"])
    r.to_csv(OUT + "similarity_transfer.csv", index=False)
    s = r.groupby(["choice", "eps"])[["wall_s", "cost_x1e6", "overrun_pct", "cost_regret_pct"]].mean().round(2)
    print(s.to_string())


NEW_TYPES = ["c7i.large", "c7a.large", "c8i.large", "r6i.large"]


def part_2_9(g):
    """Train on the original 10 types, predict the 4 later families (unseen hardware, unseen families)."""
    tr = g[~g["ec2_type"].isin(NEW_TYPES)]
    te = g[g["ec2_type"].isin(NEW_TYPES)].reset_index(drop=True)
    rng = np.random.default_rng(0)
    rows, err = [], []
    for name, cols in (("config-only RF (Smartpick)", sp.cfg), ("hardware-aware RF", sp.HW)):
        m = {y: RandomForestRegressor(n_estimators=100, random_state=0).fit(tr[cols], tr[y]) for y in ("wall", "ec2_t", "lam_t")}
        for t in NEW_TYPES:
            s = te[te["ec2_type"] == t].reset_index(drop=True)
            pw, pe, pl = (m[y].predict(s[cols]) for y in ("wall", "ec2_t", "lam_t"))
            ec = sp.est_cost(s, pe, pl)
            w, c = s["wall"].values, s["cost"].values
            err.append((name, t, mape(w, pw), mape(c, ec)))
            tried = sp.bayes_search(s[sp.cfg].values.astype(float), pw, rng)
            for eps in (0.25, 0.5, 1.0):
                j = sp.oracle(w, c, eps)
                for sel, k in (("Eq. 4 searched", tried[sp.eq4(pw[tried], ec[tried], eps)]), ("cheapest within bound", wt.min_cost(pw, ec, eps))):
                    over = max(0.0, w[k] / ((1 + eps) * w.min()) - 1) * 100
                    rows.append((name, sel, t, eps, over, (c[k] / c[j] - 1) * 100))
    e = pd.DataFrame(err, columns=["model", "ec2_type", "wall_mape", "est_cost_mape"])
    r = pd.DataFrame(rows, columns=["model", "selector", "ec2_type", "eps", "overrun_pct", "cost_regret_pct"])
    e.to_csv(OUT + "train10_predict4_error.csv", index=False)
    r.to_csv(OUT + "train10_predict4_selection.csv", index=False)
    print("2.9 train on 10 types, predict c7i/c7a/c8i/r6i")
    print(e.round(1).to_string(index=False))
    print(r.groupby(["model", "selector", "eps"])[["overrun_pct", "cost_regret_pct"]].mean().round(1).to_string())


if __name__ == "__main__":
    import os
    os.makedirs(OUT, exist_ok=True)
    g = sp.load()
    part_2_10(g)
    part_2_11(g)
    part_2_12(g)
    part_2_9(g)
