import sys, json, os, pickle, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0, 'scripts'); import signals as S
from indicators import rma, true_range
D = pickle.load(open('ch_data.pkl', 'rb')); TIER = D['tier']; P = D['prices']
res = {}
for sym, df in P.items():
    if sym == 'XU100' or TIER.get(sym) not in ('30', '50', '100', 'TÜM') or not os.path.exists(f'bout14/data/hist/{sym}.json'): continue
    divs = json.load(open(f'bout14/data/hist/{sym}.json')).get('div') or []
    idx = df.index.tz_localize(None) if df.index.tz is not None else df.index
    o, h, l, c, v = (df[k].to_numpy(float) for k in ('Open', 'High', 'Low', 'Close', 'Volume'))
    atr = rma(true_range(h, l, c), 14); turn = pd.Series(c * v).rolling(20).mean().to_numpy()
    for dd, amt, *_ in divs:
        dd = pd.Timestamp(dd)
        if dd < pd.Timestamp('2022-11-01'): continue
        e = int(idx.searchsorted(dd))
        if e >= len(idx) or e < 40 or abs((idx[e] - dd).days) > 4: continue
        for N in (10, 15):
            t, x = e - 1 - N, e - 1
            if t < 20 or not (turn[t] >= S.MIN_TURNOVER) or amt / c[t] < 0.05: continue
            for m in (2, 3, 4):
                stop = c[t] - m * atr[t]; px = c[x]
                for i in range(t + 1, x + 1):
                    if l[i] <= stop: px = min(stop, o[i]); break
                res.setdefault((N, m), []).append(dict(d0=idx[t], d1=idx[x], pct=px / c[t] - 1 - S.COST, rp=(c[t] - stop) / c[t], sym=sym, tier=TIER[sym]))
for tset in ['BIST 100', 'BIST TÜM']:
    print(f'== {tset} · verim ≥ %5')
    for (N, m), lst in sorted(res.items()):
        g = [x for x in lst if x['tier'] in S.TIER_SETS[tset]]
        r = np.array([x['pct'] / x['rp'] for x in g]); p = np.array([x['pct'] for x in g])
        a = S.account(g, 100_000, 0.01, 20)
        print(f"  {N} gün önce, stop {m} ATR: n={len(g)} kâr%{(p>0).mean()*100:.0f} ort %{p.mean()*100:+.2f} = {r.mean():+.2f}R · 100k → {a['final']:,} ₺ yıllık {a['cagr']*100:+.1f}% düşüş -{a['mdd']*100:.0f}%")
