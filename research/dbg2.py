exec(open('friend.py').read().split('for L in')[0])
import signals as S2
D=run(14)
# hesap simülasyonunun aldığı işlemleri işaretle
recs=sorted(D.to_dict('records'), key=lambda x:(x['d0'],x['sym']))
days=sorted({x['d0'] for x in recs}|{x['d1'] for x in recs}); byd={}
for x in recs: byd.setdefault(x['d0'],[]).append(x)
cash=100000; op=[]; taken=[]
for d in days:
    for p in [p for p in op if p['d1']<=d]: cash+=p['pos']*(1+p['pct']); op.remove(p)
    eq=cash+sum(p['pos'] for p in op)
    for x in byd.get(d,[]):
        if len(op)>=10: break
        pos=min(eq*0.1,cash)
        if pos<eq*0.02: continue
        cash-=pos; op.append(dict(pos=pos,pct=x['pct'],d1=x['d1'])); taken.append(x)
T=pd.DataFrame(taken)
print('alınan',len(T),'ort %',round(T.pct.mean()*100,2),'tüm ort %',round(D.pct.mean()*100,2))
print('alınanlar yıllara göre:',{y:(len(g),round(g.pct.mean()*100,2)) for y,g in T.groupby('y')})
# bileşik etki: log getiri
print('alınanların geometrik ort %', round((np.exp(np.log1p(T.pct).mean())-1)*100,2))
