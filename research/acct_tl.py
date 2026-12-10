import sys, pickle, json, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0, 'scripts')
import signals as S
from strategies import REGISTRY
D = pickle.load(open('ch_data.pkl', 'rb')); TIER = D['tier']
prices = {k: v for k, v in D['prices'].items() if k != 'XU100'}
CAP, RISK, MAXP = 100_000, 0.01, 20
orig = S.account
captured = {}
def acc(trades, *a, **k):
    captured.setdefault('last', []).append(trades)
    return orig(trades, CAP, RISK, MAXP)
S.account = acc
out = {}
for sid, st in REGISTRY.items():
    for tf in st.TIMEFRAMES:
        data = prices if tf == '1D' else D['h4']
        captured.clear()
        R = S.run(data, TIER, st, tf=tf)
        out[(sid, tf)] = R['accounts']
        # birleşik hesap için varsayılan varyantın BIST TÜM işlemleri: run içindeki sıra TIER_SETS x VARIANTS
        lst = captured['last']; V = list(st.VARIANTS); i = list(S.TIER_SETS).index('BIST TÜM') * len(V) + V.index(st.DEFAULT_V)
        out[(sid, tf, 'trades')] = lst[i]
S.account = orig
for (key), v in out.items():
    if len(key) == 3: continue
    sid, tf = key; st = REGISTRY[sid]
    print(f'\n{st.META["name"]} · {tf}')
    for tier, vs in v.items():
        for var, a in vs.items():
            if a: print(f"  {tier:9} {st.VARIANTS[var][:34]:34} {'*' if var == st.DEFAULT_V else ' '} {a['years']} yıl, {a['taken']:4} işlem → {a['final']:>12,.0f} ₺  (yıllık {a['cagr']*100:+.1f}%, en büyük düşüş -{a['mdd']*100:.0f}%)")
# birleşik: morning star günlük + Donchian günlük, BIST TÜM, varsayılan çıkışlar, tek hesap
both = out[('morningstar', '1D', 'trades')] + out[('donchian', '1D', 'trades')]
a = orig(both, CAP, RISK, MAXP)
print(f"\nBirleşik (morning star günlük + Donchian, BIST TÜM, tek hesap): {a['years']} yıl, {a['taken']} işlem → {a['final']:,.0f} ₺ (yıllık {a['cagr']*100:+.1f}%, düşüş -{a['mdd']*100:.0f}%)")
for r in (0.005, 0.01, 0.02):
    for nm, tr in [('MS 1G', out[('morningstar','1D','trades')]), ('Donchian', out[('donchian','1D','trades')])]:
        a = orig(tr, CAP, r, MAXP); print(f"  risk %{r*100:.1f} {nm:9} → {a['final']:>12,.0f} ₺ yıllık {a['cagr']*100:+.1f}% düşüş -{a['mdd']*100:.0f}%")
xu = D['prices']['XU100']['Close']; b = S.bench(D['prices']['XU100']); print('BIST100 al-tut', b, f"100.000 ₺ → {100000*(1+b['cagr'])**4:,.0f} ₺ (4 yıl)")
