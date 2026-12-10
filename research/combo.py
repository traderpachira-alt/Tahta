import pandas as pd
D=pd.read_pickle('feat.pkl')
def ev(x): return f"n={len(x):4d} R={x.r.mean():+.3f} win={(x.r>0).mean():.2f} pf={x.r[x.r>0].sum()/-x.r[x.r<0].sum():.2f}" if len(x) else 'n=0'
def show(k,name,m):
    X=D[(D.k==k)&m]; print(f"{k:10s} {name:34s} TR[{ev(X[X.y<=2024])}]  TE[{ev(X[X.y>=2025])}]")
k='destek'; X=D.k==k
show(k,'temel',X)
show(k,'volr>=1.2 & st_up',(D.volr>=1.2)&D.st_up)
show(k,'volr>=1.5',D.volr>=1.5)
show(k,'st_up & rr>=2',D.st_up&(D.rr>=2))
show(k,'st_up & rr>=2.5',D.st_up&(D.rr>=2.5))
show(k,'volr>=1.2 & rr>=2',(D.volr>=1.2)&(D.rr>=2))
show(k,'volr>=1.2 & st_up & rr>=2',(D.volr>=1.2)&D.st_up&(D.rr>=2))
show(k,'(volr>=1.2|st_up) & rr>=2',((D.volr>=1.2)|D.st_up)&(D.rr>=2))
k='dipdonus'
show(k,'temel',True)
show(k,'above_ph & macd_up',D.above_ph&D.macd_up)
show(k,'above_ph & macd_up & turn>=100M',D.above_ph&D.macd_up&(D.turn>=100e6))
show(k,'above_ph',D.above_ph)
k='kirilim'
show(k,'temel',True); show(k,'rr>=2',D.rr>=2); show(k,'rr>=2.5',D.rr>=2.5)
k='supertrend'
show(k,'temel',True); show(k,'above_ph',D.above_ph); show(k,'rr>=2',D.rr>=2)
