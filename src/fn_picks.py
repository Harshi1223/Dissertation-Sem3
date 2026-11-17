import os,sys,warnings
import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestRegressor
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc, smartpick_style as sp, cocoa_rule as cr
warnings.filterwarnings("ignore"); fc.DATA=sys.argv[1]; cr.NSL=[0,8]
g=fc.load(); EPS=0.5; out=[]
for wl in "matmul_s,matmul_l,gzip,pyaes,s3xfer,thumb,forkjob,nodejson".split(","):
    gw=g[g.workload==wl].reset_index(drop=True)
    for fam,ty in (("m6i","m6i.large"),("c7i","c7i.large")):
        tr,te=gw[gw.family!=fam],gw[gw.ec2_type==ty].reset_index(drop=True)
        m=RandomForestRegressor(n_estimators=100,n_jobs=-1,random_state=0).fit(tr[sp.cfg],tr.lam_t)
        over=(tr.wall-np.maximum(tr.ec2_t,tr.lam_t)).mean(); cal=te[te.ec2_share==1.0].wall.iloc[0]
        e=te.ec2_share.values*cal; l=m.predict(te[sp.cfg]); k=fc.min_cost(np.maximum(e,l)+over,sp.est_cost(te,e,l),EPS)
        j=sp.oracle(te.wall.values,te.cost.values,EPS)
        out.append((wl,ty,te.ec2_share[k],int(te.lambda_slices[k]),int(te.lambda_memory_mb[k]),round(te.wall[k],1),round(te.cost[k]*1000,2),te.ec2_share[j],round(te.wall.min(),1)))
d=pd.DataFrame(out,columns="fn type share slices mem meas_wall meas_cost_x1000 oracle_share best_wall".split()); print(d.to_string(index=False)); d.to_csv("fn_picks_m6i_c7i.csv",index=False)
