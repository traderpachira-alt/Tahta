import sys, json, pickle, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,'scripts')
from indicators import sma, rma, true_range
exec(open('mstar.py').read().split("rows=[]; rnd=[]")[0])
S=json.load(open('bout4/data/summary.json')); TIER={s['t']:s.get('idx') for s in S['stocks']}
U=[t for t,i in TIER.items() if i in ('30','50','100')]
rows=[]; funnel={}
def bump(k,g): funnel[(k,g)]=funnel.get((k,g),0)+1
for sym in U:
    df=prices.get(sym)
    if df is None or len(df)<300: continue
    g='BIST 30' if TIER[sym]=='30' else 'Diğer 70'
    o,h,lo,c,v=(df[k].to_numpy(float) for k in ('Open','High','Low','Close','Volume')); n=len(c)
    atr=rma(true_range(h,lo,c),14); s50,s100,s200=sma(c,50),sma(c,100),sma(c,200); piv=pivots_low(lo)
    for t in range(210,n-1):
        a,b=t-2,t-1; body1=o[a]-c[a]
        bump('0 tüm 3 mumluk pencereler',g)
        if not (c[a]<o[a]): continue
        bump('1 1. mum kırmızı',g)
        if not body1>=0.5*atr[a]: continue
        bump('2 1. mum sert (gövde ≥ 0,5 ATR)',g)
        if not (c[t]>o[t]): continue
        bump('3 3. mum yeşil',g)
        if not abs(c[b]-o[b])<=0.5*body1: continue
        bump('4 2. mum küçük (gövde ≤ 1. mumun %50si)',g)
        if not c[t]>(o[a]+c[a])/2: continue
        bump('5 3. mum 1. mum gövde ortası üstünde kapanış',g)
        low3=min(lo[a],lo[b],lo[t])
        argA=any(np.isfinite(m[t]) and abs(low3/m[t]-1)<=0.01 and c[t]>m[t] for m in (s50,s100,s200))
        argB=c[a-1]<c[a-11] and low3<=lo[t-19:t+1].min()+1e-12
        win=slice(t-120,t-2); seg_l=lo[win]; seg_h=h[win]; il=int(np.argmin(seg_l)); ih=il+int(np.argmax(seg_h[il:])); L,H=seg_l[il],seg_h[ih]
        argC=H>L*1.1 and ih>il and any(abs(low3/(H-f*(H-L))-1)<=0.01 for f in (0.382,0.5,0.618))
        argD=any(t-120<=i<=t-7 and abs(low3/val-1)<=0.01 for i,val in piv)
        entry=c[t]; stop=low3*0.999
        if not (0.005<=(entry-stop)/entry<=0.15): continue
        rec=dict(grp=g,sym=sym,y=df.index[t].year,
          doji30=abs(c[b]-o[b])<=0.3*body1, low_ok=lo[b]>=lo[a], arg=argA or argB or argC or argD,
          s1=body1>=atr[a] and (c[t]-o[t])>=atr[t], s3=c[b]>o[b], s5=c[t]>h[a], s6=v[t]>v[a] and v[t]>v[b], v12=v[t]/max(v[a],v[b],1), v20=v[t]/max(np.mean(v[t-20:t]),1), d=df.index[t])
        rec['risk']=(entry-stop)/entry
        for R in (2,2.5,3,4):
            r,st,_=run_trade(h,lo,c,t,entry,stop,R); rec[f'r{R}']=r; rec[f'st{R}']=st
        rows.append(rec)
D=pd.DataFrame(rows).dropna(subset=['r2','r4']); D.to_pickle('mstar_v2.pkl')
