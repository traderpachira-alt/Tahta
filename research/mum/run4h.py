import sys, pickle, zlib
import numpy as np, pandas as pd
sys.path.insert(0, "scripts"); sys.path.insert(0, ".")
import signals, pat
from strategies import REGISTRY
D = pickle.load(open("data.pkl", "rb")); T = D["tier"]
P = pickle.load(open("h4.pkl", "rb"))
HOLD = signals.TIMEFRAMES["4H"]["hold"]

def random_ctx(st):
    out = []
    for sym, df in P.items():
        if T.get(sym) not in ("30", "50", "100", "TÜM"): continue
        F = signals.frame(df)
        if F is None: continue
        n = len(F["c"])
        cand = [t for t in range(st.WARMUP, n - 1) if F["turn"][t] >= signals.MIN_TURNOVER and st.ctx(F, t)]
        if not cand: continue
        rng = np.random.default_rng(zlib.crc32(sym.encode()))
        for t in rng.choice(cand, size=min(120, len(cand)), replace=False):
            e = F["c"][t]; s = st.baseline_stop(F, t)
            if not (signals.RISK_MIN <= (e - s) / e <= signals.RISK_MAX): continue
            r = signals.simulate(F, t, e, s, "trail", HOLD, (1.0, 1.0))
            if r["status"] != "open": out.append({"y": F["idx"][t].year, "d": F["idx"][t], "r": r["r"], "tier": T.get(sym)})
    return out

res = {}
for L in (10, 20):
    for m in (0.5, 0.0, 1.2):
        for fvg in (True, False):
            c = dict(L=L, m=m, fvg=fvg); st = pat.make("ham", c); st.WARMUP = 30
            R = signals.run(P, T, st, years=5, tf="4H")
            res[tuple(sorted(c.items()))] = {"H": R["history"], "randAll": R["stats"]["BIST TÜM"]["trail"]["randR"],
                                             "rndCtx": random_ctx(st) if fvg else None, "active": R["active"]}
            print(c, len(R["history"]), flush=True)
R = signals.run(P, T, REGISTRY["morningstar"], years=5, tf="4H")
res["ms"] = {"H": R["history"], "randAll": R["stats"]["BIST TÜM"]["trail"]["randR"]}
R = signals.run({s: df for s, df in D["P"].items() if s in P}, T, pat.make("ham", dict(L=10, m=0.5)), years=12)
res["d1_same"] = {"H": [x for x in R["history"] if x["d0"] >= pd.Timestamp("2024-02-01")]}
pickle.dump(res, open("res_4h.pkl", "wb"))
