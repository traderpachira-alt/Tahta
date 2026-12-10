import sys, pickle, numpy as np, pandas as pd
sys.path.insert(0,'scripts')
import signals as S
prices=pickle.load(open('prices.pkl','rb'))
T=[]
for sym,df in prices.items():
    if sym=='XU100': continue
    F=S.frame(df)
    if F is None: continue
    n=len(F['c']); busy=-1
    for t in range(max(220,n-4*252),n):
        for sig in S.setups_at(F,t):
            if sig['k']!='destek' or t<=busy: continue
            r=S.simulate(F,t,sig)
            if r['status'] not in ('tp','stop','time'): continue
            busy=r['exit_t']
            T.append(dict(sym=sym,d0=F['idx'][t+1],d1=F['idx'][r['exit_t']],r=r['r'],riskp=(r['fill']-sig['stop'])/r['fill']))
D=pd.DataFrame(T).sort_values('d0').reset_index(drop=True)
print('işlem',len(D),'ort R %.3f'%D.r.mean(),'ort stop mesafesi %%%.1f'%(D.riskp.mean()*100),'ort pozisyon getirisi %%%.2f'%((D.r*D.riskp).mean()*100))
# eşzamanlı açık pozisyon sayısı
days=pd.bdate_range(D.d0.min(),D.d1.max())
conc=np.array([((D.d0<=d)&(D.d1>=d)).sum() for d in days])
print('eşzamanlı açık işlem: ort %.1f, en fazla %d'%(conc.mean(),conc.max()))
print('aynı gün açılan işlem en fazla',D.groupby('d0').size().max())
def sim(cap0, risk_pct, max_pos):
    cap=cap0; open_=[]; taken=0; peak=cap0; mdd=0; eq=[]
    for d in days:
        # kapananlar
        for p in [p for p in open_ if p['d1']<=d]:
            cap+=p['pos']+p['pos']*p['r']*p['riskp']; open_.remove(p)
        equity=cap+sum(p['pos'] for p in open_)
        peak=max(peak,equity); mdd=max(mdd,1-equity/peak); eq.append(equity)
        for _,x in D[D.d0==d].iterrows():
            if len(open_)>=max_pos: break
            pos=min(equity*risk_pct/x.riskp, cap)   # 1R = sermayenin risk_pct'i; nakit yetmezse küçült
            if pos<=equity*0.01: continue
            cap-=pos; open_.append(dict(pos=pos,r=x.r,riskp=x.riskp,d1=x.d1)); taken+=1
    for p in open_: cap+=p['pos']+p['pos']*p['r']*p['riskp']
    yrs=(days[-1]-days[0]).days/365.25
    return taken, cap, (cap/cap0)**(1/yrs)-1, mdd
for cap0,rp,mp in [(100000,0.01,10),(100000,0.02,5),(100000,0.005,20)]:
    k,c,cagr,mdd=sim(cap0,rp,mp)
    print(f"sermaye {cap0:,} risk/işlem %{rp*100:g} en fazla {mp} pozisyon -> alınan işlem {k}, son {c:,.0f} TL, yıllık %{cagr*100:.1f}, en büyük düşüş %{mdd*100:.1f}")
# karşılaştırma: XU100 aynı dönem
x=prices['XU100']['Close']; x=x[(x.index>=days[0])&(x.index<=days[-1])]
print('XU100 aynı dönem yıllık %%%.1f'%(((x.iloc[-1]/x.iloc[0])**(1/((x.index[-1]-x.index[0]).days/365.25))-1)*100))
