import sys, numpy as np, pandas as pd, yfinance as yf, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,'scripts')
from indicators import rma, true_range
INST={'Kripto':[('BTC','BTC-USD',0.001),('ETH','ETH-USD',0.001),('SOL','SOL-USD',0.001),('BNB','BNB-USD',0.001)],
      'Değerli metal':[('Altın','GC=F',0.0005),('Gümüş','SI=F',0.0005)],
      'Forex/Dolar':[('Dolar endeksi','DX-Y.NYB',0.0003),('EUR/USD (6E vadeli)','6E=F',0.0003),('GBP/USD (6B vadeli)','6B=F',0.0003)]}
MAXH=60; RS=(3,5)
def run_trade(h,lo,c,t,entry,stop,R,cost):
    risk=entry-stop; tp=entry+R*risk; cr=cost*entry/risk
    for j in range(t+1,min(len(c),t+1+MAXH)):
        if lo[j]<=stop: return -1-cr,'stop'
        if h[j]>=tp: return R-cr,'tp'
    j=min(len(c),t+1+MAXH)-1
    if j==len(c)-1 and j<t+MAXH: return None,'open'
    return (c[j]-entry)/risk-cr,'time'
rows=[]; rnd=[]; info={}
rng=np.random.default_rng(0)
for grp,lst in INST.items():
    for name,tk,cost in lst:
        df=yf.download(tk,start='2015-01-01',auto_adjust=False,progress=False,multi_level_index=False)
        df=df.dropna(subset=['Close'])
        df=df[(df.High>=df.Low)&(df.High>0)]
        o,h,lo,c=(df[k].to_numpy(float) for k in ('Open','High','Low','Close')); v=df['Volume'].fillna(0).to_numpy(float); n=len(c)
        hasvol=v[-250:].mean()>0
        atr=rma(true_range(h,lo,c),14)
        info[name]=(df.index[0].date(),n,hasvol)
        for t in range(30,n-1):
            a,b=t-2,t-1; body1=o[a]-c[a]
            if not (c[a]<o[a] and body1>=0.5*atr[a]): continue
            if not (abs(c[b]-o[b])<=0.3*body1): continue          # Ş2
            if not (c[t]>o[t] and c[t]>h[a]): continue             # 3. mum yeşil + Ş5
            low3=min(lo[a],lo[b],lo[t]); entry=c[t]; stop=low3*0.999
            if not (0.002<=(entry-stop)/entry<=0.25): continue
            rec=dict(grp=grp,ins=name,d=df.index[t],y=df.index[t].year,risk=(entry-stop)/entry,
                     lab=(v[t]>=2*np.mean(v[t-20:t])) if hasvol else None)
            for R in RS: rec[f'r{R}'],rec[f'st{R}']=run_trade(h,lo,c,t,entry,stop,R,cost)
            rows.append(rec)
        for t in rng.choice(np.arange(30,n-1),size=min(400,n-31),replace=False):
            entry=c[t]; stop=min(lo[t-2],lo[t-1],lo[t])*0.999
            if not (0.002<=(entry-stop)/entry<=0.25): continue
            rec=dict(grp=grp,ins=name)
            for R in RS: rec[f'r{R}']=run_trade(h,lo,c,t,entry,stop,R,cost)[0]
            rnd.append(rec)
D=pd.DataFrame(rows); RD=pd.DataFrame(rnd); D.to_pickle('mstar_multi.pkl'); RD.to_pickle('mstar_multi_rnd.pkl')
for k,(d0,n,hv) in info.items(): print(f"  {k:14s} veri {d0} itibarıyla, {n} gün, hacim {'var' if hv else 'YOK'}")
