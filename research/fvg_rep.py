import sys, pickle, zlib, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0, 'scripts'); import signals as S
import fvg_pb_sim as FS
from fvg_pb import sim
rows = pickle.load(open('fvg_rows.pkl', 'rb'))
R = pd.DataFrame(rows)
def select(g, e):
    g = g[g.res.map(lambda r: r[e] is not None)].sort_values(['sym', 't'])
    keep, busy = [], {}
    for x in g.itertuples():
        if x.t <= busy.get(x.sym, -1): continue
        busy[x.sym] = x.res[e][2]; keep.append(x)
    return keep
def rand_r(sel, e, seed=0):
    out = []
    for x in sel:
        F = FS.frame(x.sym); n = len(F['c'])
        rng = np.random.default_rng(zlib.crc32(f'{x.sym}{x.t}{seed}'.encode()))
        cand = [t for t in rng.integers(210, n - 2, 30) if F['c'][t] > F['s200'][t] and F['s50'][t] > F['s200'][t] and F['turn'][t] >= S.MIN_TURNOVER]
        if not cand: continue
        t = int(cand[0]); entry = F['c'][t]; stop = entry * (1 - x.rp)
        r = sim(F, t, entry, stop, e, False)
        if r['status'] != 'open': out.append(r['r'])
    return np.mean(out) if out else np.nan
FILTERS = {'T': lambda g: g[g.up], 'T+G': lambda g: g[g.up & g.G], 'T+G+boyut≥0,3ATR': lambda g: g[g.up & g.G & (g['size'] >= 0.3)],
           'T+G+tepe≥2R': lambda g: g[g.up & g.G & (g.room >= 2)]}
out = []
for tset in ['BIST TÜM', 'BIST 100']:
    T = R[R.tier.isin(S.TIER_SETS[tset])]
    for ek in 'ABC':
        for sk in ('alt', 'alt-0.5ATR'):
            for fn, f in FILTERS.items():
                g = f(T[(T.ek == ek) & (T.sk == sk)])
                for e in ('2', '3', 'trail', 'chan'):
                    sel = select(g, e)
                    if len(sel) < 30: continue
                    rs = np.array([x.res[e][0] for x in sel])
                    out.append(dict(tset=tset, ek=ek, sk=sk, f=fn, e=e, n=len(rs), win=(rs > 0).mean(), avg=rs.mean(), sel=sel))
O = pd.DataFrame(out)
for tset in ['BIST TÜM', 'BIST 100']:
    print(f'\n===== {tset}: en iyi 12 (ortalama R) =====')
    top = O[O.tset == tset].sort_values('avg', ascending=False).head(12)
    for x in top.itertuples():
        rnd = rand_r(x.sel, x.e)
        acc = S.account([{'d0': s.d0, 'd1': s.idx[s.res[x.e][2]], 'pct': s.res[x.e][1], 'rp': s.rp, 'sym': s.sym} for s in x.sel], 100_000, 0.01, 20)
        by = pd.Series([s.res[x.e][0] for s in x.sel], index=[s.y for s in x.sel]).groupby(level=0).mean()
        print(f"  giriş {x.ek} · stop {x.sk:10} · {x.f:17} · çıkış {x.e:5} n={x.n:4} kâr%{x.win*100:3.0f} ort{x.avg:+.2f} rnd{rnd:+.2f} fark{x.avg-rnd:+.2f} | 100k→{acc['final']:,} {acc['cagr']*100:+.1f}%/-{acc['mdd']*100:.0f}% | " + ' '.join(f"{y}:{v:+.2f}" for y, v in by.items()))
    print(f'  -- giriş türlerine göre özet ({tset}, T+G, stop alt):')
    for ek in 'ABC':
        sub = O[(O.tset == tset) & (O.ek == ek) & (O.f == 'T+G') & (O.sk == 'alt')]
        print('   ', ek, ' '.join(f"{r.e}:{r.avg:+.2f}(n{r.n},%{r.win*100:.0f})" for r in sub.itertuples()))
