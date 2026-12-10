import sys, pickle, json, numpy as np, pandas as pd
sys.path.insert(0, "scripts"); import breadth
SP = "research/_veri"
D = pickle.load(open(f"{SP}/reg/data.pkl", "rb")); P = {k: v for k, v in D["prices"].items() if k != "XU100"}
b = breadth.series(P, D["tier"])
X = D["prices"]["XU100"]["Close"]; X.index = X.index.normalize()
xs200 = X / X.rolling(200).mean() - 1; xs50 = X / X.rolling(50).mean() - 1
T = json.load(open(f"{SP}/reg/trades_live.json")); cols = T["cols"]; ids = [u["name"] for u in T["strategies"]]
df = pd.DataFrame([dict(zip(cols, r)) for r in T["rows"]]); df["d"] = pd.to_datetime(df.d0.str[:10])
df["a200"] = [b["a200"].asof(d) for d in df.d]; df["a50"] = [b["a50"].asof(d) for d in df.d]
df["xs200"] = [xs200.asof(d) for d in df.d]; df["xs50"] = [xs50.asof(d) for d in df.d]
df["p"] = np.where(df.d0 < "2025", "22-24", np.where(df.d0 < "2026", "2025", "2026"))
def show(lab, col, cuts):
    df["b"] = 1 + sum((df[col] >= c).astype(int) for c in cuts)
    print(f"\n=== {lab} {cuts}")
    t = df.pivot_table(index="p", columns="b", values="r", aggfunc=["mean", "size"]).round(2); print(t.to_string())
    print(df.groupby("b").r.agg(["size", "mean", "median", lambda x: (x > 0).mean()]).round(2).to_string())
    print(df.pivot_table(index=df.k.map(lambda i: ids[i]), columns="b", values="r", aggfunc="mean").round(2).to_string())
show("SMA200 üstü hisse oranı", "a200", [0.25, 0.40, 0.55, 0.70])
show("SMA50 üstü hisse oranı", "a50", [0.20, 0.35, 0.50, 0.65])
show("BIST100 / SMA200", "xs200", [-0.10, -0.03, 0.03, 0.10])
