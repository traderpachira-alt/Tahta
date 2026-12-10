import sys, pickle
import numpy as np
sys.path.insert(0, "scripts")
import signals
from strategies import REGISTRY
D = pickle.load(open(sys.argv[1], "rb"))
for k in ("msbrk", "sma200rt", "vwaprc", "sqzbrk", "donchian", "fvgpb", "morningstar"):
    s = REGISTRY[k]; dv = s.DEFAULT_V
    print(f"\n== {s.META['name']} (varsayılan çıkış: {s.VARIANTS[dv]})")
    for W in (0, 5, 10):
        s.REENTRY = W
        calls = []
        orig = signals.account
        def spy(trades, *a, **kw):
            calls.append(trades); return orig(trades, *a, **kw)
        signals.account = spy
        r = signals.run(D["prices"], D["tier"], s, tf="1D")
        signals.account = orig
        for g in ("BIST TÜM", "BIST 100"):
            st, ac = r["stats"][g][dv], r["accounts"][g][dv]
            V = list(s.VARIANTS); tl = calls[-len(V):][V.index(dv)] if g == "BIST TÜM" else None
            extra = ""
            if tl is not None:
                re = [x["r"] for x in tl if x.get("re")]
                extra = f" · yeniden giriş {len(re)} işlem, ort {np.mean(re):+.2f}R" if re else ""
            print(f"  {'kapalı' if not W else f'{W} gün':7} {g:8} n{st['n']:4} kârlı %{st['win']*100:3.0f} ort {st['avgR']:+.2f}R | sınırlı {ac['final']:>9,} ₺ (−%{ac['mdd']*100:.0f}) · sınırsız {ac['u']['final']:>10,} ₺ (−%{ac['u']['mdd']*100:.0f}){extra}")
    s.REENTRY = 0
