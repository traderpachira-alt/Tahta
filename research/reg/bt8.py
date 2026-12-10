import sys, pickle
import numpy as np, pandas as pd
sys.path.insert(0, "scripts")
import signals, breadth, robust
from strategies import REGISTRY, divrun
SP = "research/_veri"
D = pickle.load(open(f"{SP}/reg/data8.pkl", "rb"))
P = {k: v for k, v in D["prices_real"].items() if k != "XU100"}; T = D["tier"]
X = D["prices"]["XU100"]["Close"]; X.index = pd.DatetimeIndex(X.index).tz_localize(None).normalize() if X.index.tz is not None else pd.DatetimeIndex(X.index).normalize()
# temettü takvimi (Temettü Rallisi): Yahoo temettüleri (bedelsize göre düzeltilmiş)
ev = {}
for t, df in P.items():
    dv = df["Dividends"]; dv = dv[dv > 0]
    ev[t] = [((d.tz_localize(None) if d.tzinfo else d), float(x)) for d, x in dv.items()]
divrun.EVENTS = ev
b = breadth.series(P, T); lv = robust.level_lookup(b["a200"])
out = {}
for sid, st in REGISTRY.items():
    if "1D" not in st.TIMEFRAMES: continue
    R = signals.run(P, T, st, years=8)
    H = R["history"]
    for x in H: x["lvl"] = lv(x["d0"])
    out[sid] = {"name": st.META["name"], "risk": getattr(st, "ACCOUNT_RISK", signals.ACCOUNT["risk"]), "H": H,
                "stats": R["stats"]["BIST TÜM"][st.DEFAULT_V], "acct": R["accounts"]["BIST TÜM"][st.DEFAULT_V]}
    print(sid, len(H), "işlem", "ilk", min(x["d0"] for x in H).date(), flush=True)
pickle.dump({"res": out, "lvl_a200": b["a200"], "xu": X}, open(f"{SP}/reg/bt8_res.pkl", "wb"))
