import sys, pickle, json, numpy as np, pandas as pd
sys.path.insert(0, "scripts"); import breadth
SP = "research/_veri"
D = pickle.load(open(f"{SP}/reg/data.pkl", "rb")); P = {k: v for k, v in D["prices"].items() if k != "XU100"}
b = breadth.series(P, D["tier"])
h = b[b.index >= b.index[-1] - pd.DateOffset(years=4)]
ps = breadth.pulse_series(b[b.index >= h.index[0] - pd.DateOffset(days=40)], h).loc[h.index].dropna()
# geleceğe bakmayan sürüm: seviye dilimleri yalnızca o güne kadarki (en az 1 yıl) veriye göre
def pulse_nolook(b):
    out = []
    for i, d in enumerate(b.index):
        ref = b.iloc[max(0, i - 1000):i + 1]
        if len(ref) < 250: out.append(np.nan); continue
        out.append(float(breadth.pulse_series(b.iloc[max(0, i - 30):i + 1], ref)["score"].iloc[-1]))
    return pd.Series(out, index=b.index)
pn = pulse_nolook(b)
T = json.load(open(f"{SP}/reg/trades_live.json")); cols = T["cols"]; ids = [u["name"] for u in T["strategies"]]
rows = [dict(zip(cols, r)) for r in T["rows"]]
def bandn(x): return None if pd.isna(x) else 1 + sum(x >= t for t in (20, 40, 60, 80))
for lab, S in (("Nabız (4 yıllık dilim)", ps["score"]), ("Nabız (geleceğe bakmadan)", pn)):
    for r in rows:
        d = pd.Timestamp(r["d0"][:10]); r["b"] = bandn(S.asof(d))
    df = pd.DataFrame(rows); df = df[df.b.notna()]
    print(f"\n=== {lab}: bant 1 Kritik … 5 Güçlü · ort R (işlem) · kârlı")
    g = df.groupby("b").r.agg(["size", "mean", lambda x: (x > 0).mean(), "median"]); g.columns = ["n", "ort", "kârlı", "medyan"]; print(g.round(2).to_string())
    print("strateji × bant ort R:")
    print(df.pivot_table(index=df.k.map(lambda i: ids[i]), columns="b", values="r", aggfunc="mean").round(2).to_string())
    print("gün dağılımı:", (S.dropna().apply(bandn).value_counts(normalize=True).sort_index() * 100).round(0).to_dict())
    print("dönemlere göre (22-24 / 25-26):")
    df["p"] = np.where(df.d0 < "2025", "22-24", "25-26")
    print(df.pivot_table(index="p", columns="b", values="r", aggfunc="mean").round(2).to_string())
