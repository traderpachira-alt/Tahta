import pandas as pd, numpy as np, pickle
SP = "research/_veri"
df = pd.read_pickle(f"{SP}/reg/trades_feat.pkl")
D = pickle.load(open(f"{SP}/reg/data.pkl", "rb")); X = D["prices"]["XU100"]["Close"].dropna(); X.index = X.index.normalize()
dd = X / X.rolling(250, min_periods=120).max() - 1
df["xdd"] = [dd.asof(pd.Timestamp(d)) for d in df.d0]
F = {
  "yok": lambda d: np.ones(len(d), bool),
  "oran200≥%30": lambda d: d.a200 >= 0.30,
  "oran200≥%25": lambda d: d.a200 >= 0.25,
  "oran200≥%20": lambda d: d.a200 >= 0.20,
  "oran50≥%20": lambda d: d.a50 >= 0.20,
  "oran50≥%15": lambda d: d.a50 >= 0.15,
  "XU zirveden >-%15": lambda d: d.xdd > -0.15,
  "XU zirveden >-%20": lambda d: d.xdd > -0.20,
  "XU>SMA200·%95": lambda d: d.x_s200 > -0.05,
  "XU>SMA200·%90": lambda d: d.x_s200 > -0.10,
}
for sid in ("sma200rt", "fvgpb"):
    d = df[df.sid == sid]
    print(f"\n=== {sid}  ort R (işlem) kalan / elenen")
    for name, f in F.items():
        m = np.asarray(f(d)); out = f"{name:20}"
        for p in ("22-24", "2025", "2026"):
            k = d[(d.per == p) & m]; e = d[(d.per == p) & ~m]
            out += f"| {p} {k.r.mean():+.2f} ({len(k)}) / {(e.r.mean() if len(e) else float('nan')):+.2f} ({len(e)}) "
        out += f"| top {d[m].r.sum():+.0f}"
        print(out)
# filtre ne zaman kapalıydı?
M = df.drop_duplicates("d0").set_index("d0").sort_index()
for name, col, thr in (("oran200<%25", "a200", 0.25), ("XU zirveden <-%20", "xdd", -0.20)):
    off = M[M[col] < thr].index
    print(name, "kapalı gün (işlem günlerinden):", len(off), "ilk/son:", off.min() if len(off) else None, off.max() if len(off) else None,
          sorted({x[:7] for x in off}))
