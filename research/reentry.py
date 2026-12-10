import sys, pickle
import numpy as np, pandas as pd
sys.path.insert(0, "scripts")
import signals as S
from strategies import donchian as DC
SP = "research/_veri"
D = pickle.load(open(f"{SP}/ch_data.pkl", "rb"))
TR = pickle.load(open(f"{SP}/alltr_def3.pkl", "rb"))
nz = lambda x: pd.Timestamp(x).tz_localize(None) if pd.Timestamp(x).tz else pd.Timestamp(x)
FR = {}
def fr(s):
    if s not in FR:
        df = D["prices"][s]
        F = S.frame(df); F["ix"] = df.index.tz_localize(None) if df.index.tz is not None else df.index
        FR[s] = F
    return FR[s]
def t20(F, t, e, st):
    n = len(F["c"])
    for i in range(t + 1, min(n, t + 21)):
        if F["l"][i] <= st: return (min(st, F["o"][i]) - e) / (e - st)
    return None if t + 20 >= n else (F["c"][t + 20] - e) / (e - st)
for W in (5, 10):
  print(f"\n=== Yeniden giriş penceresi: stoptan sonra {W} gün")
  for k in ("sma200rt", "vwaprc", "msbrk", "sqzbrk"):
    res = {"chan": [], "t20": [], "trail": []}; n_stop = n_re = 0
    for x in TR[k]:
        if x["st"] != "stop": continue
        F = fr(x["sym"]); ix = F["ix"]; c, l, atr = F["c"], F["l"], F["atr"]
        j0, j1 = ix.get_loc(nz(x["d0"])), ix.get_loc(nz(x["d1"]))
        e0 = c[j0]; n_stop += 1
        for q in range(j1 + 1, min(len(c) - 1, j1 + 1 + W)):
            if c[q] > e0:
                e = c[q]; st = max(np.min(l[j1:q + 1]) - 0.2 * atr[q], e - 3 * atr[q])
                if not (0.005 <= (e - st) / e <= 0.15): break
                n_re += 1
                cost = 0.002 * e / (e - st)
                r = DC.simulate(F, q, e, st, "chan", 60)
                if r["status"] != "open": res["chan"].append(r["r"])
                r = S.simulate(F, q, e, st, "trail", 60, (1.0, 1.0))
                if r["status"] != "open": res["trail"].append(r["r"])
                v = t20(F, q, e, st)
                if v is not None: res["t20"].append(v - cost)
                break
    base = np.mean([x["r"] for x in TR[k]])
    print(f"  {k:9} stop olan {n_stop} · yeniden giriş {n_re} (%{n_re/max(n_stop,1)*100:.0f}) · stratejinin kendi ortalaması {base:+.2f}R | "
          + " · ".join(f"{e} {np.mean(v):+.2f}R kârlı %{np.mean(np.array(v)>0)*100:.0f} (n{len(v)})" for e, v in res.items() if v))
