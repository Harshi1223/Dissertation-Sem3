import os,sys,time,warnings
import numpy as np
from sklearn.ensemble import RandomForestRegressor
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc, smartpick_style as sp, cocoa_rule as cr
warnings.filterwarnings("ignore"); fc.DATA=sys.argv[1]; cr.NSL=[0,8]
g=fc.load(); wl="gzip"; gw=g[g.workload==wl].reset_index(drop=True)
tr=gw[gw.family!="c6i"]; te=gw[gw.ec2_type=="c6i.large"].reset_index(drop=True)
t0=time.perf_counter(); m=RandomForestRegressor(n_estimators=100,n_jobs=-1,random_state=0).fit(tr[sp.cfg],tr["lam_t"]); t_train=time.perf_counter()-t0
cal=te[te.ec2_share==1.0].wall.iloc[0]
def formula():
    e=te.ec2_share.values*cal; l=m.predict(te[sp.cfg]); t=np.maximum(e,l)+0.3; c=sp.est_cost(te,e,l); return fc.min_cost(t,c,0.5)
t0=time.perf_counter(); [formula() for _ in range(20)]; t_f=(time.perf_counter()-t0)/20
pt=RandomForestRegressor(n_estimators=100,n_jobs=-1,random_state=0).fit(tr[sp.cfg],tr["wall"]).predict(te[sp.cfg])
t0=time.perf_counter(); [sp.bayes_search(te[sp.cfg].values.astype(float),pt,np.random.default_rng(i)) for i in range(5)]; t_bo=(time.perf_counter()-t0)/5
print(f"candidates per decision: {len(te)}"); print(f"train RF once (offline): {t_train:.2f}s"); print(f"decide, ours: {t_f*1000:.1f} ms"); print(f"decide, Smartpick-style BO search: {t_bo*1000:.0f} ms")
