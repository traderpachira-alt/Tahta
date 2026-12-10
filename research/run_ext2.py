import sys, pickle
import numpy as np, pandas as pd
sys.path.insert(0, "scripts")
import signals
from strategies import REGISTRY, donchian, sqzbrk, msbrk
SP = "research/_veri"
D = pickle.load(open(f"{SP}/ext2/data.pkl", "rb"))
today = pd.Timestamp("2026-11-25")
KEYS = ("morningstar", "donchian", "sqzbrk", "fvgpb", "sma200rt", "vwaprc", "msbrk")
CFG = {"Kripto": (0.002, 0.005, False), "Forex": (0.0002, 0.001, True), "Madenler": (0.0005, 0.001, True)}
signals.RANDOM_PER_STOCK = 400
res = {}
for m, X in D.items():
    cost, rmin, synth = CFG[m]
    signals.COST = donchian.COST = sqzbrk.COST = msbrk.COST = cost
    signals.RISK_MIN = rmin
    for tf, P in X.items():
        prices = {}
        for k, v in P.items():
            v = v[v.index < today] if tf == "1D" else v.iloc[:-1]
            v = v.copy()
            if synth:
                v["turn"] = 1e12          # likidite eşiği bu piyasalarda anlamsız (forex'te hacim yok)
            prices[k] = v
        tiers = {k: "TÜM" for k in prices}
        span = f"{min(v.index[0] for v in prices.values()):%Y-%m} → {max(v.index[-1] for v in prices.values()):%Y-%m}"
        for k in KEYS:
            if m == "Forex" and k in ("sqzbrk", "vwaprc"):
                continue
            s = REGISTRY[k]
            r = signals.run(prices, tiers, s, tf=tf, years=10)
            res[(m, tf, k)] = {"stats": r["stats"]["BIST TÜM"], "acc": r["accounts"]["BIST TÜM"], "V": dict(s.VARIANTS), "DV": s.DEFAULT_V,
                               "name": s.META["name"], "span": span}
            st, ac = r["stats"]["BIST TÜM"][s.DEFAULT_V], r["accounts"]["BIST TÜM"][s.DEFAULT_V]
            print(f"{m:8} {tf} {s.META['name']:16} n{st.get('n',0):4} ort {st.get('avgR',0):+.2f}R rast {st.get('randR') or 0:+.2f}R · sınırlı {ac['final'] if ac else 0:>9,}", flush=True)
# al-tut kıyası (günlük, aynı test penceresi)
bh = {}
for m, X in D.items():
    for k, v in X["1D"].items():
        v = v[v.index < today]["Close"]
        bh[(m, k)] = float(v.iloc[-1] / v.iloc[250] - 1)
res["bh"] = bh
pickle.dump(res, open(f"{SP}/ext2/res.pkl", "wb"))
