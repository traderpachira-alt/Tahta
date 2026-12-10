import sys, pickle
import pandas as pd, yfinance as yf
sys.path.insert(0, "scripts")
import signals
from strategies import REGISTRY, donchian, sqzbrk, msbrk
SP = "research/_veri"
res = pickle.load(open(f"{SP}/ext2/res.pkl", "rb"))
prices = {}
for t in ("EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X", "USDCHF=X"):
    x = yf.download(t, period="730d", interval="1h", auto_adjust=True, progress=False)
    if isinstance(x.columns, pd.MultiIndex): x.columns = x.columns.get_level_values(0)
    x.index = x.index.tz_convert("UTC").tz_localize(None)
    d = x.resample("1D", offset="22h", label="right", closed="left").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna(subset=["Close"])
    d = d[d.index.dayofweek < 5].iloc[:-1]            # hafta sonu artıkları ve kapanmamış son gün çıkarılır
    d["turn"] = 1e12
    prices[t] = d
print({k: (len(v), str(v.index[0])[:10], str(v.index[-1])[:10], f"gövde=0 %{(v.Open == v.Close).mean()*100:.0f}") for k, v in prices.items()})
signals.RANDOM_PER_STOCK = 400
signals.COST = donchian.COST = sqzbrk.COST = msbrk.COST = 0.0002
signals.RISK_MIN = 0.001
for k in ("morningstar", "donchian", "fvgpb", "sma200rt", "msbrk"):
    s = REGISTRY[k]
    r = signals.run(prices, {p: "TÜM" for p in prices}, s, tf="1D", years=10)
    res[("Forex", "1D", k)] = {"stats": r["stats"]["BIST TÜM"], "acc": r["accounts"]["BIST TÜM"], "V": dict(s.VARIANTS), "DV": s.DEFAULT_V,
                               "name": s.META["name"], "span": f"{min(v.index[0] for v in prices.values()):%Y-%m} → {max(v.index[-1] for v in prices.values()):%Y-%m}"}
    st, ac = r["stats"]["BIST TÜM"][s.DEFAULT_V], r["accounts"]["BIST TÜM"][s.DEFAULT_V]
    print(f"Forex 1D {s.META['name']:16} n{st.get('n',0):4} ort {st.get('avgR',0):+.2f}R rast {st.get('randR') or 0:+.2f}R · sınırlı {ac['final'] if ac else 0:>9,}")
pickle.dump(res, open(f"{SP}/ext2/res.pkl", "wb"))
