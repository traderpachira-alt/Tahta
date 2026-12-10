"""Rise Baby 4 saatlik: kripto (Yahoo, USD) ve emtia vadelileri (Yahoo sürekli kontrat)."""
import sys, pickle, zlib
import numpy as np, pandas as pd
sys.path.insert(0, "scripts"); sys.path.insert(0, ".")
import signals, pat
X = pickle.load(open("../kripto/hourly.pkl", "rb"))
HOLD = 360   # ~60 gün (günde ~6 mum)

def h4(h):
    h = h.copy(); idx = pd.DatetimeIndex(h.index); h.index = idx.tz_convert("UTC") if idx.tz is not None else idx.tz_localize("UTC")
    g = h.resample("4h").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna(subset=["Close"])
    g.index = g.index.tz_localize(None)
    g["turn"] = 1e18
    return g

def random_ctx(P, st):
    out = []
    for sym, df in P.items():
        F = signals.frame(df); n = len(F["c"])
        cand = [t for t in range(st.WARMUP, n - 1) if st.ctx(F, t)]
        rng = np.random.default_rng(zlib.crc32(sym.encode()))
        for t in rng.choice(cand, size=min(400, len(cand)), replace=False):
            e = F["c"][t]; s = st.baseline_stop(F, t)
            if not (signals.RISK_MIN <= (e - s) / e <= signals.RISK_MAX): continue
            r = signals.simulate(F, t, e, s, "trail", HOLD, (1.0, 1.0))
            if r["status"] != "open": out.append({"sym": sym, "d": F["idx"][t], "y": F["idx"][t].year, "r": r["r"]})
    return out

signals.TIMEFRAMES["X4"] = {"name": "4 saat", "hold": HOLD, "bars_per_day": 6, "fmt": "%Y-%m-%d %H:%M"}
res = {}
for grp, cost, rmin in (("crypto", 0.002, 0.005), ("comm", 0.0005, 0.002)):
    signals.COST, signals.RISK_MIN = cost, rmin
    P = {s: h4(h) for s, h in X[grp].items()}
    T = {s: "TÜM" for s in P}
    print(grp, len(P), "varlık · mum/varlık", int(np.mean([len(g) for g in P.values()])), "· ilk", min(g.index[0] for g in P.values()), flush=True)
    for m in (0.5, 0.8, 1.2):
        for fvg in (True, False):
            c = dict(L=10, m=m, fvg=fvg); st = pat.make("ham", c); st.WARMUP = 30
            R = signals.run(P, T, st, years=5, tf="X4")
            res[(grp, m, fvg)] = {"H": R["history"], "rndCtx": random_ctx(P, st) if fvg else None, "cost": cost, "rmin": rmin}
            print(" ", c, len(R["history"]), flush=True)
pickle.dump(res, open("res_x.pkl", "wb"))
