exec(open('factory_acct.py').read().split("for lab,lo,hi in P:")[0])
T=trades('sma200','hh55','stdown'); D=pd.DataFrame(T)
for lab,lo,hi in P:
    x=D[(D.d0>=lo)&(D.d0<hi)].pct
    top=x[x>=x.quantile(0.98)]
    print(f"{lab}: {len(x)} işlem, ort %{x.mean()*100:+.1f}, medyan %{x.median()*100:+.1f}, kazanan %{(x>0).mean()*100:.0f}, en iyi %2'nin toplam kazançtaki payı %{top.sum()/x.sum()*100:.0f}, en iyi %2 hariç ort %{x[x<x.quantile(0.98)].mean()*100:+.1f}")
    same=D[(D.d0>=lo)&(D.d0<hi)].groupby('d0').size(); print(f"   aynı gün sinyal: ort {same.mean():.1f}, en fazla {same.max()}; ort tutma {((D.d1-D.d0).dt.days).mean():.0f} gün")
for npos in (40,80):
    out=f"sma200+hh55+stdown {npos} poz."
    for lab,lo,hi in P:
        a=acct(T,npos,lo,hi); out+=f" | {lab}: yıllık %{a['cagr']*100:+4.0f} düşüş %{a['mdd']*100:3.0f}"
    print(out)
