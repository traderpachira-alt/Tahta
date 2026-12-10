import sys, pickle, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,'scripts')
from indicators import ema, wilder_rsi, stoch_rsi
import signals as S, fetch_data as FD
prices=pickle.load(open('prices.pkl','rb'))
x=FD.download_prices(['XU100'])['XU100']
COST=0.002
def run(L, mode='first', years=4):
    T=[]
    for sym,df in prices.items():
        if sym=='XU100' or len(df)<300: continue
        o,h,l,c,v=(df[k].to_numpy(float) for k in ('Open','High','Low','Close','Volume'))
        hl2=pd.Series((h+l)/2)
        med=hl2.rolling(L).median().to_numpy(); medE=ema(np.nan_to_num(med,nan=hl2.iloc[0]),L) if L>1 else med
        green=med>medE
        k,d=stoch_rsi(c); rsi=wilder_rsi(c); rE=pd.Series(rsi).ewm(span=14,adjust=False).mean().to_numpy()
        turn=pd.Series(c*v).rolling(20).mean().to_numpy()
        allc=green&(k>d)&(rsi>rE)
        n=len(c); start=max(220,n-years*252); t=start; 
        while t<n-1:
            if allc[t] and not allc[t-1] and turn[t]>=S.MIN_TURNOVER and np.isfinite(rE[t]):
                e=t+1; fill=o[e]
                j=e
                while j<n-1 and not (rsi[j]<rE[j]): j+=1
                if j>=n-1: break   # hâlâ açık
                ex=o[j+1]; T.append(dict(d0=df.index[e],d1=df.index[j+1],pct=ex/fill-1-COST,bars=j+1-e,y=df.index[e].year,rp=1.0,sym=sym))
                t=j+1
            else: t+=1
    D=pd.DataFrame(T); return D
def report(D,name):
    p=D.pct; pf=p[p>0].sum()/-p[p<0].sum()
    acc=S.account(D.to_dict('records'),risk=0.10,max_pos=10)
    print(f"{name}: işlem {len(D)}, kazanan %{(p>0).mean()*100:.0f}, ort %{p.mean()*100:+.2f}, medyan %{p.median()*100:+.2f}, kâr faktörü {pf:.2f}, ort süre {D.bars.mean():.1f} gün | hesap(10 eşit pozisyon) yıllık %{acc['cagr']*100:+.1f}, düşüş %{acc['mdd']*100:.0f}")
    print('    yıllara göre ort %:', {y:round(g.pct.mean()*100,2) for y,g in D.groupby('y')}, ' kazanan:',{y:round((g.pct>0).mean()*100) for y,g in D.groupby('y')})
for L in (3,9,14):
    report(run(L),f"Medyan L={L}")
print('BIST 100 al-tut:',S.bench(x))
