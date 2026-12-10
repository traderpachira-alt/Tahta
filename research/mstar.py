import sys, json, pickle, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,'scripts')
from indicators import sma, rma, true_range
prices=pickle.load(open('prices.pkl','rb'))
S=json.load(open('bout4/data/summary.json'))
B30=[s['t'] for s in S['stocks'] if s.get('idx')=='30']
print('BIST 30:',len(B30),'hisse;',', '.join(sorted(B30)))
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
        rec=dict(sym=sym,d=df.index[t],y=df.index[t].year,riskp=(entry-stop)/entry,A=argA,B=argB,C=argC,D=argD,
                 strong=body1>=atr[a] and (c[t]-o[t])>=atr[t], dojigreen=c[b]>o[b], above1=c[t]>h[a], vol=v[t]>v[a] and v[t]>v[b])
        for R in RS:
            r,st,bars=run_trade(h,lo,c,t,entry,stop,R); rec[f'r{R}']=r; rec[f'st{R}']=st
        rows.append(rec)
    # Kıyas: rastgele günlerde aynı stop yapısı (son 3 mumun en düşüğünün altı), giriş kapanışta
    for t in rng.choice(np.arange(210,n-1),size=60,replace=False):
        entry=c[t]; stop=min(lo[t-2],lo[t-1],lo[t])*0.999
        if not (0.005<=(entry-stop)/entry<=0.15): continue
        rec={'y':df.index[t].year}
        for R in RS: rec[f'r{R}']=run_trade(h,lo,c,t,entry,stop,R)[0]
        rnd.append(rec)
D=pd.DataFrame(rows); RD=pd.DataFrame(rnd)
print(f"\nMorning star (tüm zorunlu şartlar): {len(D)} formasyon, ort stop mesafesi %{D.riskp.mean()*100:.1f}")
def line(X,label):
    out=f"{label:40s} n={len(X):3d}"
    for R in RS:
        x=X[f'r{R}'].dropna(); w=(X[f'st{R}']=='tp').mean() if f'st{R}' in X else (x>0).mean()
        out+=f" | {R}R: hedef %{w*100:3.0f} ort {x.mean():+.2f}R"
    print(out)
line(D,'Tüm morning star')
rr=RD; out=f"{'Rastgele giriş (aynı stop yapısı)':40s} n={len(rr):3d}"
for R in RS: x=rr[f'r{R}'].dropna(); out+=f" | {R}R: kazanan %{(x>0).mean()*100:3.0f} ort {x.mean():+.2f}R"
print(out)
print('\nİsteğe bağlı şartlar:')
for col,lab in (('strong','Ş1: güçlü 1. ve 3. mum'),('dojigreen','Ş3: yeşil doji'),('above1','Ş5: 1. mumun tepesinin üstünde kapanış'),('vol','Ş6: 3. mum hacmi yüksek')):
    line(D[D[col]],'  var: '+lab); line(D[~D[col]],'  yok: '+lab)
print('\nTeknik argüman türüne göre:')
for col,lab in (('A','A. hareketli ortalama'),('B','B. trend dibi'),('C','C. Fibonacci'),('D','D. destek (dip noktası)')):
    line(D[D[col]],'  '+lab)
print('\nYıllara göre (2,5R):', {y:(len(g),round(g['r2.5'].mean(),2)) for y,g in D.groupby('y')})
D.to_pickle('mstar.pkl')
