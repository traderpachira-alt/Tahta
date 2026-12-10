import pandas as pd, numpy as np
SP = "research/_veri"
df = pd.read_pickle(f"{SP}/reg/trades_feat.pkl")
for sid in ("sma200rt", "fvgpb"):
    d = df[(df.sid == sid) & (df.d0 >= "2026-01-01")].copy(); d["m"] = d.d0.str[:7]
    g = d.groupby("m").agg(n=("r", "size"), ort=("r", "mean"), top=("r", "sum"), a200=("a200", "mean"), xs200=("x_s200", "mean"))
    print(sid); print(g.round(2).to_string())
# Strateji kendi sonucu filtresi: giriş gününden önce KAPANMIŞ son N işlemin toplam R'si > 0 ise gir
def eqf(d, N):
    d = d.sort_values("d0"); keep = []
    closed = d[["d1", "r"]].values
    for _, x in d.iterrows():
        prev = d[d.d1 < x.d0].sort_values("d1").tail(N)
        keep.append(len(prev) < N or prev.r.sum() > 0)
    return np.array(keep)
print("\nKendi sonucu filtresi (son N kapanan işlemin toplamı > 0): ort R kalan / elenen, işlem")
for sid in ("sma200rt", "fvgpb", "donchian", "risebaby", "msbrk", "vwaprc", "morningstar", "sqzbrk"):
    d = df[df.sid == sid].sort_values("d0").reset_index(drop=True)
    for N in (20, 40):
        m = eqf(d, N); out = f"{sid:12} N={N:2} "
        for p in ("22-24", "2025", "2026"):
            k = d[(d.per == p) & m]; e = d[(d.per == p) & ~m]
            out += f"| {p}: {k.r.mean():+.2f} ({len(k)}) / {(e.r.mean() if len(e) else float('nan')):+.2f} ({len(e)}) "
        out += f"| top {d[m].r.sum():+.0f} vs {d.r.sum():+.0f}"
        print(out)
