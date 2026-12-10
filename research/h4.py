import sys, json, pickle, zlib, numpy as np, pandas as pd, yfinance as yf, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,'scripts')
import signals as S
daily=pickle.load(open('prices.pkl','rb'))
SUM=json.load(open('bout6/data/summary.json')); TIER={s['t']:s.get('idx') for s in SUM['stocks']}
U=[t for t,i in TIER.items() if i in ('30','50','100') and t in daily]
raw=yf.download([t+'.IS' for t in U],period='730d',interval='1h',auto_adjust=False,progress=False,group_by='ticker',threads=True)
H4={}; fixes=0
for t in U:
    try: h=raw[t+'.IS'].dropna(subset=['Close'])
    except KeyError: continue
    if len(h)<500: continue
    h.index=h.index.tz_convert('Europe/Istanbul')
    day=h.index.normalize().tz_localize(None); half=np.where(h.index.hour<13,0,1)
    g=h.groupby([day,half]).agg(Open=('Open','first'),High=('High','max'),Low=('Low','min'),Close=('Close','last'),Volume=('Volume','sum'))
    g.index=[pd.Timestamp(d)+pd.Timedelta(hours=13 if k==0 else 18) for d,k in g.index]
    # Bölünme düzeltmesi: her günün son 4S kapanışını düzeltilmiş günlük kapanışa eşitle
    dc=daily[t]['Close']; dc.index=dc.index.tz_localize(None) if dc.index.tz is not None else dc.index
    dd=pd.Series(g.index.normalize(),index=g.index)
    last=g.groupby(g.index.normalize())['Close'].last()
    f=(dc.reindex(last.index)/last).ffill().bfill()
    fac=dd.map(f).to_numpy()
    if np.nanmax(np.abs(np.log(fac)))>0.05: fixes+=1
    for k in ('Open','High','Low','Close'): g[k]=g[k]*fac
    g['Volume']=g['Volume']/fac
    # Likidite: önceki günün 20 günlük ortalama işlem hacmi (günlük veriden; ileriye bakmadan)
    dturn=(daily[t]['Close']*daily[t]['Volume']).rolling(20).mean().shift(1); dturn.index=dturn.index.tz_localize(None) if dturn.index.tz is not None else dturn.index
    g['turn']=dd.map(dturn).to_numpy()
    H4[t]=g
print(f"4 saatlik veri: {len(H4)} hisse, {min(g.index[0] for g in H4.values()).date()} – {max(g.index[-1] for g in H4.values()).date()}, bölünme düzeltmesi uygulanan hisse: {fixes}")
START=min(g.index[0] for g in H4.values())+pd.Timedelta(days=30)
def frame4(g):
    F=S.frame(g)
    if F is None: return None
    F['turn']=g['turn'].to_numpy(); return F
def bt(data, hold, framef, start, label):
    S.HOLD_MAX=hold; res={R:[] for R in (3,5)}; rnd={R:[] for R in (3,5)}
    for t,df in data.items():
        F=framef(df)
        if F is None: continue
        n=len(F['c']); busy={R:-1 for R in (3,5)}
        idx=F['idx']; idx_naive=idx.tz_localize(None) if getattr(idx,'tz',None) is not None else idx
        for i in range(22,n):
            if idx_naive[i]<start: continue
            sig=S.pattern_at(F,i)
            if not sig: continue
            for R in (3,5):
                if i<=busy[R]: continue
                r=S.simulate(F,i,sig['entry'],sig['stop'],R)
                if r['status']=='open': busy[R]=n; continue
                busy[R]=r['exit_t']; res[R].append(dict(r=r['r'],st=r['status'],tier=TIER[t],y=idx_naive[i].year,bars=r['exit_t']-i))
        cand=[i for i in range(22,n-1) if idx_naive[i]>=start and F['turn'][i]>=S.MIN_TURNOVER]
        if cand:
            rng=np.random.default_rng(zlib.crc32(t.encode()))
            for i in rng.choice(cand,size=min(60,len(cand)),replace=False):
                e=F['c'][i]; s=min(F['l'][i-2],F['l'][i-1],F['l'][i])*(1-S.STOP_BUF)
                if not (S.RISK_MIN<=(e-s)/e<=S.RISK_MAX): continue
                for R in (3,5):
                    r=S.simulate(F,i,e,s,R)
                    if r['status']!='open': rnd[R].append(r['r'])
    rng2=np.random.default_rng(9)
    for R in (3,5):
        D=pd.DataFrame(res[R]); x=D.r.to_numpy(); rr=np.array(rnd[R])
        p=(np.array([rng2.choice(x,len(x)).mean()-rng2.choice(rr,len(rr)).mean() for _ in range(2000)])>0).mean()
        streak=m=0
        for v in x: streak=streak+1 if v<0 else 0; m=max(m,streak)
        print(f"{label:10s} {R}R | işlem {len(D):4d} | hedef %{(D.st=='tp').mean()*100:4.1f} | kârlı %{(x>0).mean()*100:4.1f} | ort {x.mean():+.2f}R | rastgele {rr.mean():+.2f}R | rastgeleden iyi %{p*100:3.0f} | KÜMÜLATİF ${x.sum()*100:+8,.0f} | ort süre {D.bars.mean():.0f} mum | yıllara göre $: {{{', '.join(f'{y}: {g.r.sum()*100:+,.0f}' for y,g in D.groupby('y'))}}}")
print(f"\nKarşılaştırma dönemi: {START.date()} itibarıyla, aynı {len(H4)} hisse (BIST 100)\n")
bt(H4,120,frame4,START,'4 saatlik')
dd={t:daily[t] for t in H4}
bt(dd,60,lambda df: S.frame(df),START,'Günlük')
pickle.dump(H4,open('h4.pkl','wb'))
