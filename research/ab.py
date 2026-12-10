import sys, pickle, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
import sys; sys.path.insert(0,'scripts')
D=pd.read_pickle('tiers.pkl').dropna(subset=['r3','r5']).sort_values(['d','sym']).reset_index(drop=True)
SPLIT=pd.Timestamp('2025-01-01')
SL={'İlk 30':'30','31–50.':'50','51–100.':'100','BIST 100 dışı':'TÜM'}
print('=== (a) DİLİME GÖRE HEDEF: 2022-24 seçim → 2025-26 test ===')
choice={}
for name,t in SL.items():
    tr=D[(D.tier==t)&(D.d<SPLIT)]; te=D[(D.tier==t)&(D.d>=SPLIT)]
    c=3 if tr.r3.mean()>=tr.r5.mean() else 5; choice[t]=c
    print(f"  {name:14s} eğitim: 3R {tr.r3.mean():+.2f} / 5R {tr.r5.mean():+.2f} → seçilen {c}R | test (n={len(te)}): 3R {te.r3.mean():+.2f} / 5R {te.r5.mean():+.2f} → testte daha iyi: {3 if te.r3.mean()>=te.r5.mean() else 5}R")
te=D[D.d>=SPLIT].copy(); te['rsel']=np.where(te.tier.map(choice)==3,te.r3,te.r5)
print(f"  TEST toplam (n={len(te)}): dilime özel {te.rsel.mean():+.3f}R | herkese 3R {te.r3.mean():+.3f}R | herkese 5R {te.r5.mean():+.3f}R")
for lab,m in (('BIST 100 içi',te.tier!='TÜM'),('BIST 100 dışı',te.tier=='TÜM')):
    x=te[m]; print(f"    {lab:14s} dilime özel {x.rsel.mean():+.3f}R | 3R {x.r3.mean():+.3f}R | 5R {x.r5.mean():+.3f}R")

print('\n=== (b) HESAP SİMÜLASYONU ===')
MMF={2022:0.12,2023:0.25,2024:0.45,2025:0.40,2026:0.33}
days=pd.bdate_range(D.d.min(),D[['x3','x5']].max().max())
def sim(T,R,risk,maxpos=20,mmf=False,cap0=1e6):
    T=T.sort_values(['d','sym']); byd={d:g for d,g in T.groupby('d')}
    cash=cap0; op=[]; peak=cap0; mdd=0; taken=0
    for day in days:
        if mmf: cash*= (1+MMF.get(day.year,0.3))**(1/252)
        keep=[]
        for p in op:
            if p['x']<=day: cash+=p['pos']*(1+p['pct'])
            else: keep.append(p)
        op=keep
        eq=cash+sum(p['pos'] for p in op); peak=max(peak,eq); mdd=max(mdd,1-eq/peak)
        if day in byd:
            for _,q in byd[day].iterrows():
                if len(op)>=maxpos: break
                pos=min(eq*risk/q.riskp,cash)
                if pos<eq*0.005: continue
                cash-=pos; taken+=1
                op.append(dict(pos=pos,pct=q[f'r{R}']*q.riskp,x=q[f'x{R}']))
    eq=cash+sum(p['pos']*(1+p['pct']) for p in op); yrs=(days[-1]-days[0]).days/365.25
    return (eq/cap0)**(1/yrs)-1, mdd, taken
def calib(T,R,target=0.20,mmf=False):
    best=None
    for rk in np.arange(0.0025,0.0401,0.0025):
        c,m,k=sim(T,R,rk,mmf=mmf)
        if m<=target: best=(rk,c,m,k)
        else: break
    return best
UNIV={'BIST 100':D[D.tier!='TÜM'],'BIST TÜM':D}
for un,T in UNIV.items():
    for R in (3,5):
        for mmf in (False,True):
            b=calib(T,R,mmf=mmf)
            if b: print(f"  {un:9s} {R}R | {'para piyasası':14s if mmf else 'faizsiz':14s}| işlem başına risk %{b[0]*100:.2f} → yıllık %{b[1]*100:+.1f}, en büyük düşüş %{b[2]*100:.0f}, {b[3]} işlem" if False else f"  {un:9s} {R}R | {'para piyasası' if mmf else 'faizsiz':14s} | işlem başına risk %{b[0]*100:.2f} → yıllık %{b[1]*100:+.1f}, en büyük düşüş %{b[2]*100:.0f}, {b[3]} işlem")
            else: print(f"  {un:9s} {R}R | %20 düşüş sınırı en düşük riskte bile aşılıyor")
# Kıyaslar
import fetch_data as FD
x=FD.download_prices(['XU100'])['XU100']['Close']; x=x[(x.index>=days[0])&(x.index<=days[-1])]; yrs=(x.index[-1]-x.index[0]).days/365.25
print(f"\n  BIST 100 al-tut: yıllık %{((x.iloc[-1]/x.iloc[0])**(1/yrs)-1)*100:+.1f}, en büyük düşüş %{(1-x/x.cummax()).max()*100:.0f}")
m=1.0
for d in days: m*=(1+MMF.get(d.year,0.3))**(1/252)
print(f"  Sadece para piyasası (varsayım): yıllık %{(m**(1/yrs)-1)*100:+.1f}")
