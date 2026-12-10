import sys, json, pickle, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,'scripts')
from indicators import sma, rma, true_range
prices=pickle.load(open('prices.pkl','rb'))
S=json.load(open('bout4/data/summary.json'))
TIER={s['t']:s.get('idx') for s in S['stocks']}
B30=[t for t,i in TIER.items() if i in ('30','50','100')]
print('BIST 100:',len(B30),'hisse')
COST=0.002; MAXH=60; RS=(2,2.5,3,4)
def pivots_low(lo,n=5):
    return [(i,lo[i]) for i in range(n,len(lo)-n) if lo[i]==lo[i-n:i+n+1].min()]
def run_trade(h,lo,c,t,entry,stop,R):
    risk=entry-stop; tp=entry+R*risk
    for j in range(t+1,min(len(c),t+1+MAXH)):
        if lo[j]<=stop: return (stop-entry)/risk-COST*entry/risk, 'stop', j-t
        if h[j]>=tp: return R-COST*entry/risk, 'tp', j-t
    j=min(len(c),t+1+MAXH)-1
    if j==len(c)-1 and j<t+MAXH: return None,'open',0
    return (c[j]-entry)/risk-COST*entry/risk,'time',j-t
rows=[]; rnd=[]
rng=np.random.default_rng(0)
for sym in B30:
    df=prices.get(sym)
    if df is None: continue
    o,h,lo,c,v=(df[k].to_numpy(float) for k in ('Open','High','Low','Close','Volume')); n=len(c)
    atr=rma(true_range(h,lo,c),14); s50,s100,s200=sma(c,50),sma(c,100),sma(c,200)
    piv=pivots_low(lo)
    for t in range(210,n-1):
        a,b=t-2,t-1  # 1. mum a, 2. mum b, 3. mum t
        body1=o[a]-c[a]
        if not (c[a]<o[a] and body1>=0.5*atr[a]): continue
        if not (abs(c[b]-o[b])<=0.3*body1 and lo[b]>=lo[a]): continue
        if not (c[t]>o[t] and c[t]>(o[a]+c[a])/2): continue
        low3=min(lo[a],lo[b],lo[t])
        # Teknik argümanlar
        argA=any(np.isfinite(m[t]) and abs(low3/m[t]-1)<=0.01 and c[t]>m[t] for m in (s50,s100,s200))
        argB=c[a-1]<c[a-11] and low3<=lo[t-19:t+1].min()+1e-12
        win=slice(t-120,t-2); seg_l=lo[win]; seg_h=h[win]
        il=int(np.argmin(seg_l)); ih=il+int(np.argmax(seg_h[il:])); L,H=seg_l[il],seg_h[ih]
        argC=H>L*1.1 and ih>il and any(abs(low3/(H-f*(H-L))-1)<=0.01 for f in (0.382,0.5,0.618))
        argD=any(t-120<=i<=t-2-5 and abs(low3/val-1)<=0.01 for i,val in piv)
        if not (argA or argB or argC or argD): continue
        entry=c[t]; stop=low3*0.999
        if not (0.005<= (entry-stop)/entry <=0.15): continue
        rec=dict(grp='BIST 30' if TIER[sym]=='30' else 'Diğer 70',sym=sym,d=df.index[t],y=df.index[t].year,riskp=(entry-stop)/entry,A=argA,B=argB,C=argC,D=argD,
                 strong=body1>=atr[a] and (c[t]-o[t])>=atr[t], dojigreen=c[b]>o[b], above1=c[t]>h[a], vol=v[t]>v[a] and v[t]>v[b])
        for R in RS:
            r,st,bars=run_trade(h,lo,c,t,entry,stop,R); rec[f'r{R}']=r; rec[f'st{R}']=st
        rows.append(rec)
    # Kıyas: rastgele günlerde aynı stop yapısı (son 3 mumun en düşüğünün altı), giriş kapanışta
    for t in (rng.choice(np.arange(210,n-1),size=60,replace=False) if n-211>=60 else []):
        entry=c[t]; stop=min(lo[t-2],lo[t-1],lo[t])*0.999
        if not (0.005<=(entry-stop)/entry<=0.15): continue
        rec={'y':df.index[t].year,'grp':'BIST 30' if TIER[sym]=='30' else 'Diğer 70'}
        for R in RS: rec[f'r{R}']=run_trade(h,lo,c,t,entry,stop,R)[0]
        rnd.append(rec)
D=pd.DataFrame(rows); RD=pd.DataFrame(rnd); D.to_pickle('mstar100.pkl'); RD.to_pickle('mstar100_rnd.pkl')
rng2=np.random.default_rng(1)
def summ(X,RX,label):
    print(f"\n=== {label}: {len(X)} formasyon ({X.sym.nunique()} hisse) ===")
    for R in RS:
        x=X[f'r{R}'].dropna().to_numpy(); rr=RX[f'r{R}'].dropna().to_numpy()
        boot=np.array([rng2.choice(x,len(x)).mean()-rng2.choice(rr,len(rr)).mean() for _ in range(3000)])
        print(f"  {R}R: hedef %{(X[f'st{R}']=='tp').mean()*100:3.0f}  ort {x.mean():+.2f}R  | rastgele {rr.mean():+.2f}R  | fark {x.mean()-rr.mean():+.2f}R, farkın %90 aralığı [{np.percentile(boot,5):+.2f}, {np.percentile(boot,95):+.2f}], farkın pozitif olma olasılığı %{(boot>0).mean()*100:.0f}")
    print('  yıllara göre (4R):', {y:(len(g),round(g['r4'].mean(),2)) for y,g in X.groupby('y')})
for g in ('BIST 30','Diğer 70'):
    summ(D[D.grp==g],RD[RD.grp==g],g)
summ(D,RD,'BIST 100 tamamı')
def line(X,label):
    out=f"  {label:38s} n={len(X):3d}"
    for R in (2,4): out+=f" | {R}R ort {X[f'r{R}'].mean():+.2f}R"
    print(out)
print('\nİsteğe bağlı şartlar (BIST 100, var / yok):')
for col,lab in (('strong','Ş1 güçlü mumlar'),('dojigreen','Ş3 yeşil doji'),('above1','Ş5 1. mum tepesi üstünde kapanış'),('vol','Ş6 3. mum hacmi yüksek')):
    line(D[D[col]],'var: '+lab); line(D[~D[col]],'yok: '+lab)
print('\nTeknik argüman (BIST 100):')
for col,lab in (('A','A. hareketli ortalama'),('B','B. trend dibi'),('C','C. Fibonacci'),('D','D. destek')): line(D[D[col]],lab)
