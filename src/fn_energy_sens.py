"""Sensitivity of the MODELLED energy result to the coefficients. Scenarios change the CPU watt figure and the memory watt
figure; does the greenest pick differ from the cheapest pick, and by how much, under each? Usage: python3 fn_energy_sens.py <data_dir> [out_dir]"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc
OUT = sys.argv[2] if len(sys.argv) > 2 else "."
MEM_GIB = {"t3.large": 8, "t3a.large": 8, "c7i.large": 4, "c7a.large": 4, "m6i.large": 8,
           "c5.large": 4, "c6i.large": 4, "m5.large": 8, "m7i.large": 8, "r6i.large": 16}
BASE_V = 0.71 + 0.5 * (3.46 - 0.71); BASE_G = 0.392; PUE = 1.135; VCPUS = 2
SCEN = {"base": (BASE_V, BASE_G), "CPU idle (0.71 W)": (0.71, BASE_G), "CPU full (3.46 W)": (3.46, BASE_G),
        "CPU -50%": (BASE_V * .5, BASE_G), "CPU +50%": (BASE_V * 1.5, BASE_G),
        "memory -50%": (BASE_V, BASE_G * .5), "memory +50%": (BASE_V, BASE_G * 1.5),
        "CPU -50%, memory +50%": (BASE_V * .5, BASE_G * 1.5), "CPU +50%, memory -50%": (BASE_V * 1.5, BASE_G * .5)}
g = fc.load(); g["mem"] = g.ec2_type.map(MEM_GIB)
rows = []
for name, (wv, wg) in SCEN.items():
    g["energy"] = ((VCPUS * wv + g.mem * wg) * g.ec2_t / 3600 + g.lambda_slices * (g.lambda_memory_mb / 1792) * wv * g.lam_t / 3600) * PUE
    for (wl, t), s in g.groupby(["workload", "ec2_type"]):
        s = s.reset_index(drop=True); w, c, e = s.wall.values, s.cost.values, s.energy.values
        ec2only = fc.find(s, 1.0, 0, 0)
        for eps in (0.25, 0.5, 1.0):
            ok = np.where(w <= (1 + eps) * w.min())[0]
            jc, je = ok[np.argmin(c[ok])], ok[np.argmin(e[ok])]
            rows.append(dict(scenario=name, eps=eps, same=int(jc == je), energy_change=(e[je] / e[jc] - 1) * 100,
                             cheapest_saves=(1 - e[jc] / e[ec2only]) * 100, greenest_saves=(1 - e[je] / e[ec2only]) * 100))
r = pd.DataFrame(rows)
t = r.groupby(["eps", "scenario"], sort=False).agg(cases=("same", "size"), same_pick_pct=("same", lambda x: x.mean() * 100),
    greenest_extra_saving_pct=("energy_change", lambda x: -x.mean()), cheapest_saves_vs_ec2only=("cheapest_saves", "mean"),
    greenest_saves_vs_ec2only=("greenest_saves", "mean")).round(1)
os.makedirs(OUT, exist_ok=True); t.to_csv(f"{OUT}/fn_energy_sensitivity.csv"); print(t.to_string())
