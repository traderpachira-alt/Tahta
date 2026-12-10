import sys, json, pickle, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,'scripts')
from indicators import rma, true_range
prices=pickle.load(open('prices.pkl','rb'))
S=json.load(open('bout4/data/summary.json')); TIER={s['t']:s.get('idx') for s in S['stocks']}
COST=0.002; MAXH=60; RS=(3,5)
def run_trade(h,lo,c,t,entry,stop,R):
    risk=entry-stop; tp=entry+R*risk; cr=COST*entry/risk
    for j in range(t+1,min(len(c),t+1+MAXH)):
        if lo[j]<=stop: return -1-cr,'stop',j
        if h[j]>=tp: return R-cr,'tp',j
    j=min(len(c),t+1+MAXH)-1
    if j==len(c)-1 and j<t+MAXH: return None,'open',j
    return (c[j]-entry)/risk-cr,'time',j
rows=[]; rnd=[]; rng=np.random.default_rng(0)
for sym,df in prices.items():
    tier=TIER.get(sym)
    if sym=='XU100' or tier not in ('30','50','100','TÜM') or len(df)<300: continue
    o,h,lo,c,v=(df[k].to_numpy(float) for k in ('Open','High','Low','Close','Volume')); n=len(c)
    atr=rma(true_range(h,lo,c),14); turn=pd.Series(c*v).rolling(20).mean().to_numpy()
    for t in range(210,n-1):
        if not turn[t]>=20e6: continue
        a,b=t-2,t-1; body1=o[a]-c[a]
        if not (c[a]<o[a] and body1>=0.5*atr[a]): continue
        if not (abs(c[b]-o[b])<=0.3*body1): continue
        if not (c[t]>o[t] and c[t]>h[a]): continue
        low3=min(lo[a],lo[b],lo[t]); entry=c[t]; stop=low3*0.999
        if not (0.005<=(entry-stop)/entry<=0.15): continue
        rec=dict(tier=tier,sym=sym,d=df.index[t],y=df.index[t].year,lab=v[t]>=2*np.mean(v[t-20:t]))
        rec['riskp']=(entry-stop)/entry
        for R in RS:
            rec[f'r{R}'],rec[f'st{R}'],jx=run_trade(h,lo,c,t,entry,stop,R); rec[f'x{R}']=df.index[jx]
        rows.append(rec)
    cand=[t for t in range(210,n-1) if turn[t]>=20e6]
    for t in (rng.choice(cand,size=min(60,len(cand)),replace=False) if cand else []):
        entry=c[t]; stop=min(lo[t-2],lo[t-1],lo[t])*0.999
        if not (0.005<=(entry-stop)/entry<=0.15): continue
        rec=dict(tier=tier)
        for R in RS: rec[f'r{R}']=run_trade(h,lo,c,t,entry,stop,R)[0]
        rnd.append(rec)
pd.DataFrame(rows).to_pickle('tiers.pkl'); pd.DataFrame(rnd).to_pickle('tiers_rnd.pkl')
