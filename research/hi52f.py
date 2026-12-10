exec(open('lit.py').read().split('mom=lambda')[0])
S50=C.rolling(50).mean(); S200=C.rolling(200).mean()
xs=x.reindex(C.index).ffill(); xup=xs>xs.rolling(200).mean()
SPLIT=pd.Timestamp('2025-01-01')
def sim(n=10, liq=20e6, maxrun=None, lowvol_from=None, trend=False, buffer=None, regime=False):
    held=[]; rets=[]; trades=0
    for a,b in zip(me[:-1],me[1:]):
        i=C.index.get_loc(a); a1=C.index[min(i+1,len(C)-1)]; ib=C.index.get_loc(b); b1=C.index[min(ib+1,len(C)-1)]
        ok=(TURN.loc[a]>=liq)&C.loc[:a].tail(253).notna().all()
        if maxrun is not None: ok&=(C.loc[a]/C.loc[:a].iloc[-22]-1)<=maxrun
        if trend: ok&=(C.loc[a]>S50.loc[a])&(S50.loc[a]>S200.loc[a])
        hi=(C.loc[a]/C.loc[:a].tail(252).max())[ok].dropna().sort_values(ascending=False)
        if lowvol_from:  # zirveye en yakın lowvol_from hisse içinden en az oynak n
            cand=hi.index[:lowvol_from]; vol=ret.loc[:a].tail(126)[cand].std()
            rank=list(vol.sort_values().index)
        else: rank=list(hi.index)
        if regime and not xup.loc[a]:
            new=[]
        elif buffer:
            keep=[s for s in held if s in rank[:buffer]]
            new=keep+[s for s in rank if s not in keep][:max(0,n-len(keep))]
        else: new=rank[:n]
        trades+=len(set(new)-set(held)); 
        if not new: rets.append(0.0); held=[]; continue
        r=((O.loc[b1,new]/O.loc[a1,new]-1) if b1!=b else (C.loc[b,new]/O.loc[a1,new]-1)).fillna(0).mean()
        rets.append(r-COST*len(set(new)-set(held))/len(new)); held=new
    return pd.Series(rets,index=me[1:]), trades
def summ(r):
    eq=(1+r).cumprod(); yrs=max((r.index[-1]-r.index[0]).days/365.25+1/12,0.1)
    return eq.iloc[-1]**(1/yrs)-1, (1-eq/eq.cummax()).max(), r.mean()/r.std()*np.sqrt(12)
ew=[]
for a,b in zip(me[:-1],me[1:]):
    ok=(TURN.loc[a]>=20e6)&C.loc[:a].tail(253).notna().all(); ew.append((C.loc[b,ok]/C.loc[a,ok]-1).mean())
EW=pd.Series(ew,index=me[1:])
def row(name,**kw):
    r,tr=sim(**kw); out=f"{name:44s}"
    for lab,m in (('EĞİTİM 22-24',r.index<SPLIT),('TEST 25-26',r.index>=SPLIT)):
        c,d,sh=summ(r[m]); beat=(r[m]>EW[m]).mean()
        out+=f" | {lab}: yıllık %{c*100:+5.0f} düşüş %{d*100:3.0f} Sharpe {sh:4.2f} piyasayı geçen ay %{beat*100:3.0f}"
    print(out+f" | yeni alım {tr}")
c,d,sh=summ(EW[EW.index<SPLIT]); c2,d2,sh2=summ(EW[EW.index>=SPLIT])
print(f"{'Tüm hisseler eşit ağırlık':44s} | EĞİTİM: yıllık %{c*100:+5.0f} düşüş %{d*100:3.0f} Sharpe {sh:4.2f} | TEST: yıllık %{c2*100:+5.0f} düşüş %{d2*100:3.0f} Sharpe {sh2:4.2f}")
row('52H 30 hisse (temel)',n=30)
row('52H 10 hisse (temel)',n=10)
row('10 | son 1 ay > %30 olanlar hariç',n=10,maxrun=0.30)
row('10 | zirveye en yakın 30 içinden en az oynak',n=10,lowvol_from=30)
row('10 | zirveye en yakın 50 içinden en az oynak',n=10,lowvol_from=50)
row('10 | trend yapısı (F>SMA50>SMA200)',n=10,trend=True)
row('10 | hacim ≥ 100 mn ₺',n=10,liq=100e6)
row('10 | tampon: ilk 30\'dan çıkana kadar tut',n=10,buffer=30)
row('10 | piyasa filtresi',n=10,regime=True)
row('10 | az oynak(30) + >%30 koşan hariç',n=10,lowvol_from=30,maxrun=0.30)
row('10 | az oynak(30) + tampon 30',n=10,lowvol_from=30,buffer=30)
row('10 | az oynak(30) + hacim 100 mn',n=10,lowvol_from=30,liq=100e6)
