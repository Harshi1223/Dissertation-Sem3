"""MODELLED energy on the function workloads (CCF coefficients as in energy_model.py; an ESTIMATE, not a measurement).
Usage: python3 -I fn_energy.py <data_dir> [out_dir]
Per function and EC2 type: cheapest configuration within (1+eps) of the best time vs the one with least modelled energy
within the same bound. All instance types here have 2 vCPUs; memory in GiB from the AWS instance pages."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc

OUT = sys.argv[2] if len(sys.argv) > 2 else "."
MEM_GIB = {"t3.large": 8, "t3a.large": 8, "c7i.large": 4, "c7a.large": 4, "m6i.large": 8,
           "c5.large": 4, "c6i.large": 4, "m5.large": 8, "m7i.large": 8, "r6i.large": 16}
W_VCPU = 0.71 + 0.5 * (3.46 - 0.71); W_GB = 0.392; PUE = 1.135; VCPUS = 2
g = fc.load()
g["mem"] = g.ec2_type.map(MEM_GIB)
g["energy"] = ((VCPUS * W_VCPU + g.mem * W_GB) * g.ec2_t / 3600 + g.lambda_slices * (g.lambda_memory_mb / 1792) * W_VCPU * g.lam_t / 3600) * PUE
rows = []
for (wl, t), s in g.groupby(["workload", "ec2_type"]):
    s = s.reset_index(drop=True); w, c, e = s.wall.values, s.cost.values, s.energy.values
    ec2only = fc.find(s, 1.0, 0, 0)
    for eps in (0.25, 0.5, 1.0):
        ok = np.where(w <= (1 + eps) * w.min())[0]
        jc, je = ok[np.argmin(c[ok])], ok[np.argmin(e[ok])]
        rows.append(dict(function=wl, ec2_type=t, eps=eps, same=int(jc == je), energy_change=(e[je] / e[jc] - 1) * 100,
                         cost_change=(c[je] / c[jc] - 1) * 100, cheapest_saves_vs_ec2only=(1 - e[jc] / e[ec2only]) * 100,
                         greenest_saves_vs_ec2only=(1 - e[je] / e[ec2only]) * 100, corr=np.corrcoef(c, e)[0, 1]))
r = pd.DataFrame(rows); os.makedirs(OUT, exist_ok=True); r.to_csv(f"{OUT}/fn_energy_by_case.csv", index=False)
t = r.groupby("eps").agg(cases=("same", "size"), same_pick_pct=("same", lambda x: x.mean() * 100), energy_change=("energy_change", "mean"),
    cost_change=("cost_change", "mean"), cheapest_saves_energy_vs_ec2only=("cheapest_saves_vs_ec2only", "mean"),
    greenest_saves_energy_vs_ec2only=("greenest_saves_vs_ec2only", "mean"), corr_cost_energy=("corr", "mean")).round(2)
t.to_csv(f"{OUT}/fn_energy.csv"); print(t.T.to_string())
print(r.groupby(["function", "eps"]).agg(same=("same", "mean"), e=("energy_change", "mean"), c=("cost_change", "mean")).round(2).unstack().to_string())
