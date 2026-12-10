exec(open('fvg.py').read().split("rng=np.random.default_rng(3)")[0])
sets=[('GÜNLÜK · BIST 100',collect(daily,60,lambda df:S.frame(df),('30','50','100'))),
      ('GÜNLÜK · BIST 100 dışı',collect(daily,60,lambda df:S.frame(df),('TÜM',))),
      ('4 SAATLİK · BIST 100',collect(H4,120,frame4,('30','50','100'),start=pd.Timestamp('2024-01-20')))]
for lab,D in sets:
    print(f"\n{lab}")
    for name,m in (('Üstte düşüş FVG YOK',~D.B),('Üstte düşüş FVG VAR',D.B)):
        X=D[m]; print(f"  {name:22s} n={len(X):4d} | 3R ort {X.r3.mean():+.2f}R hedef %{X.tp3.mean()*100:.0f} toplam ${X.r3.sum()*100:+,.0f} | 5R ort {X.r5.mean():+.2f}R toplam ${X.r5.sum()*100:+,.0f}")
        print(f"  {'':22s} yıllara göre 3R ort:", {y:(len(g),round(g.r3.mean(),2)) for y,g in X.groupby('y')})
