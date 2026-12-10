import sys, glob, os, pickle
import numpy as np, pandas as pd
sys.path.insert(0, "scripts")
import signals
from strategies import REGISTRY
SP = "research/_veri"
agg = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
H4, D1, q = {}, {}, []
for f in sorted(glob.glob(f"{SP}/cb/*_1h.pkl")):
    c = os.path.basename(f).split("_")[0]
    h = pd.read_pickle(f)
    h = h[(h.High >= h.Low) & (h.Close > 0)]
    gaps = h.index.to_series().diff() > pd.Timedelta(days=7)      # uzun veri boşluğu (ör. XRP'nin Coinbase'den çıkarıldığı dönem)
    if gaps.any():
        h = h[h.index >= gaps[gaps].index[-1]]
    x4 = h.resample("4h", origin="epoch", label="left", closed="left").agg(agg).dropna(subset=["Close"])
    x1 = h.resample("1D").agg(agg).dropna(subset=["Close"])
    x4 = x4.iloc[:-1]; x1 = x1.iloc[:-1]
    # veri kalitesi: eksik saatler ve aşırı hareketler
    exp = (h.index[-1] - h.index[0]) / pd.Timedelta(hours=1) + 1
    jumps = (x4.Close.pct_change().abs() > 0.4).sum()
    q.append((c, str(h.index[0])[:10], len(h), f"%{len(h)/exp*100:.0f} dolu", jumps))
    x4["Volume"] = x4["Volume"] * x4["Close"]; x1["Volume"] = x1["Volume"] * x1["Close"]   # hacim dolar cinsine
    H4[c] = x4; D1[c] = x1
print("Veri:", *q, sep="\n  ")
btc = D1["BTC"]["Close"]; s200 = btc.rolling(200).mean()
bull = (btc > s200)
signals.RANDOM_PER_STOCK = 300
out = {"q": q}
orig = signals.account
for tf, P in (("4H", H4), ("1D", D1)):
    T = {k: "TÜM" for k in P}
    for k in ("donchian", "fvgpb"):
        s = REGISTRY[k]; V = list(s.VARIANTS); calls = []
        signals.account = lambda tr, *a, **kw: (calls.append(list(tr)), orig(tr, *a, **kw))[1]
        r = signals.run(P, T, s, tf=tf, years=60)
        signals.account = orig
        out[(tf, k)] = {"stats": r["stats"]["BIST TÜM"], "acc": r["accounts"]["BIST TÜM"], "trades": dict(zip(V, calls[-len(V):])),
                        "V": dict(s.VARIANTS), "DV": s.DEFAULT_V, "name": s.META["name"]}
        print(tf, k, "tamam", flush=True)
out["bull"] = bull
eq = {}
for tf, P in (("4H", H4), ("1D", D1)):
    eq[tf] = {c: float(v.Close.iloc[-1] / v.Close.iloc[210] - 1) for c, v in P.items()}
out["bh"] = eq
pickle.dump(out, open(f"{SP}/cb/res.pkl", "wb"))
