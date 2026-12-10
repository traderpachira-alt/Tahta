import pickle, json, numpy as np, pandas as pd
SP = "research/_veri"
D = pickle.load(open(f"{SP}/reg/data.pkl", "rb")); P = D["prices"]
X = P["XU100"]["Close"].dropna(); X.index = X.index.normalize()
closes = pd.DataFrame({s: df["Close"] for s, df in P.items() if s != "XU100"}); closes.index = closes.index.normalize()
closes = closes[~closes.index.duplicated()]
s50 = closes.rolling(50, min_periods=50).mean(); s200 = closes.rolling(200, min_periods=200).mean()
a50 = (closes > s50).sum(1) / s50.notna().sum(1); a200 = (closes > s200).sum(1) / s200.notna().sum(1)
M = pd.DataFrame({"x": X})
M["x_s50"] = X / X.rolling(50).mean() - 1; M["x_s200"] = X / X.rolling(200).mean() - 1
M["x_slope50"] = X.rolling(50).mean().pct_change(20)
M["x_r20"] = X.pct_change(20); M["x_r60"] = X.pct_change(60)
M["a50"] = a50.reindex(M.index); M["a200"] = a200.reindex(M.index)
M["a50_d10"] = M["a50"] - M["a50"].shift(10)
M = M.ffill()
# hisse göreli güç (60 gün, endekse göre)
rs60 = closes.pct_change(60).sub(X.reindex(closes.index).pct_change(60), axis=0)
T = json.load(open(f"{SP}/y26/trades.json")); cols = T["cols"]; ids = [u["id"] for u in T["strategies"]]
rows = []
for r in T["rows"]:
    x = dict(zip(cols, r)); x["sid"] = ids[x["k"]]
    if x["tf"] != "1D": continue
    d = pd.Timestamp(x["d0"])
    if d not in M.index: d = M.index[M.index.get_indexer([d], method="ffill")[0]]
    x.update(M.loc[d].to_dict())
    x["rs60"] = rs60[x["t"]].get(d, np.nan) if x["t"] in rs60 else np.nan
    x["y"] = x["d0"][:4]; x["per"] = "22-24" if x["d0"] < "2025" else "2025" if x["d0"] < "2026" else "2026"
    rows.append(x)
df = pd.DataFrame(rows); df.to_pickle(f"{SP}/reg/trades_feat.pkl")
print(len(df), df.groupby("sid").size().to_dict())
print(M.tail(3)[["x_s50","x_s200","x_slope50","a50","a200"]])
