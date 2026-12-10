import sys, json, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,'scripts')
import yfinance as yf, pandas as pd, numpy as np
import scores
fin=json.load(open('bc/isyatirim.json'))['fin']
S={s['t']:s for s in json.load(open('bout4/data/summary.json'))['stocks']}
fx=yf.download('USDTRY=X',period='5y',progress=False,multi_level_index=False)['Close'].dropna()
tnx=yf.download('^TNX',period='5d',progress=False,multi_level_index=False)['Close'].dropna().iloc[-1]/100
usd_now=float(fx.iloc[-1])
RF, ERP, CRP, GT = float(tnx), 0.045, 0.04, 0.03   # ABD 10Y, olgun piyasa risk primi, Türkiye ülke primi, uzun vade büyüme ($)
print(f"USDTRY {usd_now:.2f}  ABD 10Y %{RF*100:.2f}")
def fx_at(y,m):
    d=pd.Timestamp(y,m,1)+pd.offsets.MonthEnd(0); return float(fx[:d].iloc[-1])
def value(F,s,g1,years=10):
    y,m=F.latest
    fcf=[]; rev=[]
    for yy in sorted({k[0] for k in [tuple(map(int,p.split('/'))) for p in F.P]}):
        if F.get(yy,12,'cfo') is not None and F.get(yy,12,'capex') is not None:
            fcf.append((F.get(yy,12,'cfo')+F.get(yy,12,'capex'))/fx_at(yy,12)); rev.append((yy,F.get(yy,12,'rev')/fx_at(yy,12)))
    t_cfo,t_cap=F.ttm(y,m,'cfo'),F.ttm(y,m,'capex')
    if t_cfo is not None and t_cap is not None: fcf.append((t_cfo+t_cap)/fx_at(y,m))
    fcf0=float(np.mean(fcf[-3:])) if fcf else None
    debt=((F.get(y,m,'debtS') or 0)+(F.get(y,m,'debtL') or 0))/usd_now
    nd=debt-((F.get(y,m,'cash') or 0)+(F.get(y,m,'fininv') or 0))/usd_now
    beta=0.67*(s.get('beta') or 1)+0.33
    mcap=s['mcap']/usd_now
    coe=RF+beta*ERP+CRP; cod=(RF+CRP+0.02)*0.75
    w=mcap/(mcap+debt); wacc=w*coe+(1-w)*cod
    if fcf0 is None or fcf0<=0: return dict(fcf0=fcf0,wacc=wacc)
    pv=0; f=fcf0
    for t in range(1,years+1):
        g=g1+(GT-g1)*(t-1)/(years-1); f*=1+g; pv+=f/(1+wacc)**t
    tv=f*(1+GT)/(wacc-GT); pv+=tv/(1+wacc)**years
    eq=pv-nd; shares=s['mcap']/s['last']
    return dict(fcf0=fcf0,wacc=wacc,coe=coe,ev=pv,nd=nd,fair=eq*usd_now/shares,tvshare=tv/(1+wacc)**years/pv, rev=rev)
def implied_g(F,s):
    lo,hi=-0.10,0.40
    for _ in range(60):
        mid=(lo+hi)/2; v=value(F,s,mid)
        if v.get('fair') is None: return None
        if v['fair']<s['last']: lo=mid
        else: hi=mid
    return mid
for t in ['AEFES','AKSA','AKCNS','ALARK','AGHOL','AKSEN','AFYON','ALFAS','AHGAZ','ADEL','ALCAR']:
    F=scores.Fin(fin[t]); s=S.get(t)
    if F.group!='XI_29' or not s or not s.get('mcap'): print(t,'atla'); continue
    rv=value(F,s,0.0)['rev'] if value(F,s,0.0).get('rev') else []
    gr=(rv[-1][1]/rv[0][1])**(1/(rv[-1][0]-rv[0][0]))-1 if len(rv)>=2 else 0.05
    g1=min(max(gr,0.0),0.15)
    v=value(F,s,g1)
    if v.get('fair') is None: print(f"{t:6} fiyat {s['last']:9.2f}  normalize serbest nakit akışı ≤ 0 (${(v['fcf0'] or 0)/1e6:,.0f} mn) → DCF anlamsız"); continue
    lo=value(F,s,max(g1-0.05,-0.05))['fair']; hi=value(F,s,g1+0.05)['fair']
    ig=implied_g(F,s)
    print(f"{t:6} fiyat {s['last']:9.2f}  eder {v['fair']:9.2f} ({v['fair']/s['last']-1:+.0%})  aralık {lo:8.2f}–{hi:8.2f}  büyüme(5Y $) %{g1*100:4.1f}  WACC %{v['wacc']*100:.1f}  uç değer payı %{v['tvshare']*100:.0f}  fiyatın ima ettiği büyüme %{ig*100:.1f}")
