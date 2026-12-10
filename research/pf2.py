exec(open('pf_sim.py').read().split('# eşzamanlı')[0])
D['pct']=D.r*D.riskp
D['b']=pd.cut(D.riskp,[0,0.02,0.03,0.04,0.06,0.08,0.13])
print(D.groupby('b',observed=True).agg(n=('r','size'),ortR=('r','mean'),kazanan=('r',lambda x:(x>0).mean()),ort_getiri_yuzde=('pct',lambda x:x.mean()*100)).round(3))
for k in S.SETUPS: pass
