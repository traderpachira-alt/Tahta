import sys, pickle, warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd
sys.path.insert(0, 'scripts')
import signals as S
from strategies import REGISTRY
D = pickle.load(open('ch_data.pkl', 'rb')); TIER = D['tier']
prices = {k: v for k, v in D['prices'].items() if k != 'XU100'}
orig = S.account; cap = []
S.account = lambda tr, *a, **k: (cap.append(tr), None)[1]
TR = {}
for sid, st in REGISTRY.items():
    for tf in st.TIMEFRAMES:
        cap.clear(); S.run(prices if tf == '1D' else D['h4'], TIER, st, tf=tf)
        V = list(st.VARIANTS)
        for ti, tset in enumerate(S.TIER_SETS):
            TR[(sid, tf, tset)] = cap[ti * len(V) + V.index(st.DEFAULT_V)]
S.account = orig
pickle.dump(TR, open('conc_trades.pkl', 'wb'))

def sim(trades, capital=100_000, risk=0.01, max_pos=20, lev=False):
    """signals.account ile aynı mantık + kayıt: alınan / küçülen / kaçan işlemler, eşzamanlı pozisyon sayısı."""
    T = sorted(trades, key=lambda x: (x['d0'], x.get('sym', '')))
    days = sorted({x['d0'] for x in T} | {x['d1'] for x in T})
    by = {}
    for x in T: by.setdefault(x['d0'], []).append(x)
    cash, op, peak, mdd, maxo, maxexp = capital, [], capital, 0.0, 0, 0.0
    log = []
    for d in days:
        for p in [p for p in op if p['d1'] <= d]:
            cash += p['pos'] * (1 + p['pct']); op.remove(p)
        eq = cash + sum(p['pos'] for p in op); peak = max(peak, eq); mdd = max(mdd, 1 - eq / peak)
        for x in by.get(d, []):
            want = eq * risk / max(x['rp'], 1e-6)
            if len(op) >= max_pos: log.append((x, 'limit', 0)); continue
            pos = want if lev else min(want, cash)
            if pos < eq * 0.005: log.append((x, 'nakit', 0)); continue
            cash -= pos; op.append({'pos': pos, 'pct': x['pct'], 'd1': x['d1']})
            log.append((x, 'tam' if pos >= want * 0.999 else 'küçük', pos / want))
        maxo = max(maxo, len(op)); maxexp = max(maxexp, sum(p['pos'] for p in op) / max(eq, 1))
    fin = cash + sum(p['pos'] * (1 + p['pct']) for p in op)
    yrs = max((days[-1] - days[0]).days / 365.25, .1)
    return dict(final=fin, cagr=(fin / capital) ** (1 / yrs) - 1, mdd=mdd, maxo=maxo, maxexp=maxexp, log=log)

def conc(trades):
    days = pd.DatetimeIndex(sorted({x['d0'] for x in trades} | {x['d1'] for x in trades}))
    cnt = np.zeros(len(days), int)
    pos = {d: i for i, d in enumerate(days)}
    for x in trades:
        cnt[pos[x['d0']]:pos[x['d1']]] += 1
    return cnt.max(), np.median(cnt[cnt > 0]) if (cnt > 0).any() else 0, np.percentile(cnt, 95), days[cnt.argmax()]

for key in [('morningstar', '1D', 'BIST 100'), ('morningstar', '1D', 'BIST TÜM'), ('morningstar', '4H', 'BIST TÜM'),
            ('donchian', '1D', 'BIST 100'), ('donchian', '1D', 'BIST TÜM'), ('both', '1D', 'BIST TÜM')]:
    tr = TR[('morningstar', '1D', key[2])] + TR[('donchian', '1D', key[2])] if key[0] == 'both' else TR[key]
    mx, med, p95, when = conc(tr)
    b = sim(tr); L = b['log']
    st = {k: [x for x, s, f in L if s == k] for k in ('tam', 'küçük', 'limit', 'nakit')}
    r = lambda lst: np.mean([x['r'] for x in lst]) if lst else float('nan')
    fr = np.mean([f for x, s, f in L if s == 'küçük']) if st['küçük'] else float('nan')
    print(f"\n### {key[0]} {key[1]} {key[2]} — {len(tr)} sinyal")
    print(f"  Sinyallerin hepsine girilseydi aynı anda açık: en fazla {mx} ({when.date()}), medyan {med:.0f}, %95 dilim {p95:.0f}")
    print(f"  Hesap (100k, %1, 20 poz.): en fazla {b['maxo']} pozisyon; tam {len(st['tam'])} (ort {r(st['tam']):+.2f}R), küçültülmüş {len(st['küçük'])} (boyut ort %{fr*100:.0f}, ort {r(st['küçük']):+.2f}R),"
          f" kaçan: 20 sınırı {len(st['limit'])} (ort {r(st['limit']):+.2f}R), nakit yok {len(st['nakit'])} (ort {r(st['nakit']):+.2f}R)")
    for lab, kw in [('temel %1/20', {}), ('pozisyon sınırı yok', {'max_pos': 999}), ('%0,5 risk', {'risk': 0.005}), ('%0,5 risk, sınırsız', {'risk': 0.005, 'max_pos': 999}),
                    ('hepsine tam boyut (kaldıraçlı)', {'max_pos': 999, 'lev': True})]:
        z = sim(tr, **kw)
        print(f"    {lab:32} → {z['final']:>12,.0f} ₺  yıllık {z['cagr']*100:+6.1f}%  düşüş -{z['mdd']*100:.0f}%  en fazla {z['maxo']} poz., en yüksek toplam pozisyon = bakiyenin %{z['maxexp']*100:.0f}'i")
