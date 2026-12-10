src=open('factory.py').read().split("print('hazırlık")[0]
exec(src)
import fetch_data as FD, signals as S
xi=FD.download_prices(['XU100'])['XU100']['Close']
def trades(trn,tgn,e,vol=False):
    T=[]
    for sym,D in data.items():
        sig=D['tg'][tgn]&D['tr'][trn]&D['elig']
        if vol: sig&=D['volok']
        r,j=D['rets'][e]; busy=-1
        for t in np.flatnonzero(sig):
            if t<=busy or np.isnan(r[t]): continue
            busy=j[t]; T.append(dict(d0=D['idx'][t+1],d1=D['idx'][min(j[t]+1,D['n']-1)],pct=r[t],rp=1.0,sym=sym))
    return T
def acct(T,npos,lo,hi):
    T=[x for x in T if lo<=x['d0']<hi]
    a=S.account(T,capital=100_000,risk=1.0/npos,max_pos=npos)
    return a
def bench(lo,hi):
    s=xi[(xi.index>=lo)&(xi.index<hi)]; yrs=(s.index[-1]-s.index[0]).days/365.25
    return (s.iloc[-1]/s.iloc[0])**(1/yrs)-1,(1-s/s.cummax()).max()
P=[('EĞİTİM 2022-24',pd.Timestamp('2022-11-18'),SPLIT),('TEST 2025-26',SPLIT,pd.Timestamp('2027-01-01'))]
for lab,lo,hi in P:
    c,d=bench(lo,hi); print(f"BIST 100 al-tut {lab}: yıllık %{c*100:+.0f}, düşüş %{d*100:.0f}")
for combo in [('sma200','hh55','stdown'),('bulut','hh55','stdown'),('bulut','hh20','stdown'),('sma200','hh55','sma20'),('sma200','hh55','atr3')]:
    T=trades(*combo)
    for npos in (10,20):
        out=f"{'+'.join(combo):26s} {npos:2d} poz."
        for lab,lo,hi in P:
            a=acct(T,npos,lo,hi); out+=f" | {lab}: yıllık %{a['cagr']*100:+4.0f} düşüş %{a['mdd']*100:3.0f} ({a['taken']} işlem)"
        print(out)
