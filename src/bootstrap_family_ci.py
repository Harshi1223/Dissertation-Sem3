"""Family-level bootstrap (resample the 10 EC2 families) for the 10%-run equal-budget results.
Run: python src/bootstrap_family_ci.py  -> results/fn_new/fn_equal_budget_family_ci.csv"""
import pandas as pd, numpy as np
d=pd.read_csv('results/fn_new/fn_equal_budget_by_case.csv')
d['fam']=d.ec2_type.str.split('.').str[0]
rng=np.random.default_rng(0); rows=[]
for (m,e),s in d[d.calibration=='10% run'].groupby(['method','eps']):
    fams=s.fam.unique(); g={f:s[s.fam==f] for f in fams}
    out=[]
    for col in ['feasible','regret']:
        v=[]
        for _ in range(10000):
            p=rng.choice(fams,len(fams)); v.append(np.concatenate([g[f][col].values for f in p]).mean())
        lo,hi=np.percentile(v,[2.5,97.5]); out+= [round(s[col].mean(),1),round(lo,1),round(hi,1)]
    rows.append([m,e]+out)
pd.DataFrame(rows,columns=['method','eps','feasible','f_lo','f_hi','regret','r_lo','r_hi']).to_csv('results/fn_new/fn_equal_budget_family_ci.csv',index=False)
print(pd.DataFrame(rows,columns=['method','eps','feasible','f_lo','f_hi','regret','r_lo','r_hi']).to_string())
