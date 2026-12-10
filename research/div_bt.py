"""3) Temettü öncesi koşu (ve sonrası toparlanma). Hak kullanım tarihleri: sitede doğrulanmış temettü verisi (hist/*.json)."""
import sys, json, os, pickle, zlib, warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd
sys.path.insert(0, 'scripts')
import signals as S
from indicators import rma, true_range
D = pickle.load(open('ch_data.pkl', 'rb')); TIER = D['tier']; P = D['prices']
xu = P['XU100']['Close']; xu.index = xu.index.tz_localize(None) if xu.index.tz is not None else xu.index
START = pd.Timestamp('2022-11-01')
STOPAJ = 0.15
rows = []
for sym, df in P.items():
    if sym == 'XU100' or TIER.get(sym) not in ('30', '50', '100', 'TÜM'): continue
    fp = f'bout14/data/hist/{sym}.json'
    if not os.path.exists(fp): continue
    divs = json.load(open(fp)).get('div') or []
    if not divs: continue
    idx = df.index.tz_localize(None) if df.index.tz is not None else df.index
    o, h, l, c, v = (df[k].to_numpy(float) for k in ('Open', 'High', 'Low', 'Close', 'Volume'))
    atr = rma(true_range(h, l, c), 14); turn = pd.Series(c * v).rolling(20).mean().to_numpy()
    xr = xu.reindex(idx).ffill().to_numpy()
    for dd, amt, *_ in divs:
        dd = pd.Timestamp(dd)
        if dd < START: continue
        e = int(idx.searchsorted(dd))            # hak kullanım (ex) günü
        if e >= len(idx) or e < 40 or abs((idx[e] - dd).days) > 4: continue
        for kind, N in [('önce', 5), ('önce', 10), ('önce', 15), ('önce', 20), ('sonra', 5), ('sonra', 10), ('sonra', 20)]:
            if kind == 'önce':
                t, x = e - 1 - N, e - 1              # N gün önce kapanışta gir, ex'ten önceki gün (cum) kapanışta çık
            else:
                t, x = e, e + N                     # ex günü kapanışta gir, N gün tut
            if t < 20 or x >= len(c) or not (turn[t] >= S.MIN_TURNOVER): continue
            y = amt / c[t]
            stop = c[t] - 2 * atr[t]; px = c[x]; st = 'tarih'
            for i in range(t + 1, x + 1):            # 2 ATR stoplu versiyon
                if l[i] <= stop: px = min(stop, o[i]) if i > t + 1 else stop; st = 'stop'; break
            rows.append(dict(sym=sym, tier=TIER[sym], kind=kind, N=N, d0=idx[t], d1=idx[x], y=y, year=idx[t].year,
                             ret=c[x] / c[t] - 1 - S.COST, ret_stop=px / c[t] - 1 - S.COST, st=st,
                             xu=xr[x] / xr[t] - 1, rp=(c[t] - stop) / c[t]))
            # aynı hissede rastgele aynı uzunlukta pencere (kıyas)
        rng = np.random.default_rng(zlib.crc32(f'{sym}{dd}'.encode()))
        for N in (5, 10, 15, 20):
            for _ in range(3):
                t = int(rng.integers(max(20, len(c) - 4 * 252), len(c) - N - 1))
                if turn[t] >= S.MIN_TURNOVER:
                    rows.append(dict(sym=sym, tier=TIER[sym], kind='rastgele', N=N, d0=idx[t], d1=idx[t + N], y=np.nan, year=idx[t].year,
                                     ret=c[t + N] / c[t] - 1 - S.COST, ret_stop=np.nan, st='', xu=xr[t + N] / xr[t] - 1, rp=np.nan))
R = pd.DataFrame(rows); R['ex'] = R['ret'] - R['xu']
pickle.dump(R, open('div_res.pkl', 'wb'))
def line(g, lab):
    t = g['ex'].mean() / (g['ex'].std() / np.sqrt(len(g))) if len(g) > 2 else np.nan
    yrs = ' '.join(f"{y}:{v*100:+.1f}%" for y, v in g.groupby('year')['ex'].mean().items())
    return f"  {lab:34} n={len(g):4} ort %{g['ret'].mean()*100:+.2f} medyan %{g['ret'].median()*100:+.2f} kâr%{(g['ret']>0).mean()*100:3.0f} | endekse göre %{g['ex'].mean()*100:+.2f} (t={t:+.1f}) | {yrs}"
for tset in ['BIST 100', 'BIST TÜM']:
    T = R[R.tier.isin(S.TIER_SETS[tset])]
    print(f'\n===== {tset} (2022-11 sonrası hak kullanımları; maliyet %0,2 düşüldü)')
    for N in (5, 10, 15, 20):
        print(line(T[(T.kind == 'rastgele') & (T.N == N)], f'rastgele {N} gün'))
        print(line(T[(T.kind == 'önce') & (T.N == N)], f'hak kullanımdan {N} gün önce gir'))
    for N in (5, 10, 20):
        print(line(T[(T.kind == 'sonra') & (T.N == N)], f'hak kullanım günü gir, {N} gün tut'))
    print('  -- verime göre (önce 10 ve 15 gün):')
    for N in (10, 15):
        g = T[(T.kind == 'önce') & (T.N == N)]
        for lo, hi, lab in [(0, .02, 'verim < %2'), (.02, .05, 'verim %2–5'), (.05, 1, 'verim ≥ %5')]:
            gg = g[(g.y >= lo) & (g.y < hi)]
            if len(gg) > 5: print(line(gg, f'{N} gün önce · {lab}'))
