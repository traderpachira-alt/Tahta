import sys, json, pickle, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,'scripts')
from indicators import rma, true_range
prices=pickle.load(open('prices.pkl','rb'))
S=json.load(open('bout4/data/summary.json')); TIER={s['t']:s.get('idx') for s in S['stocks']}
COST=0.002; MAXH=60; RS=(3,5)
def run_trade(h,lo,c,t,entry,stop,R):
    risk=entry-stop; tp=entry+R*risk; cr=COST*entry/risk
    for j in range(t+1,min(len(c),t+1+MAXH)):
        if lo[j]<=stop: return -1-cr,'stop'
        if h[j]>=tp: return R-cr,'tp'
    j=min(len(c),t+1+MAXH)-1
    if j==len(c)-1 and j<t+MAXH: return None,'open'
    return (c[j]-entry)/risk-cr,'time'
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
        for R in RS: rec[f'r{R}'],rec[f'st{R}']=run_trade(h,lo,c,t,entry,stop,R)
        rows.append(rec)
    cand=[t for t in range(210,n-1) if turn[t]>=20e6]
    for t in (rng.choice(cand,size=min(60,len(cand)),replace=False) if cand else []):
        entry=c[t]; stop=min(lo[t-2],lo[t-1],lo[t])*0.999
        if not (0.005<=(entry-stop)/entry<=0.15): continue
        rec=dict(tier=tier)
        for R in RS: rec[f'r{R}']=run_trade(h,lo,c,t,entry,stop,R)[0]
        rnd.append(rec)
D=pd.DataFrame(rows); RD=pd.DataFrame(rnd); rng=np.random.default_rng(7)
def line(X,RX,name,R):
    Y=X.dropna(subset=[f'r{R}']).sort_values('d'); r=Y[f'r{R}']
    cum=(r*100).cumsum(); dd=(cum.cummax().clip(lower=0)-cum).max(); s=m=0
    for x in r: s=s+1 if x<0 else 0; m=max(m,s)
    rr=RX[f'r{R}'].dropna().to_numpy()
    p=(np.array([rng.choice(r.to_numpy(),len(r)).mean()-rng.choice(rr,len(rr)).mean() for _ in range(2000)])>0).mean()
    return (f"{name:22s} {R}R | hisse {Y.sym.nunique():3d} | işlem {len(Y):4d} | hedef %{(Y[f'st{R}']=='tp').mean()*100:4.1f} | kârlı %{(r>0).mean()*100:4.1f} | ort {r.mean():+.2f}R"
            f" | rastgele {rr.mean():+.2f}R | rastgeleden iyi %{p*100:3.0f} | KÜMÜLATİF ${r.sum()*100:+8,.0f} | düşüş ${dd:,.0f} | art arda kayıp {m}")
NEST={'BIST 30':('30',),'BIST 50':('30','50'),'BIST 100':('30','50','100'),'BIST TÜM':('30','50','100','TÜM')}
SLICE={'İlk 30':('30',),'31–50. hisseler':('50',),'51–100. hisseler':('100',),'BIST 100 dışı':('TÜM',)}
for title,G in (('ENDEKS OLARAK (iç içe)',NEST),('DİLİM OLARAK (ayrık)',SLICE)):
    print(f"\n=========== {title} ===========")
    for R in RS:
        for name,ts in G.items():
            print(line(D[D.tier.isin(ts)],RD[RD.tier.isin(ts)],name,R))
        print()
print('Yıllara göre 3R $ (dilim):')
for name,ts in SLICE.items():
    X=D[D.tier.isin(ts)].dropna(subset=['r3']); print(f"  {name:18s}",{y:int(round(q.r3.sum()*100)) for y,q in X.groupby('y')})
print('\nŞ6 etiketli (bilgi), 3R:')
for name,ts in NEST.items():
    X=D[D.tier.isin(ts)]; print(line(X[X.lab],RD[RD.tier.isin(ts)],'  '+name,3))
