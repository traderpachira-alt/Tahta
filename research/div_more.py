import sys, pickle, numpy as np, pandas as pd
sys.path.insert(0, 'scripts'); import signals as S
R = pickle.load(open('div_res.pkl', 'rb')); TR = pickle.load(open('conc_trades.pkl', 'rb'))
def acct(g, risk=0.01):
    tr = [dict(d0=r.d0, d1=r.d1, pct=r.ret_stop, rp=r.rp, sym=r.sym) for r in g.itertuples()]
    return S.account(tr, 100_000, risk, 20)
for tset in ['BIST 100', 'BIST TÜM']:
    T = R[R.tier.isin(S.TIER_SETS[tset]) & (R.kind == 'önce')]
    print(f'\n===== {tset}')
    for ymin in (0.02, 0.05):
        for N in (10, 15, 20):
            g = T[(T.N == N) & (T.y >= ymin)].copy()
            rR = (g.ret_stop / g.rp)
            a = acct(g)
            print(f"  verim ≥ %{ymin*100:.0f}, {N} gün önce: n={len(g):3} stoplu ort %{g.ret_stop.mean()*100:+.2f} (stop çalışan %{(g.st=='stop').mean()*100:.0f}) · ort {rR.mean():+.2f}R · "
                  f"100k (%1 risk) → {a['final']:,} ₺ yıllık {a['cagr']*100:+.1f}% düşüş -{a['mdd']*100:.0f}% · aynı anda en fazla {max(((g.d0<=d)&(g.d1>d)).sum() for d in g.d0)}")
    g = T[(T.N == 15) & (T.y >= 0.05)]
    print('  ay dağılımı (verim ≥ %5, 15 gün):', dict(g.d1.dt.month.value_counts().sort_index()))
    print('  yıl başına işlem:', dict(g.year.value_counts().sort_index()))
# örtüşme: aynı hissede aynı dönemde morning star / Donchian işlemi var mı; aylık sonuç korelasyonu
g = R[R.tier.isin(S.TIER_SETS['BIST TÜM']) & (R.kind == 'önce') & (R.N == 15) & (R.y >= 0.05)]
for k in [('morningstar', '1D', 'BIST TÜM'), ('donchian', '1D', 'BIST TÜM')]:
    tr = TR[k]; ov = 0
    for r in g.itertuples():
        if any(x['sym'] == r.sym and pd.Timestamp(x['d0']) < r.d1 and pd.Timestamp(x['d1']) > r.d0 for x in tr): ov += 1
    m1 = g.groupby(g.d1.dt.to_period('M'))['ret_stop'].sum()
    m2 = pd.Series([x['pct'] for x in tr], index=pd.DatetimeIndex([pd.Timestamp(x['d1']).tz_localize(None) if pd.Timestamp(x['d1']).tzinfo else pd.Timestamp(x['d1']) for x in tr]).to_period('M')).groupby(level=0).sum()
    j = pd.concat([m1, m2], axis=1).fillna(0)
    print(f'{k[0]}: temettü işlemlerinin %{ov/len(g)*100:.0f}\'i bu stratejiyle aynı hissede çakışıyor · aylık sonuç korelasyonu {j.corr().iloc[0,1]:+.2f}')
