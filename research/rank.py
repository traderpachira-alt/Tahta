import sys, pickle, warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd
sys.path.insert(0, 'scripts')
D = pickle.load(open('ch_data.pkl', 'rb')); TR = pickle.load(open('conc_trades.pkl', 'rb'))
P = D['prices']
# Sinyal anında bilinen özellikler (yalnızca o güne kadarki veri)
FEAT = {}
for sym, df in P.items():
    if sym == 'XU100': continue
    c, v = df['Close'], df['Volume']; idx = df.index.tz_localize(None) if df.index.tz is not None else df.index
    f = pd.DataFrame({'volx': (v / v.shift(1).rolling(20).mean()).to_numpy(), 'rs': (c / c.shift(63) - 1).to_numpy(),
                      'turn': (c * v).rolling(20).mean().to_numpy(), 'atrp': ((df['High'] - df['Low']).rolling(14).mean() / c).to_numpy()}, index=idx)
    FEAT[sym] = f
def feat(x, k):
    f = FEAT.get(x['sym']); d = pd.Timestamp(x['d0']); d = d.tz_localize(None) if d.tzinfo else d
    try: return float(f.at[d.normalize(), k])
    except Exception: return np.nan

def sim(trades, key, capital=100_000, risk=0.01, max_pos=20):
    T = sorted(trades, key=lambda x: (x['d0'], key(x)))
    days = sorted({x['d0'] for x in T} | {x['d1'] for x in T}); by = {}
    for x in T: by.setdefault(x['d0'], []).append(x)
    cash, op, peak, mdd, n, rs = capital, [], capital, 0.0, 0, []
    for d in days:
        for p in [p for p in op if p['d1'] <= d]: cash += p['pos'] * (1 + p['pct']); op.remove(p)
        eq = cash + sum(p['pos'] for p in op); peak = max(peak, eq); mdd = max(mdd, 1 - eq / peak)
        for x in by.get(d, []):
            if len(op) >= max_pos: break
            pos = min(eq * risk / max(x['rp'], 1e-6), cash)
            if pos < eq * 0.005: continue
            cash -= pos; op.append({'pos': pos, 'pct': x['pct'], 'd1': x['d1']}); n += 1; rs.append(x['r'])
    fin = cash + sum(p['pos'] * (1 + p['pct']) for p in op); yrs = max((days[-1] - days[0]).days / 365.25, .1)
    return fin, (fin / capital) ** (1 / yrs) - 1, mdd, n, np.mean(rs)

RULES = {
    'alfabetik (bugün)':          lambda x: x['sym'],
    'stop uzak önce (az nakit)':  lambda x: -x['rp'],
    'stop yakın önce':            lambda x: x['rp'],
    'hacim oranı yüksek önce':    lambda x: -np.nan_to_num(x['volx'], nan=-9),
    'göreli güç (3 ay) yüksek':   lambda x: -np.nan_to_num(x['rs'], nan=-9),
    'göreli güç düşük önce':      lambda x: np.nan_to_num(x['rs'], nan=9),
    'likidite yüksek önce':       lambda x: -np.nan_to_num(x['turn'], nan=-9),
    'likidite düşük önce':        lambda x: np.nan_to_num(x['turn'], nan=9e18),
}
cases = {'Morning star günlük · BIST TÜM': TR[('morningstar', '1D', 'BIST TÜM')], 'Morning star günlük · BIST 100': TR[('morningstar', '1D', 'BIST 100')],
         'Donchian · BIST 100': TR[('donchian', '1D', 'BIST 100')], 'Donchian · BIST TÜM': TR[('donchian', '1D', 'BIST TÜM')],
         'İkisi tek hesap · BIST TÜM': TR[('morningstar', '1D', 'BIST TÜM')] + TR[('donchian', '1D', 'BIST TÜM')]}
for lst in cases.values():
    for x in lst:
        for k in ('volx', 'rs', 'turn', 'atrp'): x.setdefault(k, feat(x, k))
CUT = pd.Timestamp('2025-01-01')
for name, tr in cases.items():
    print(f'\n### {name} ({len(tr)} sinyal) · 100.000 ₺')
    rng = np.random.default_rng(1)
    for risk in (0.01, 0.005):
        rnd = [sim(tr, (lambda x, s=rng.random(): 0) if False else (lambda x, r=rng.permutation(len(tr)), m={id(t): i for i, t in enumerate(tr)}: r[m[id(x)]]), risk=risk)[0] for _ in range(20)]
        print(f'  risk %{risk*100:.1f} — rastgele sıra (20 deneme): medyan {np.median(rnd):,.0f} ₺, aralık {min(rnd):,.0f} – {max(rnd):,.0f} ₺')
        for lab, key in RULES.items():
            fin, cagr, mdd, n, ar = sim(tr, key, risk=risk)
            a = sim([x for x in tr if pd.Timestamp(x['d0']).tz_localize(None) < CUT], key, risk=risk)
            b = sim([x for x in tr if pd.Timestamp(x['d0']).tz_localize(None) >= CUT], key, risk=risk)
            print(f'    {lab:28} {fin:>12,.0f} ₺ yıllık {cagr*100:+6.1f}% düşüş -{mdd*100:3.0f}% işlem {n:4} ort {ar:+.2f}R | 2022–24 yıllık {a[1]*100:+6.1f}% · 2025–26 yıllık {b[1]*100:+6.1f}%')
