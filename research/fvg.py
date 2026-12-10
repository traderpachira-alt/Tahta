import sys, json, pickle, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,'scripts')
import signals as S
daily=pickle.load(open('prices.pkl','rb')); H4=pickle.load(open('h4.pkl','rb'))
SUM=json.load(open('bout6/data/summary.json')); TIER={s['t']:s.get('idx') for s in SUM['stocks']}
LOOK=80
def fvg_flags(F,t):
    """1. mum (a=t-2) öncesindeki LOOK mumda oluşan ve a anında doldurulmamış FVG'ler."""
    h,lo=F['h'],F['l']; a=t-2; entry=F['c'][t]; low3=min(lo[a],lo[t-1],lo[t])
    anyf=above=inside=False
    for i in range(max(2,a-LOOK),a):           # FVG mumları: i-2, i-1, i  (i < a)
        if lo[i]>h[i-2]:                         # yükseliş FVG: [h[i-2], lo[i]]
            z0,z1=h[i-2],lo[i]
            if lo[i+1:a+1].min()>z0 if i+1<=a else True:   # alt sınıra inilmemiş → doldurulmamış
                anyf=True
                if z0<=low3<=z1 or (low3<z1 and lo[a:t+1].min()>=z0): inside=True  # dip boşluğun içinde
        if h[i]<lo[i-2]:                         # düşüş FVG: [h[i], lo[i-2]]
            z0,z1=h[i],lo[i-2]
            if h[i+1:a+1].max()<z1 if i+1<=a else True:
                anyf=True
                if z0>entry: above=True
    return anyf,above,inside
def collect(data,hold,framef,tiers_ok,start=None):
    S.HOLD_MAX=hold; rows=[]
    for t,df in data.items():
        if TIER.get(t) not in tiers_ok: continue
        F=framef(df)
        if F is None: continue
        n=len(F['c']); st=max(LOOK+5, n-4*252) if start is None else LOOK+5
        idx=F['idx']; idxn=idx.tz_localize(None) if getattr(idx,'tz',None) is not None else idx
        busy=-1
        for i in range(st,n):
            if start is not None and idxn[i]<start: continue
            sig=S.pattern_at(F,i)
            if not sig or i<=busy: continue
            r3=S.simulate(F,i,sig['entry'],sig['stop'],3); r5=S.simulate(F,i,sig['entry'],sig['stop'],5)
            if r3['status']=='open' or r5['status']=='open': busy=n; continue
            busy=r3['exit_t']
            A,B,C=fvg_flags(F,i)
            rows.append(dict(sym=t,tier=TIER[t],r3=r3['r'],r5=r5['r'],tp3=r3['status']=='tp',tp5=r5['status']=='tp',A=A,B=B,C=C,y=idxn[i].year))
    return pd.DataFrame(rows)
def frame4(g):
    F=S.frame(g)
    if F is None: return None
    F['turn']=g['turn'].to_numpy(); return F
rng=np.random.default_rng(3)
def cmp(D,label):
    print(f"\n=== {label}: {len(D)} morning star ===")
    for col,name in (('A','A: herhangi FVG'),('B','B: üstte düşüş FVG'),('C','C: dip yükseliş FVG içinde')):
        y,n=D[D[col]],D[~D[col]]
        out=f"  {name:28s} var {len(y):4d} (%{len(y)/len(D)*100:3.0f})"
        for R in (3,5):
            if len(y)<5 or len(n)<5: out+=f" | {R}R az örnek"; continue
            d=np.array([rng.choice(y[f'r{R}'].to_numpy(),len(y)).mean()-rng.choice(n[f'r{R}'].to_numpy(),len(n)).mean() for _ in range(2000)])
            out+=f" | {R}R: var {y[f'r{R}'].mean():+.2f}R (hedef %{y[f'tp{R}'].mean()*100:.0f}) / yok {n[f'r{R}'].mean():+.2f}R → fark {y[f'r{R}'].mean()-n[f'r{R}'].mean():+.2f}, iyi olma %{(d>0).mean()*100:.0f}"
        print(out)
cmp(collect(daily,60,lambda df:S.frame(df),('30','50','100')),'GÜNLÜK · BIST 100')
cmp(collect(daily,60,lambda df:S.frame(df),('TÜM',)),'GÜNLÜK · BIST 100 dışı')
cmp(collect(H4,120,frame4,('30','50','100'),start=pd.Timestamp('2024-01-20')),'4 SAATLİK · BIST 100 (doğrulama)')
