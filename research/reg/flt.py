import pandas as pd, numpy as np
SP = "research/_veri"
df = pd.read_pickle(f"{SP}/reg/trades_feat.pkl")
F = {
  "yok": lambda d: np.ones(len(d), bool),
  "XU>SMA50": lambda d: d.x_s50 > 0,
  "XU>SMA200": lambda d: d.x_s200 > 0,
  "XU SMA50 eğimi>0": lambda d: d.x_slope50 > 0,
  "XU 20g getiri>-5%": lambda d: d.x_r20 > -0.05,
  "XU 20g getiri>0": lambda d: d.x_r20 > 0,
  "SMA50 üstü oran≥%40": lambda d: d.a50 >= 0.40,
  "SMA50 üstü oran≥%50": lambda d: d.a50 >= 0.50,
  "SMA200 üstü oran≥%40": lambda d: d.a200 >= 0.40,
  "SMA200 üstü oran≥%50": lambda d: d.a200 >= 0.50,
  "oran50 yükseliyor (10g)": lambda d: d.a50_d10 > 0,
  "XU>SMA50 ve oran50≥%40": lambda d: (d.x_s50 > 0) & (d.a50 >= 0.40),
  "hisse RS60>0": lambda d: d.rs60 > 0,
}
def rep(sid):
    d = df[df.sid == sid]
    print(f"\n=== {sid}  (ort R · işlem sayısı; kalan / elenen)")
    print(f"{'filtre':26}" + "".join(f"{p:>22}" for p in ("22-24", "2025", "2026")) + f"{'4 yıl top R':>14}")
    for name, f in F.items():
        m = np.asarray(f(d)); out = f"{name:26}"
        for p in ("22-24", "2025", "2026"):
            k = d[(d.per == p) & m]; e = d[(d.per == p) & ~m]
            out += f"{k.r.mean():+6.2f} {len(k):4} /{(e.r.mean() if len(e) else float('nan')):+6.2f} {len(e):4}"
        out += f"{d[m].r.sum():+9.0f} ({d[~m].r.sum():+.0f})"
        print(out)
for sid in ("sma200rt", "fvgpb"): rep(sid)
