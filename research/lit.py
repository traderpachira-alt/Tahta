import sys, pickle, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,'scripts')
from indicators import wilder_rsi
import fetch_data as FD
prices=pickle.load(open('prices.pkl','rb'))
x=FD.download_prices(['XU100'])['XU100']['Close']
syms=[s for s in prices if s!='XU100' and len(prices[s])>300]
C=pd.DataFrame({s:prices[s]['Close'] for s in syms}).sort_index()
O=pd.DataFrame({s:prices[s]['Open'] for s in syms}).reindex(C.index)
V=pd.DataFrame({s:prices[s]['Volume'] for s in syms}).reindex(C.index)
C=C[C.index>=C.index[-1]-pd.DateOffset(years=5)]; O=O.reindex(C.index); V=V.reindex(C.index)
TURN=(C*V).rolling(20).mean(); COST=0.002; N=20
ret=C.pct_change(fill_method=None)
# Ay sonları (son 4 yıl test)
me=C.index.to_series().groupby(C.index.to_period('M')).last()
me=me[me>=C.index[-1]-pd.DateOffset(years=4)].tolist()
def port(score_fn, ascending=False):
    eq=[1.0]; dates=[me[0]]; prev=set(); rets=[]
    for a,b in zip(me[:-1],me[1:]):
        ok=(TURN.loc[a]>=20e6)&C.loc[:a].tail(253).notna().all()
        sc=score_fn(a)[ok].dropna()
        pick=set(sc.sort_values(ascending=ascending).index[:N]) if score_fn else set(ok[ok].index)
        if not pick: rets.append(0); continue
        # ertesi gün açılıştan sonraki ay sonuna kadar (yaklaşık: kapanıştan kapanışa)
        r=(C.loc[b,list(pick)]/C.loc[a,list(pick)]-1).fillna(-0.0).mean()
        turnover=len(pick-prev)/max(len(pick),1)
        r-=COST*turnover; prev=pick; rets.append(r)
    r=pd.Series(rets,index=me[1:]); return r
def stats(r,name):
    eq=(1+r).cumprod(); yrs=(r.index[-1]-me[0]).days/365.25
    cagr=eq.iloc[-1]**(1/yrs)-1; mdd=(1-eq/eq.cummax()).max()
    by={y:round(((1+g).prod()-1)*100) for y,g in r.groupby(r.index.year)}
    print(f"{name:34s} yıllık %{cagr*100:+6.1f}  en büyük düşüş %{mdd*100:4.0f}  yıllara göre %: {by}")
    return r
mom=lambda a: C.loc[:a].iloc[-22]/C.loc[:a].iloc[-253]-1
hi52=lambda a: C.loc[a]/C.loc[:a].tail(252).max()
lvol=lambda a: ret.loc[:a].tail(252).std()
rev=lambda a: C.loc[a]/C.loc[:a].iloc[-22]-1
print(f"Test: {me[0].date()} – {me[-1].date()}, aylık yenileme, {N} hisse eşit ağırlık\n")
EW=stats(port(lambda a: pd.Series(0,index=C.columns)),'Uygun hisselerin tamamı (eşit ağ.)') if False else None
# eşit ağırlık evren: hepsi
def allw(a): return pd.Series(np.random.rand(len(C.columns)),index=C.columns)
r_all=[]
for a,b in zip(me[:-1],me[1:]):
    ok=(TURN.loc[a]>=20e6)&C.loc[:a].tail(253).notna().all()
    r_all.append((C.loc[b,ok]/C.loc[a,ok]-1).mean())
stats(pd.Series(r_all,index=me[1:]),'Tüm uygun hisseler (eşit ağırlık)')
xm=x.reindex(me,method='ffill'); stats(xm.pct_change().dropna(),'BIST 100 al-tut')
stats(port(mom),'Momentum 12-1 (en iyi 20)')
stats(port(hi52),'52H zirvesine en yakın 20')
stats(port(lvol,ascending=True),'Düşük volatilite (en az oynak 20)')
stats(port(rev,ascending=True),'Kısa vadeli dönüş (son ay en kötü 20)')
# RSI(2) Connors: günlük, 10 pozisyon, en düşük RSI2 önce
T=[]
for s in syms:
    df=prices[s]; c=df['Close'].to_numpy(float); o=df['Open'].to_numpy(float); v=df['Volume'].to_numpy(float)
    r2=wilder_rsi(c,2); s200=pd.Series(c).rolling(200).mean().to_numpy(); s5=pd.Series(c).rolling(5).mean().to_numpy()
    turn=pd.Series(c*v).rolling(20).mean().to_numpy(); n=len(c); t=max(220,n-4*252)
    while t<n-1:
        if c[t]>s200[t] and r2[t]<10 and turn[t]>=20e6:
            e=t+1; j=e
            while j<n-1 and not c[j]>s5[j]: j+=1
            if j>=n-1: break
            T.append(dict(d0=df.index[e],d1=df.index[j+1],pct=o[j+1]/o[e]-1-COST,rank=r2[t],sym=s)); t=j+1
        else: t+=1
D=pd.DataFrame(T).sort_values(['d0','rank'])
days=sorted(set(D.d0)|set(D.d1)); byd={d:g.to_dict('records') for d,g in D.groupby('d0')}
cash=1.0; op=[]; eqs=[]; ix=[]
for d in days:
    for p in [p for p in op if p['d1']<=d]: cash+=p['pos']*(1+p['pct']); op.remove(p)
    eq=cash+sum(p['pos'] for p in op); eqs.append(eq); ix.append(d)
    for q in byd.get(d,[]):
        if len(op)>=10: break
        pos=min(eq*0.1,cash)
        if pos<eq*0.02: continue
        cash-=pos; op.append(dict(pos=pos,pct=q['pct'],d1=q['d1']))
e=pd.Series(eqs,index=ix); yrs=(ix[-1]-ix[0]).days/365.25
print(f"{'RSI(2) dönüşü (10 pozisyon)':34s} yıllık %{(e.iloc[-1]**(1/yrs)-1)*100:+6.1f}  en büyük düşüş %{(1-e/e.cummax()).max()*100:4.0f}  işlem {len(D)} ort %{D.pct.mean()*100:+.2f} kazanan %{(D.pct>0).mean()*100:.0f}")
