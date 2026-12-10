import pickle, sys, time
import pandas as pd, yfinance as yf
d = sys.argv[1]
COINS = ["BTC", "ETH", "BNB", "SOL", "XRP", "DOGE", "ADA", "TRX", "AVAX", "LINK", "DOT", "LTC", "BCH", "NEAR", "XLM", "ATOM",
         "ETC", "UNI", "HBAR", "ICP", "FIL", "AAVE"]
def one(t, period, interval):
    for _ in range(4):
        try:
            x = yf.download(t, period=period, interval=interval, auto_adjust=True, progress=False)
            if isinstance(x.columns, pd.MultiIndex): x.columns = x.columns.get_level_values(0)
            if len(x):
                x = x[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
                x.index = x.index.tz_convert("UTC").tz_localize(None) if x.index.tz is not None else x.index
                return x
        except Exception as e:
            pass
        time.sleep(5)
    return None
H, D = {}, {}
for c in COINS:
    t = c + "-USD"
    h = one(t, "730d", "1h"); dd = one(t, "5y", "1d")
    if h is not None and len(h) > 5000:
        H[t] = h.resample("4h", origin="epoch", label="left", closed="left").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna(subset=["Close"]).iloc[:-1]
    if dd is not None and len(dd) > 400:
        D[t] = dd[dd.index < pd.Timestamp.utcnow().tz_localize(None).normalize()]
    time.sleep(1)
pickle.dump({"4H": H, "1D": D}, open(f"{d}/c20.pkl", "wb"))
print("4H:", len(H), sorted(H)); print("1D:", len(D))
print({k: (len(v), str(v.index[0])[:10]) for k, v in list(H.items())[:3]})
