import sys, pickle
import numpy as np, pandas as pd
sys.path.insert(0, "scripts")
import signals
from strategies import REGISTRY
SP = "research/_veri"
C = pickle.load(open(f"{SP}/ext4/c20.pkl", "rb"))
signals.RANDOM_PER_STOCK = 200
out = {}
orig = signals.account
for tf in ("4H", "1D"):
    P = C[tf]; T = {k: "TÜM" for k in P}
    for k in ("donchian", "fvgpb"):
        s = REGISTRY[k]; V = list(s.VARIANTS)
        calls = []
        signals.account = lambda tr, *a, **kw: (calls.append(list(tr)), orig(tr, *a, **kw))[1]
        r = signals.run(P, T, s, tf=tf, years=10)
        signals.account = orig
        out[(tf, k)] = {"stats": r["stats"]["BIST TÜM"], "acc": r["accounts"]["BIST TÜM"], "trades": dict(zip(V, calls[-len(V):])),
                        "V": dict(s.VARIANTS), "DV": s.DEFAULT_V, "name": s.META["name"], "active": [a for a in r["active"]], "recent": r["recent"]}
        print(tf, k, "tamam", flush=True)
# al-tut: eşit ağırlıklı 21 coin ve BTC, her zaman dilimindeki test penceresinde (ısınma sonrası)
bh = {}
for tf, warm in (("4H", 210), ("1D", 210)):
    P = C[tf]
    rets = {k: v["Close"].iloc[-1] / v["Close"].iloc[warm] - 1 for k, v in P.items() if len(v) > warm}
    btc = P["BTC-USD"]["Close"]
    bh[tf] = {"eq": float(np.mean(list(rets.values()))), "btc": float(btc.iloc[-1] / btc.iloc[warm] - 1),
              "start": str(P["BTC-USD"].index[warm])[:10], "end": str(P["BTC-USD"].index[-1])[:10], "coins": rets}
out["bh"] = bh
pickle.dump(out, open(f"{SP}/ext4/c20_res.pkl", "wb"))
