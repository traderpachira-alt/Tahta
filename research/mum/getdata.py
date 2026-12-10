"""Arşivden 2010+ günlük veri → kurumsal işlem düzeltmesi → likidite için USD/TRY ile bugünün TL'sine çevrilmiş hacim."""
import sys, pickle
from pathlib import Path
import pandas as pd, yfinance as yf
sys.path.insert(0, "scripts")
import archive, corpact, fetch_data as fd
SP = "research/_veri"
P = archive.load_prices(Path(f"{SP}/veri"))
for s, df in P.items():
    P[s] = df[df["Close"] > 0].dropna(subset=["Open", "High", "Low", "Close"])
idx = P.pop("XU100", None)
rep = corpact.adjust_all(P)
print("hisse", len(P), "· kurumsal işlem", rep["n_events"], "· şüpheli", len(rep["suspicious"]), "· piyasa geneli", rep["wide"][:8])
tickers, tier, *_ = fd.load_universe(Path(f"{SP}/pvcache"))
fx = yf.download("USDTRY=X", start="2009-06-01", interval="1d", auto_adjust=False, progress=False)["Close"]
fx = (fx.iloc[:, 0] if isinstance(fx, pd.DataFrame) else fx).dropna()
fx.index = pd.DatetimeIndex(fx.index).tz_localize(None).normalize() if fx.index.tz is not None else pd.DatetimeIndex(fx.index).normalize()
now = float(fx.iloc[-1])
adj = {}
for s, df in P.items():
    f = (now / fx.reindex(df.index, method="ffill")).bfill().to_numpy()
    x = df.copy(); x["Volume"] = x["Volume"].to_numpy() * f
    adj[s] = x
first = pd.Series({s: df.index[0] for s, df in P.items()})
print("2010 başında verisi olan:", int((first < "2010-02-01").sum()), "· 2015:", int((first < "2015-01-01").sum()), "· 2019:", int((first < "2019-01-01").sum()),
      "· evrende olup arşivde olmayan:", len(set(tickers) - set(P)))
pickle.dump({"P": adj, "tier": tier, "idx": idx, "fx": fx}, open(f"{SP}/mum/data.pkl", "wb"))
