import pickle, sys
import numpy as np
sys.path.insert(0, "scripts")
import signals
from strategies import REGISTRY
SP = "research/_veri"
R = pickle.load(open(f"{SP}/ext/ext_res.pkl", "rb"))
KEYS = ("morningstar", "donchian", "sqzbrk", "fvgpb", "sma200rt", "vwaprc", "msbrk")
for m in ("ABD (S&P 500)", "Kripto"):
    print(f"\n##### {m}")
    for k in KEYS:
        x = R[(m, k)]
        for g in (("BIST TÜM", "BIST 100") if m.startswith("ABD") else ("BIST TÜM",)):
            st = x["stats"][g]; best = max(x["V"], key=lambda v: (st[v].get("avgR", -9) - (st[v].get("randR") or 0)) if st[v].get("n") else -9)
            d = st[x["DV"]]; b = st[best]
            lab = "tümü" if g == "BIST TÜM" else "S&P 100"
            if g != "BIST TÜM":
                g2 = "BIST 100"; d = x["stats"][g2][x["DV"]]; st = x["stats"][g2]; best = max(x["V"], key=lambda v: (st[v].get("avgR", -9) - (st[v].get("randR") or 0)) if st[v].get("n") else -9); b = st[best]
            print(f"  {x['name']:16} {lab:7} varsayılan n{d.get('n',0):5} {d.get('avgR',0):+.2f}R (rast {d.get('randR') or 0:+.2f}) | en iyi çıkış {x['V'][best][:22]:22} {b.get('avgR',0):+.2f}R (rast {b.get('randR') or 0:+.2f})"
                  + (" | yıllar " + " ".join(f"{y[2:]}:{v['avgR']:+.2f}" for y, v in d.get('byYear', {}).items()) if lab == "tümü" else ""))
# Kripto: risk aralığı yüzünden elenen sinyaller
E = pickle.load(open(f"{SP}/ext/ext_data.pkl", "rb"))
import pandas as pd
cr = {k: v[v.index.tz_localize(None) < pd.Timestamp("2026-11-24")] if v.index.tz is not None else v[v.index < pd.Timestamp("2026-11-24")] for k, v in E["crypto"].items()}
tot = dropped = 0
for sym, df in cr.items():
    F = signals.frame(df)
    if F is None: continue
    for t in range(max(220, len(F["c"]) - 1008), len(F["c"])):
        s = REGISTRY["donchian"].signal(F, t)
        if s:
            tot += 1; rp = (s["entry"] - s["stop"]) / s["entry"]
            dropped += not (signals.RISK_MIN <= rp <= signals.RISK_MAX)
print(f"\nKripto Donchian ham sinyal {tot}, stop mesafesi %15'i aştığı için elenen {dropped} (%{dropped/max(tot,1)*100:.0f})")
