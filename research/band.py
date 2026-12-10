import json, numpy as np, pandas as pd, yfinance as yf, warnings
warnings.filterwarnings('ignore')
S=json.load(open('bout/data/summary.json'))
syms=[s['t'] for s in S['stocks'] if (s.get('divYears5') or 0)>=3][:120]
data=yf.download([s+'.IS' for s in syms],period='5y',auto_adjust=False,actions=True,group_by='ticker',progress=False,threads=True)
Y={};since={}
for s in syms:
    try: df=data[s+'.IS'].dropna(subset=['Close'])
    except KeyError: continue
    d=df['Dividends'].fillna(0); c=df['Close']
    Y[s]={'ttm':d.rolling('365D').sum()/c, 'avg2':d.rolling('730D').sum()/2/c, 'close':c,'d':d}
    paid=d[d>0]; since[s]=(df.index[-1]-paid.index[-1]).days if len(paid) else None
# piyasa medyan ttm verimi (gün bazında)
ttm=pd.DataFrame({s:v['ttm'] for s,v in Y.items()}); ttm=ttm[ttm.index>=ttm.index[0]+pd.DateOffset(days=365)]
mkt=ttm.where(ttm>0).median(axis=1)
rows=[]
for s,v in Y.items():
    t=v['ttm']; t=t[t.index>=t.index[0]+pd.DateOffset(days=365)]
    if len(t)<250 or t.iloc[-1]<=0: continue
    cur=t.iloc[-1]
    A=(t<cur).mean()
    B=cur/t.median() if t.median()>0 else np.nan
    rel=(t/mkt.reindex(t.index)); C=(rel<rel.iloc[-1]).mean()
    a2=v['avg2']; a2=a2[a2.index>=a2.index[0]+pd.DateOffset(days=730)]
    D=(a2<a2.iloc[-1]).mean() if len(a2)>200 and a2.iloc[-1]>0 else np.nan
    # E: ttm verim, sadece her temettünün hak kullanım günündeki (ödeme anı) değerleri yerine fiyat: yıl bazında karşılaştır -> son 1 yıldaki ortalama verimin, önceki yılların aynı mevsim
    rows.append(dict(t=s,A=A,B=B,C=C,D=D,since=since[s]))
r=pd.DataFrame(rows)
print('n',len(r))
for k in 'ABCD':
    x=r[k].dropna()
    if k=='B': print(k,'median %.2f'%x.median(),'>1.3: %.0f%%'%((x>1.3).mean()*100),'<0.8: %.0f%%'%((x<0.8).mean()*100),'corr since %.2f'%r[k].corr(r['since']))
    else: print(k,'mean %.2f'%x.mean(),'>=0.8: %.0f%%'%((x>=0.8).mean()*100),'<=0.2: %.0f%%'%((x<=0.2).mean()*100),'corr since %.2f'%r[k].corr(r['since']))
print('market median ttm yield now %.3f, 4y percentile %.2f'%(mkt.iloc[-1],(mkt<mkt.iloc[-1]).mean()))
print(mkt.resample('QE').last().round(4).to_string())
r.to_csv('band.csv',index=False)
