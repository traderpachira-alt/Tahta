import sys, numpy as np, pandas as pd, yfinance as yf, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,'scripts')
from indicators import rma, true_range
SP100="AAPL ABBV ABT ACN ADBE AIG AMD AMGN AMT AMZN AVGO AXP BA BAC BK BKNG BLK BMY BRK-B C CAT CHTR CL CMCSA COF COP COST CRM CSCO CVS CVX DE DHR DIS DUK EMR F FDX GD GE GILD GM GOOGL GS HD HON IBM INTC INTU ISRG JNJ JPM KO LIN LLY LMT LOW MA MCD MDLZ MDT MET META MMM MO MRK MS MSFT NEE NFLX NKE NOW NVDA ORCL PEP PFE PG PLTR PM PYPL QCOM RTX SBUX SCHW SO SPG T TGT TMO TMUS TSLA TXN UBER UNH UNP UPS USB V VZ WFC WMT XOM".split()
DAX="ADS AIR ALV BAS BAYN BEI BMW BNR CBK CON 1COV DTG DBK DB1 DHL DTE EOAN FRE HNR1 HEI HEN3 IFX MBG MRK MTX MUV2 P911 PAH3 QIA RHM RWE SAP SRT3 SIE ENR SHL SY1 VOW3 VNA ZAL".split()
GROUPS={'ABD S&P 100':SP100,'Almanya DAX 40':[t+'.DE' for t in DAX]}
COST=0.001; MAXH=60; RS=(3,5)
def run_trade(h,lo,c,t,entry,stop,R):
    risk=entry-stop; tp=entry+R*risk; cr=COST*entry/risk
    for j in range(t+1,min(len(c),t+1+MAXH)):
        if lo[j]<=stop: return -1-cr,'stop'
        if h[j]>=tp: return R-cr,'tp'
    j=min(len(c),t+1+MAXH)-1
    if j==len(c)-1 and j<t+MAXH: return None,'open'
    return (c[j]-entry)/risk-cr,'time'
rows=[]; rnd=[]; rng=np.random.default_rng(0)
for grp,tks in GROUPS.items():
    data=yf.download(tks,start='2015-01-01',auto_adjust=False,progress=False,group_by='ticker',threads=True)
    got=0
    for tk in tks:
        try: df=data[tk].dropna(subset=['Close'])
        except KeyError: continue
        df=df[(df.High>=df.Low)&(df.High>0)]
        if len(df)<300: continue
        got+=1
        # Hisse bölünmelerine göre düzeltilmiş fiyat: Adj Close değil, bölünmeye göre düzeltilmiş OHLC (yfinance varsayılanı)
        o,h,lo,c,v=(df[k].to_numpy(float) for k in ('Open','High','Low','Close','Volume')); n=len(c)
        atr=rma(true_range(h,lo,c),14)
        for t in range(30,n-1):
            a,b=t-2,t-1; body1=o[a]-c[a]
            if not (c[a]<o[a] and body1>=0.5*atr[a]): continue
            if not (abs(c[b]-o[b])<=0.3*body1): continue
            if not (c[t]>o[t] and c[t]>h[a]): continue
            low3=min(lo[a],lo[b],lo[t]); entry=c[t]; stop=low3*0.999
            if not (0.005<=(entry-stop)/entry<=0.15): continue
            rec=dict(grp=grp,sym=tk,d=df.index[t],y=df.index[t].year,lab=v[t]>=2*np.mean(v[t-20:t]))
            for R in RS: rec[f'r{R}'],rec[f'st{R}']=run_trade(h,lo,c,t,entry,stop,R)
            rows.append(rec)
        for t in rng.choice(np.arange(30,n-1),size=60,replace=False):
            entry=c[t]; stop=min(lo[t-2],lo[t-1],lo[t])*0.999
            if not (0.005<=(entry-stop)/entry<=0.15): continue
            rec=dict(grp=grp)
            for R in RS: rec[f'r{R}']=run_trade(h,lo,c,t,entry,stop,R)[0]
            rnd.append(rec)
    print(f"{grp}: {got}/{len(tks)} hisse verisi alındı")
D=pd.DataFrame(rows); RD=pd.DataFrame(rnd); D.to_pickle('mstar_intl.pkl'); RD.to_pickle('mstar_intl_rnd.pkl')
rng=np.random.default_rng(5)
def line(X,RX,name,R):
    Y=X.dropna(subset=[f'r{R}']).sort_values('d'); r=Y[f'r{R}']
    cum=(r*100).cumsum(); dd=(cum.cummax().clip(lower=0)-cum).max(); s=m=0
    for x in r: s=s+1 if x<0 else 0; m=max(m,s)
    rr=RX[f'r{R}'].dropna().to_numpy()
    p=(np.array([rng.choice(r.to_numpy(),len(r)).mean()-rng.choice(rr,len(rr)).mean() for _ in range(2000)])>0).mean()
    return (f"{name:16s} {R}R | işlem {len(Y):4d} | hedef %{(Y[f'st{R}']=='tp').mean()*100:4.1f} | kârlı %{(r>0).mean()*100:4.1f} | ort {r.mean():+.2f}R"
            f" | rastgele {rr.mean():+.2f}R | rastgeleden iyi %{p*100:3.0f} | KÜMÜLATİF ${r.sum()*100:+8,.0f} | düşüş ${dd:,.0f} | art arda kayıp {m}")
for grp in GROUPS:
    G=D[D.grp==grp]; RG=RD[RD.grp==grp]; print(f"\n=========== {grp} ===========")
    for R in (3,5):
        print(line(G,RG,'Tümü',R)); print(line(G[G.lab],RG,'  Ş6 etiketli',R)); print(line(G[~G.lab],RG,'  Ş6 etiketsiz',R))
        Y=G.dropna(subset=[f'r{R}']); print(f"  yıllara göre {R}R $:",{y:int(round(q[f'r{R}'].sum()*100)) for y,q in Y.groupby('y')})
