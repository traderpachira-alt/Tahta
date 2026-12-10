import sys, pickle, itertools, time, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,'scripts')
from indicators import ema, sma, wilder_rsi, rma, true_range, stoch_rsi, fisher, supertrend, ichimoku
prices=pickle.load(open('prices.pkl','rb'))
COST=0.002; MAXH=60; SPLIT=pd.Timestamp('2025-01-01')
def cross_up(a,b): return np.r_[False,(a[1:]>b[1:])&(a[:-1]<=b[:-1])]
def next_true(m):  # her t için t'den sonraki (t+1..) ilk True indeksi
    n=len(m); out=np.full(n,n); nxt=n
    for j in range(n-1,-1,-1):
        out[j]=nxt
        if m[j]: nxt=j
    return out
TR=['yok','sma200','sma50>200','supertrend','bulut']
TG=['macd0','rsi50','stoch','fisher','hh20','hh55','stflip']
EX=['atr3','sma20','stdown','gun20']
data={}; t0=time.time()
for sym,df in prices.items():
    if sym=='XU100' or len(df)<300: continue
    o,h,l,c,v=(df[k].to_numpy(float) for k in ('Open','High','Low','Close','Volume')); n=len(c)
    s20,s50,s200=sma(c,20),sma(c,50),sma(c,200); atr=rma(true_range(h,l,c),14)
    m=ema(c,12)-ema(c,26); mh=m-ema(m,9); rsi=wilder_rsi(c); k,d=stoch_rsi(c); fi,ftr=fisher(h,l)
    stl,stt=supertrend(h,l,c); ich=ichimoku(h,l)
    turn=pd.Series(c*v).rolling(20).mean().to_numpy(); volr=v/pd.Series(v).rolling(20).mean().shift(1).to_numpy()
    hh20=pd.Series(h).rolling(20).max().shift(1).to_numpy(); hh55=pd.Series(h).rolling(55).max().shift(1).to_numpy()
    tr={'yok':np.ones(n,bool),'sma200':c>s200,'sma50>200':s50>s200,'supertrend':stt==1}
    try:
        sa,sb=ich[2],ich[3]; tr['bulut']=c>np.fmax(sa,sb)
    except Exception: tr['bulut']=c>s200
    tg={'macd0':cross_up(m,np.zeros(n)),'rsi50':cross_up(rsi,np.full(n,50.0)),'stoch':cross_up(k,d)&(k<50),
        'fisher':cross_up(fi,ftr)&(fi<0),'hh20':cross_up(c,hh20),'hh55':cross_up(c,hh55),'stflip':np.r_[False,(stt[1:]==1)&(stt[:-1]==-1)]}
    # Çıkışlar: t günü sinyali → t+1 açılışta giriş; çıkış koşulu j günü kapanışta → j+1 açılışta çıkış (en fazla MAXH gün)
    ex_idx={}; 
    for e,cond in (('sma20',c<s20),('stdown',stt==-1)):
        nt=next_true(cond); j=np.minimum(np.maximum(nt[np.arange(n)],np.arange(n)+1), np.arange(n)+MAXH)  # en erken t+1
        ex_idx[e]=j
    ex_idx['gun20']=np.arange(n)+20
    j3=np.full(n,n)
    for t in range(200,n-1):
        hi=c[t+1]; j=t+1
        while j<n and j<=t+MAXH:
            hi=max(hi,c[j])
            if c[j]<hi-3*atr[j]: break
            j+=1
        j3[t]=j
    ex_idx['atr3']=j3
    rets={}
    for e,j in ex_idx.items():
        jj=np.minimum(j+1,n-1)  # çıkış: j+1 açılış
        valid=(j+1)<=n-1
        r=np.where(valid,o[jj]/np.r_[o[1:],np.nan]-1-COST,np.nan)  # giriş o[t+1]
        rets[e]=(r,j)
    start=max(220,n-4*252)
    elig=np.zeros(n,bool); elig[start:n-1]=True; elig&=turn>=20e6
    data[sym]=dict(idx=df.index,tr=tr,tg=tg,volok=volr>=1.5,rets=rets,elig=elig,n=n)
print('hazırlık %.0f sn, %d hisse'%(time.time()-t0,len(data)))
# Kıyas: aynı çıkış kuralıyla tüm uygun günlerde giriş (rastgele girişin ortalaması), dönem bazında
base={}
for e in EX:
    for per in ('tr','te'):
        vals=[]
        for D in data.values():
            r,_=D['rets'][e]; m=D['elig']&~np.isnan(r); per_m=(D['idx']<SPLIT) if per=='tr' else (D['idx']>=SPLIT)
            vals.append(r[m&per_m])
        base[e,per]=np.concatenate(vals).mean()
rows=[]
for trn,tgn,vol,e in itertools.product(TR,TG,(False,True),EX):
    out={'tr':[],'te':[]}
    for D in data.values():
        sig=D['tg'][tgn]&D['tr'][trn]&D['elig']
        if vol: sig&=D['volok']
        r,j=D['rets'][e]; t=0; idx=np.flatnonzero(sig)
        busy=-1
        for t in idx:
            if t<=busy or np.isnan(r[t]): continue
            busy=j[t]; (out['tr'] if D['idx'][t]<SPLIT else out['te']).append(r[t])
    a,b=np.array(out['tr']),np.array(out['te'])
    if len(a)<30 or len(b)<30: continue
    rows.append(dict(trend=trn,tetik=tgn,hacim=vol,cikis=e,n_tr=len(a),n_te=len(b),
        ort_tr=a.mean(),ort_te=b.mean(),fazla_tr=a.mean()-base[e,'tr'],fazla_te=b.mean()-base[e,'te'],
        t_tr=(a.mean()-base[e,'tr'])/(a.std()/np.sqrt(len(a))),win_te=(b>0).mean()))
R=pd.DataFrame(rows); R.to_pickle('factory.pkl')
print('kombinasyon',len(R))
print('Rastgele giriş (çıkışa göre) ort %:',{e:(round(base[e,'tr']*100,2),round(base[e,'te']*100,2)) for e in EX})
print('Eğitim fazlası ile test fazlası arasındaki sıra korelasyonu: %.2f'%R.fazla_tr.corr(R.fazla_te,method='spearman'))
top=R.sort_values('t_tr',ascending=False).head(15)
pd.set_option('display.width',250)
print(top[['trend','tetik','hacim','cikis','n_tr','fazla_tr','t_tr','n_te','ort_te','fazla_te','win_te']].round(4).to_string(index=False))
print('İlk 15\'in testte rastgeleyi geçen sayısı:',(top.fazla_te>0).sum(),' | tüm kombinasyonlarda testte rastgeleyi geçen oran: %.0f%%'%((R.fazla_te>0).mean()*100))
