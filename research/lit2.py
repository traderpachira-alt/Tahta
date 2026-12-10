exec(open('lit.py').read().split('mom=lambda')[0])
hi52=lambda a: C.loc[a]/C.loc[:a].tail(252).max()
def port2(score_fn, n=20, minturn=20e6, entry='open', clip=None, ascending=False):
    prev=set(); rets=[]; contrib=[]
    for a,b in zip(me[:-1],me[1:]):
        ok=(TURN.loc[a]>=minturn)&C.loc[:a].tail(253).notna().all()
        sc=score_fn(a)[ok].dropna(); pick=list(sc.sort_values(ascending=ascending).index[:n])
        if entry=='open':
            i=C.index.get_loc(a); a1=C.index[min(i+1,len(C)-1)]; ib=C.index.get_loc(b); b1=C.index[min(ib+1,len(C)-1)]
            r=(O.loc[b1,pick]/O.loc[a1,pick]-1) if b1!=b else (C.loc[b,pick]/O.loc[a1,pick]-1)
        else: r=C.loc[b,pick]/C.loc[a,pick]-1
        r=r.fillna(0)
        if clip is not None: r=r.clip(upper=clip)
        contrib.append(r)
        t=len(set(pick)-prev)/max(len(pick),1); prev=set(pick)
        rets.append(r.mean()-COST*t)
    return pd.Series(rets,index=me[1:]), pd.concat(contrib)
for name,kw in [('kapanıştan giriş (önceki)',dict(entry='close')),('ertesi açılıştan giriş',{}),('10 hisse',dict(n=10)),('30 hisse',dict(n=30)),('50 hisse',dict(n=50)),
                ('hacim ≥ 100 mn ₺',dict(minturn=100e6)),('aylık hisse getirisi %50 ile sınırlı',dict(clip=0.5)),('en uzak 20 (ters)',dict(ascending=True))]:
    r,cb=port2(hi52,**kw); stats(r,'52H '+name)
r,cb=port2(hi52)
print('\nseçilen hisse-ay getirileri: medyan %{:.1f}, ort %{:.1f}, kazanan %{:.0f}, en iyi %1\'in payı: ort katkı %{:.1f}'.format(cb.median()*100,cb.mean()*100,(cb>0).mean()*100, cb[cb>cb.quantile(0.99)].sum()/cb.sum()*100))
