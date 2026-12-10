import sys, pickle
import numpy as np, pandas as pd, yfinance as yf
sys.path.insert(0, "scripts")
import signals
from strategies import REGISTRY
SP = "research/_veri"
E = pickle.load(open(f"{SP}/ext/ext_data.pkl", "rb"))
B = pickle.load(open(f"{SP}/ch_data.pkl", "rb"))
today = pd.Timestamp("2026-11-24")
def cut(d):
    out = {}
    for k, v in d.items():
        v = v.copy()
        if v.index.tz is not None: v.index = v.index.tz_localize(None)
        out[k] = v[v.index < today]
    return out
us, cr = cut(E["us"]), cut(E["crypto"])
sp100 = set(E["sp100"])
MK = {"BIST": (B["prices"], B["tier"]),
      "ABD (S&P 500)": (us, {k: ("100" if k in sp100 else "TÜM") for k in us}),
      "Kripto": (cr, {k: "TÜM" for k in cr})}
KEYS = ("morningstar", "donchian", "sqzbrk", "fvgpb", "sma200rt", "vwaprc", "msbrk")
res = {}
for m, (P, T) in MK.items():
    for k in KEYS:
        s = REGISTRY[k]
        r = signals.run(P, T, s, tf="1D")
        res[(m, k)] = {"stats": r["stats"], "accounts": r["accounts"], "V": dict(s.VARIANTS), "DV": s.DEFAULT_V, "name": s.META["name"]}
        st = r["stats"]["BIST TÜM"][s.DEFAULT_V]; ac = r["accounts"]["BIST TÜM"][s.DEFAULT_V]
        print(f"{m:14} {s.META['name']:16} n{st.get('n',0):5} ort {st.get('avgR',0):+.2f}R rast {st.get('randR') or 0:+.2f}R · sınırlı {ac['final'] if ac else 0:,}", flush=True)
# al-tut kıyası
bm = {}
for name, t in (("S&P 500", "^GSPC"), ("Bitcoin", "BTC-USD")):
    x = yf.download(t, period="5y", interval="1d", auto_adjust=True, progress=False)["Close"].squeeze()
    x.index = x.index.tz_localize(None) if x.index.tz is not None else x.index
    x = x[(x.index < today) & (x.index >= today - pd.DateOffset(years=4))]
    yrs = (x.index[-1] - x.index[0]).days / 365.25
    bm[name] = {"cagr": (x.iloc[-1] / x.iloc[0]) ** (1 / yrs) - 1, "mdd": float((1 - x / x.cummax()).max()), "final": 100000 * x.iloc[-1] / x.iloc[0]}
res["bench"] = bm
pickle.dump(res, open(f"{SP}/ext/ext_res.pkl", "wb"))
print(bm)
