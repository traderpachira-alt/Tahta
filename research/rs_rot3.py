exec(open('rs_rot2.py').read().split('# kıyaslar')[0])
VOL = R1.rolling(126).std()
def run2(universe, N, mode, cap=None, regime=True):
    mem = [t for t in C.columns if TIER.get(t) in universe]
    eq, curve, hold, rows = 1.0, [], [], []
    for i, d in enumerate(reb):
        t0 = C.index.get_loc(d) - 1; end = C.index.get_loc(reb[i + 1]) - 1 if i + 1 < len(reb) else len(C) - 1
        mom = (C.iloc[t0 - 21] / C.iloc[t0 - 126] - 1)[mem].dropna()
        mom = mom[TURN.iloc[t0][mom.index] >= 20e6]
        if cap is not None: mom = mom[mom <= cap]
        score = mom / VOL.iloc[t0][mom.index] if mode == 'vol' else mom
        on = not regime or XU.iloc[t0] > XU.iloc[t0 - 200:t0 + 1].mean()
        pick = list(score.dropna().sort_values(ascending=False).index[:N]) if on else []
        chg = len(set(pick) ^ set(hold)) / max(N, 1) / 2; hold = pick
        if pick:
            seg = C.iloc[t0:end + 1][pick].ffill(); path = (seg / seg.iloc[0]).mean(axis=1).values
        else: path = np.ones(end - t0 + 1)
        eqs = eq * path * (1 - chg * 2 * COST); curve += list(eqs[1:]); eq = eqs[-1]
        rows.append(dict(d=d, r=eqs[-1] / eqs[0] - 1, xu=XU.iloc[end] / XU.iloc[t0] - 1))
    curve = np.array(curve); yrs = (C.index[-1] - reb[0]).days / 365.25; df = pd.DataFrame(rows)
    ys = df.assign(y=df.d.dt.year).groupby('y').apply(lambda g: np.prod(1 + g.r) - 1)
    return eq, eq ** (1 / yrs) - 1, (1 - curve / np.maximum.accumulate(curve)).max(), ys
for uname, uni in [('BIST 100', ('30', '50', '100')), ('BIST TÜM', ('30', '50', '100', 'TÜM'))]:
    print(f'\n== {uname} (6 ay, son ay hariç, rejim filtresi açık)')
    for N in (10, 20):
        for mode, cap, lab in [('ret', None, 'ham getiri'), ('ret', 2.0, 'getiri, +%200 üstü hariç'), ('vol', None, 'oynaklığa göre'), ('vol', 2.0, 'oynaklığa göre, +%200 üstü hariç')]:
            f, cg, md, ys = run2(uni, N, mode, cap)
            print(f"  ilk {N:2} · {lab:34} → {f*1e5:>9,.0f} ₺ yıllık {cg:+6.1%} düşüş -{md:.0%} | " + ' '.join(f"{y}:{v:+.0%}" for y, v in ys.items()))
