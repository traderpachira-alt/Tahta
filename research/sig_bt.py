import sys, json, time, pickle, os
sys.path.insert(0,'scripts')
import pandas as pd, numpy as np
import fetch_data as FD, signals as S
P='prices.pkl'
if os.path.exists(P): prices=pickle.load(open(P,'rb'))
else:
    tickers,tier,names,_=FD.load_universe(__import__('pathlib').Path('bc'))
    prices=FD.download_prices(tickers); pickle.dump(prices,open(P,'wb'))
print('stocks',len(prices))
t0=time.time(); R=S.run(prices); print('run %.1fs'%(time.time()-t0))
for k,v in R['stats'].items():
    print(k, {x:v[x] for x in v if x!='byYear'})
    print('   ', {y:(d['n'],d['avgR'],d['win']) for y,d in v.get('byYear',{}).items()})
print('active',len(R['active']),'recent',len(R['recent']))
for a in R['active'][:8]: print(a)
json.dump(R,open('sig.json','w'))
