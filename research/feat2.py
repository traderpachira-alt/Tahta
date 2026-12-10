import sys, pickle, numpy as np, pandas as pd
sys.path.insert(0,'scripts')
import signals as S, fetch_data as FD
prices=pickle.load(open('prices.pkl','rb'))
idx=prices.get('XU100')
if idx is None:
    idx=FD.download_prices(['XU100'])['XU100']; prices['XU100']=idx
ic=idx['Close']; mkt_up=(ic>ic.rolling(200).mean())&(ic.rolling(50).mean()>ic.rolling(200).mean())
mkt_above50=ic>ic.rolling(50).mean()
rows=[]
for sym,df in prices.items():
    if sym=='XU100': continue
    F=S.frame(df)
    if F is None: continue
    n=len(F['c']); busy={k:-1 for k in S.SETUPS}
    mu=mkt_up.reindex(F['idx']).ffill().to_numpy(); m50=mkt_above50.reindex(F['idx']).ffill().to_numpy()
    for t in range(max(220,n-4*252),n):
        for sig in S.setups_at(F,t):
            k=sig['k']
            if t<=busy[k]: continue
            r=S.simulate(F,t,sig)
            if r['status'] not in ('tp','stop','time'): continue
            busy[k]=r['exit_t']
            c=F['c'][t]; risk=c-sig['stop']
            rows.append(dict(k=k,y=F['idx'][t].year,r=r['r'],pct=r['pct'],
              mkt=bool(mu[t]), m50=bool(m50[t]), volr=F['volr'][t], rsi=F['rsi'][t],
              stk_up=bool(F['stk'][t]>F['std'][t] and F['stk'][t-1]<=F['std'][t-1]),
              st_up=bool(F['st_trend'][t]==1), macd_up=bool(F['macdh'][t]>F['macdh'][t-1]),
              above_ph=bool(c>F['h'][t-1]), riskp=risk/c, rr=(sig['tp']-c)/risk,
              d200=c/F['sma200'][t]-1, atrp=F['atr'][t]/c, turn=F['turn'][t]))
D=pd.DataFrame(rows); D.to_pickle('feat2.pkl'); raise SystemExit
def ev(x): return f"n={len(x):4d} R={x.r.mean():+.3f} win={(x.r>0).mean():.2f}"
for k in S.SETUPS:
    X=D[D.k==k]; tr=X[X.y<=2024]; te=X[X.y>=2025]
    print('=====',k,'TRAIN',ev(tr),'| TEST',ev(te))
    tests={'mkt':X.mkt,'m50':X.m50,'volr>=1.5':X.volr>=1.5,'volr>=1.2':X.volr>=1.2,'stk_up':X.stk_up,'st_up':X.st_up,'macd_up':X.macd_up,
           'above_ph':X.above_ph,'rr>=2':X.rr>=2,'rr>=2.5':X.rr>=2.5,'risk<5%':X.riskp<0.05,'risk>=4%':X.riskp>=0.04,'d200<10%':X.d200<0.10,'d200>20%':X.d200>0.20,
           'rsi<40':X.rsi<40,'rsi>=40':X.rsi>=40,'turn>=100M':X.turn>=100e6,'atr<3%':X.atrp<0.03}
    for name,m in tests.items():
        a,b=X[m],X[~m]
        print(f"  {name:10s} YES tr[{ev(a[a.y<=2024])}] te[{ev(a[a.y>=2025])}]   NO tr R={b[b.y<=2024].r.mean():+.3f} te R={b[b.y>=2025].r.mean():+.3f}")
