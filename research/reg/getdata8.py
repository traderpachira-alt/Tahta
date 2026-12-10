import sys, pickle
from pathlib import Path
import pandas as pd, yfinance as yf
sys.path.insert(0, "scripts")
import fetch_data as fd, corpact
SP = "research/_veri"
tickers, tier, *_ = fd.load_universe(Path(f"{SP}/pvcache"))
syms = tickers + [fd.INDEX]
out = {}
for k in range(0, len(syms), 150):
    part = syms[k:k + 150]
    d = yf.download([s + ".IS" for s in part], start="2018-01-01", interval="1d", auto_adjust=False, actions=True, group_by="ticker", progress=False, threads=True)
    for s in part:
        if s + ".IS" not in d.columns.get_level_values(0): continue
        sub = d[s + ".IS"]
        cols = [c for c in ["Open", "High", "Low", "Close", "Volume", "Dividends", "Stock Splits"] if c in sub.columns]
        df = sub[cols].dropna(subset=["Close"])
        if "Dividends" not in df.columns: df = df.assign(Dividends=0.0)
        df = df[~df.index.duplicated(keep="last")].sort_index()
        if len(df) >= 300: out[s] = df
    print(k + len(part), "/", len(syms), "·", len(out), flush=True)
idx = out.pop(fd.INDEX)
rep = corpact.adjust_all(out)
print("kurumsal işlem düzeltmesi:", rep["n_events"], "olay,", rep["n_stocks"], "hisse · piyasa geneli günler:", rep["wide"][:10])
fx = yf.download("USDTRY=X", start="2017-12-01", interval="1d", auto_adjust=False, progress=False)["Close"]
fx = (fx.iloc[:, 0] if isinstance(fx, pd.DataFrame) else fx).dropna()
fx.index = pd.DatetimeIndex(fx.index).tz_localize(None).normalize()
now = float(fx.iloc[-1])
adj = {}
for s, df in out.items():
    i = pd.DatetimeIndex(df.index).tz_localize(None).normalize() if df.index.tz is not None else pd.DatetimeIndex(df.index).normalize()
    f = (now / fx.reindex(i, method="ffill")).bfill().to_numpy()
    x = df.copy(); x["Volume"] = x["Volume"].to_numpy() * f      # hacim bugünün TL'sine (likidite eşiği için)
    adj[s] = x
out["XU100"] = idx
adj["XU100"] = idx
pickle.dump({"prices": out, "prices_real": adj, "tier": tier, "fx": fx}, open(f"{SP}/reg/data8.pkl", "wb"))
first = pd.Series({s: df.index[0] for s, df in out.items() if s != "XU100"})
print("hisse:", len(out) - 1, "· 2019 başında verisi olan:", int((first < "2019-01-01").sum()), "· 2020 başında:", int((first < "2020-01-01").sum()))
