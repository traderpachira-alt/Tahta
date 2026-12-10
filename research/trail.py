import sys, json, pickle, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,'scripts')
import signals as S
daily=pickle.load(open('prices.pkl','rb')); H4=pickle.load(open('h4.pkl','rb'))
SUM=json.load(open('bout7/data/summary.json')); TIER={s['t']:s.get('idx') for s in SUM['stocks']}
COST=S.COST
def run_v(F,t,entry,stop0,mode,hold):
    """mode: V0 sabit/3R, V1 başa baş/3R, V2 1R takip/3R, V3 1R takip/hedefsiz, V4 2ATR takip/hedefsiz"""
    n=len(F['c']); risk=entry-stop0; tp=entry+3*risk if mode in ('V0','V1','V2') else None
    stop=stop0; hi=entry; armed=False
    for j in range(t+1,min(n,t+1+hold)):
        if F['l'][j]<=stop:
            px=min(stop,F['o'][j]) if j>t+1 else stop
            return (px-entry)/risk-COST*entry/risk, px/entry-1-COST, j
        if tp is not None and F['h'][j]>=tp:
            return 3-COST*entry/risk, tp/entry-1-COST, j
        hi=max(hi,F['h'][j])
        if hi>=entry+risk: armed=True
        if armed:
            if mode=='V1': stop=max(stop,entry)
            elif mode in ('V2','V3'): stop=max(stop,hi-risk)
            elif mode=='V4': stop=max(stop,hi-2*F['atr'][j])
    if n-1<t+hold: return None
    j=t+hold; return (F['c'][j]-entry)/risk-COST*entry/risk, F['c'][j]/entry-1-COST, j
MODES=('V0','V1','V2','V3','V4')
def collect(data,hold,framef,tiers_ok,start=None):
    rows=[]
    for t,df in data.items():
        if TIER.get(t) not in tiers_ok: continue
        F=framef(df)
        if F is None: continue
        n=len(F['c']); idx=F['idx']; idxn=idx.tz_localize(None) if getattr(idx,'tz',None) is not None else idx
        st=max(22,n-4*252) if start is None else 22
        busy={m:-1 for m in MODES}
        for i in range(st,n):
            if start is not None and idxn[i]<start: continue
            sig=S.pattern_at(F,i)
            if not sig: continue
            for m in MODES:
                if i<=busy[m]: continue
                r=run_v(F,i,sig['entry'],sig['stop'],m,hold)
                if r is None: busy[m]=n; continue
                busy[m]=r[2]
                rows.append(dict(m=m,sym=t,tier=TIER[t],R=r[0],pct=r[1],d0=idxn[i],d1=idxn[r[2]],bars=r[2]-i,rp=(sig['entry']-sig['stop'])/sig['entry'],y=idxn[i].year))
    return pd.DataFrame(rows)
def frame4(g):
    F=S.frame(g)
    if F is None: return None
    F['turn']=g['turn'].to_numpy(); return F
NAMES={'V0':'V0 sabit stop, 3R (mevcut)','V1':'V1 +1R sonra başa baş, 3R','V2':'V2 +1R sonra 1R takip, 3R','V3':'V3 +1R sonra 1R takip, hedefsiz','V4':'V4 +1R sonra 2 ATR takip, hedefsiz'}
def report(D,label):
    print(f"\n=== {label} ===")
    for m in MODES:
        X=D[D.m==m].sort_values('d0'); r=X.R
        streak=w=0
        for v in r: streak=streak+1 if v<0 else 0; w=max(w,streak)
        acc=S.account(X.to_dict('records'),capital=1_000_000,risk=0.005,max_pos=20)
        print(f"  {NAMES[m]:34s} işlem {len(X):4d} | kârlı %{(r>0).mean()*100:4.1f} | ort {r.mean():+.2f}R | medyan {r.median():+.2f}R | en iyi %5'in ort {r[r>=r.quantile(0.95)].mean():+.1f}R | KÜMÜLATİF ${r.sum()*100:+8,.0f} | ort süre {X.bars.mean():.0f} | art arda kayıp {w} | hesap yıllık %{acc['cagr']*100:+.1f} düşüş %{acc['mdd']*100:.0f}")
    print('  yıllara göre ort R:', {m:{y:round(g.R.mean(),2) for y,g in D[D.m==m].groupby('y')} for m in MODES})
D=collect(daily,60,lambda df:S.frame(df),('30','50','100','TÜM')); D.to_pickle('trail_daily.pkl')
report(D,'GÜNLÜK · BIST TÜM')
report(D[D.tier!='TÜM'],'GÜNLÜK · BIST 100')
report(collect(H4,120,frame4,('30','50','100'),start=pd.Timestamp('2024-01-20')),'4 SAATLİK · BIST 100 (doğrulama)')
