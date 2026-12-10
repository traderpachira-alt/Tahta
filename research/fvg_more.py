import sys, pickle, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0, 'scripts'); import signals as S
exec(open('fvg_rep.py').read().split('FILTERS =')[0])
TR = pickle.load(open('conc_trades.pkl', 'rb'))
def ts(x): d = pd.Timestamp(x); return d.tz_localize(None) if d.tzinfo else d
for tset in ['BIST 100', 'BIST TÜM']:
    T = R[R.tier.isin(S.TIER_SETS[tset])]
    g = T[(T.ek == 'C') & (T.up) & (T.G)]
    print(f'\n== {tset} · giriş C (teyitli dönüş), trend + üstte FVG yok ==')
    for sk in ('alt', 'alt-0.5ATR'):
        for e in ('trail', '3', 'chan'):
            sel = select(g[g.sk == sk], e); rs = np.array([x.res[e][0] for x in sel])
            acc = S.account([{'d0': s.d0, 'd1': s.idx[s.res[e][2]], 'pct': s.res[e][1], 'rp': s.rp, 'sym': s.sym} for s in sel], 100_000, 0.01, 20)
            a2 = S.account([{'d0': s.d0, 'd1': s.idx[s.res[e][2]], 'pct': s.res[e][1], 'rp': s.rp, 'sym': s.sym} for s in sel], 100_000, 0.005, 20)
            print(f"  stop {sk:10} çıkış {e:5} n={len(rs):4} kâr%{(rs>0).mean()*100:3.0f} ort{rs.mean():+.2f} rnd{rand_r(sel, e):+.2f} · ort. stop %{np.mean([s.rp for s in sel])*100:.1f} · süre {np.mean([s.res[e][2]-s.t for s in sel]):.0f} gün · %1 risk {acc['final']:,} ({acc['cagr']*100:+.1f}%/-{acc['mdd']*100:.0f}%) · %0,5 risk {a2['final']:,} ({a2['cagr']*100:+.1f}%/-{a2['mdd']*100:.0f}%)")
    sel = select(g[g.sk == 'alt'], 'chan')
    for k in ['donchian', 'morningstar']:
        tr = TR[(k, '1D', tset)]
        ov = sum(any(y['sym'] == x.sym and ts(y['d0']) <= ts(x.d0) + pd.Timedelta(days=5) and ts(y['d1']) >= ts(x.d0) for y in tr) for x in sel) / len(sel)
        m1 = pd.Series([x.res['chan'][1] for x in sel], index=pd.DatetimeIndex([ts(x.d0) for x in sel]).to_period('M')).groupby(level=0).mean()
        m2 = pd.Series([y['pct'] for y in tr], index=pd.DatetimeIndex([ts(y['d0']) for y in tr]).to_period('M')).groupby(level=0).mean()
        j = pd.concat([m1, m2], axis=1).dropna()
        print(f"  {k}: aynı hissede aynı anda açık %{ov*100:.0f} · aylık sonuç korelasyonu {j.corr().iloc[0,1]:+.2f}")
