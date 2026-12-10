import sys, pickle, numpy as np, pandas as pd
sys.path.insert(0, 'scripts'); import signals as S
D = pickle.load(open('ch_data.pkl', 'rb'))
_F = {}
def frame(sym):
    if sym not in _F:
        F = S.frame(D['prices'][sym]); c = pd.Series(F['c'])
        F['s50'], F['s200'] = c.rolling(50).mean().to_numpy(), c.rolling(200).mean().to_numpy()
        F['lowx'] = pd.Series(F['l']).shift(1).rolling(10).min().to_numpy(); _F[sym] = F
    return _F[sym]
