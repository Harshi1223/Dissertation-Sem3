"""Smartpick algorithm (Mohapatra and Oh, Middleware 2023) re-implemented on the measured grid.

What follows the paper (Sec. 3.1, 3.3):
  * Random Forest regressor predicts completion TIME only.
  * Bayesian optimiser: Gaussian-process surrogate, Probability-of-Improvement acquisition,
    objective = -(predicted time); stop when the best predicted time has not improved by
    at least 1% over 10 consecutive searches.
  * Cost is NOT predicted: it comes from a cost model (VM price x time + serverless GB-s x time).
  * Epsilon knob (Eq. 4): among searched candidates, take the largest estimated time that is
    <= T_best*(1+eps) and whose estimated cost is <= C_best (cost of the best-time candidate).
Not reproduced: relay-instances, query-similarity matching, retraining trigger.
"""
import glob
import warnings
import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.ensemble import RandomForestRegressor
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import Matern, WhiteKernel, ConstantKernel

warnings.filterwarnings("ignore")
LAMBDA_USD_PER_GB_S = 0.0000166667   # same as hybrid_run.py
LAMBDA_USD_PER_REQUEST = 0.0000002
cfg = ["ec2_share", "lambda_slices", "lambda_memory_mb"]
HW = cfg + ["mem_gib", "cpu_year", "amd", "burstable", "price_hr"]
EPS = [0.25, 0.5, 1.0]
STOP_RUNS, STOP_GAIN, N_INIT = 10, 0.01, 3


def est_cost(d, t_vm, t_sl):
    """Paper form: nVM*t_vm*C_vm + nSL*t_sl*C_sl, with t_vm / t_sl the predicted EC2-part and
    Lambda-part times (the runner bills EC2 for its own part and Lambda per slice)."""
    vm = d["price_hr"].values / 3600.0 * np.maximum(t_vm, 0)
    n_sl = d["lambda_slices"].values
    sl = n_sl * (d["lambda_memory_mb"].values / 1024.0) * np.maximum(t_sl, 0) * LAMBDA_USD_PER_GB_S \
        + n_sl * LAMBDA_USD_PER_REQUEST
    return vm + sl


def bayes_search(X, t_pred, rng):
    """GP + PI over a discrete candidate set; returns the evaluated indices (in order)."""
    n = len(X)
    Xs = (X - X.mean(0)) / (X.std(0) + 1e-9)
    done = list(rng.choice(n, size=min(N_INIT, n), replace=False))
    best = t_pred[done].min()
    stale = 0
    while len(done) < n and stale < STOP_RUNS:
        y = -t_pred[done]
        kernel = ConstantKernel(1.0) * Matern(length_scale=1.0, nu=2.5) + WhiteKernel(1e-3)
        gp = GaussianProcessRegressor(kernel=kernel, normalize_y=True, random_state=0)
        gp.fit(Xs[done], y)
        rest = np.array([i for i in range(n) if i not in done])
        mu, sd = gp.predict(Xs[rest], return_std=True)
        f_best = (-t_pred[done]).max()
        pi = norm.cdf((mu - f_best) / np.maximum(sd, 1e-9))
        nxt = int(rest[np.argmax(pi)])
        done.append(nxt)
        new_best = t_pred[done].min()
        stale = 0 if new_best < best * (1 - STOP_GAIN) else stale + 1
        best = min(best, new_best)
    return np.array(done)


def eq4(t, c, eps):
    """Paper Eq. 4 on the searched candidates."""
    i_best = int(np.argmin(t))
    ok = np.where((t <= t[i_best] * (1 + eps)) & (c <= c[i_best]))[0]
    return int(ok[np.argmax(t[ok])])


def oracle(w, c, eps):
    ok = np.where(w <= (1 + eps) * w.min())[0]
    return int(ok[np.argmin(c[ok])])


def load():
    files = sorted(glob.glob("results/new/grid_t3*_2026*.csv") + glob.glob("results/new/grid_[cmr]*_2026*.csv") + glob.glob("results/new_v5/grid_v5_*.csv"))
    df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    g = df.groupby(["ec2_type"] + cfg, as_index=False).agg(
        wall=("wall_seconds", "mean"), cost=("total_cost_usd", "mean"),
        ec2_t=("ec2_part_seconds", "mean"), lam_t=("lambda_part_seconds", "mean"))
    g = g.merge(pd.read_csv("data/instance_features.csv"), on="ec2_type", how="left")
    assert g["mem_gib"].notna().all(), "instance type missing from instance_features.csv"
    g["family"] = g["ec2_type"].str.split(".").str[0]
    return g


def main():
    g = load()
    rng = np.random.default_rng(0)
    methods = {"Smartpick algorithm (config features)": cfg,
               "Smartpick algorithm + hardware features": HW}
    rows, corr = [], []
    for fam in sorted(g["family"].unique()):
        tr = g[g["family"] != fam]
        te = g[g["family"] == fam].reset_index(drop=True)
        for name, cols in methods.items():
            fit = lambda y: RandomForestRegressor(n_estimators=100, random_state=0).fit(tr[cols], tr[y])
            te["pt"] = fit("wall").predict(te[cols])
            te["pe"] = fit("ec2_t").predict(te[cols])
            te["pl"] = fit("lam_t").predict(te[cols])
            for t in te["ec2_type"].unique():
                s = te[te["ec2_type"] == t].reset_index(drop=True)
                w, c = s["wall"].values, s["cost"].values
                pt = s["pt"].values
                ec = est_cost(s, s["pe"].values, s["pl"].values)
                if name.endswith("(config features)"):
                    corr.append(pd.Series(ec).corr(pd.Series(c), method="spearman"))
                tried = bayes_search(s[cols].values.astype(float), pt, rng)
                for eps in EPS:
                    k = tried[eq4(pt[tried], ec[tried], eps)]
                    j = oracle(w, c, eps)
                    over = max(0.0, w[k] / ((1 + eps) * w.min()) - 1) * 100
                    rows.append((name, eps, w[k], c[k] * 1000, over, (c[k] / c[j] - 1) * 100, len(tried)))
    r = pd.DataFrame(rows, columns=["method", "eps", "wall_s", "cost_x1000", "overrun_%", "cost_regret_%", "searches"])
    print("Cost-model sanity: mean Spearman(estimated cost, measured cost) = %.2f" % np.nanmean(corr))
    print(r.groupby(["method", "eps"])[["wall_s", "cost_x1000", "overrun_%", "cost_regret_%", "searches"]]
          .mean().round(3).to_string())


if __name__ == "__main__":
    main()