import pandas as pd
D=pd.read_pickle('feat2.pkl')
def ev(x): return f"n={len(x):4d} R={x.r.mean():+.3f} %={x.pct.mean()*100:+.2f}" if len(x) else 'n=0'
def show(k,name,m=True):
    X=D[(D.k==k)&m]; print(f"{k:10s} {name:30s} TR[{ev(X[X.y<=2024])}] TE[{ev(X[X.y>=2025])}]")
k='destek'
show(k,'şimdiki kural')
for name,m in {'volr>=1.5':D.volr>=1.5,'st_up':D.st_up,'rr>=2.5':D.rr>=2.5,'risk<4%':D.riskp<0.04,'risk<5%':D.riskp<0.05,'turn>=100M':D.turn>=100e6,'mkt':D.mkt,'d200<15%':D.d200<0.15,'rsi<40':D.rsi<40,'above_ph':D.above_ph,'macd_up':D.macd_up}.items(): show(k,name,m)
show(k,'risk<4% & volr>=1.5',(D.riskp<0.04)&(D.volr>=1.5))
show(k,'risk<4% & st_up',(D.riskp<0.04)&D.st_up)
show(k,'risk<5% & rr>=2.5',(D.riskp<0.05)&(D.rr>=2.5))
