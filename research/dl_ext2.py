import pickle, sys
import pandas as pd, yfinance as yf
d = sys.argv[1]
SETS = {
    "Kripto": {"daily": ["BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD", "XRP-USD"], "hourly": ["BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD", "XRP-USD"]},
    "Forex": {"daily": ["EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X", "USDCHF=X"], "hourly": ["EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X", "USDCHF=X"]},
    "Madenler": {"daily": ["GLD", "SLV", "PPLT", "PALL"], "hourly": ["GC=F", "SI=F", "PL=F", "PA=F"]},
}
def dl(tickers, period, interval):
    out = {}
    for t in tickers:
        x = yf.download(t, period=period, interval=interval, auto_adjust=True, progress=False)
        if isinstance(x.columns, pd.MultiIndex):
            x.columns = x.columns.get_level_values(0)
        x = x[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
        x.index = x.index.tz_convert("UTC").tz_localize(None) if x.index.tz is not None else x.index
        out[t] = x
    return out
def h4(df):
    r = df.resample("4h", origin="epoch", label="left", closed="left").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"})
    return r.dropna(subset=["Close"])
data = {}
for m, s in SETS.items():
    D = dl(s["daily"], "5y", "1d")
    H = {k: h4(v) for k, v in dl(s["hourly"], "730d", "1h").items()}
    data[m] = {"1D": D, "4H": H}
    for tf, X in data[m].items():
        print(m, tf, {k: (len(v), str(v.index[0])[:10], str(v.index[-1])[:16]) for k, v in X.items()})
pickle.dump(data, open(f"{d}/data.pkl", "wb"))
