import pickle
import numpy as np, pandas as pd
SP = "research/_veri"
D = pickle.load(open(f"{SP}/ch_data.pkl", "rb")); P, T = D["prices"], D["tier"]
fr = []
for sym, df in P.items():
    if T.get(sym) not in ("30", "50", "100", "TÜM"): continue
    df = df.dropna()
    if len(df) < 320: continue
    ix = df.index.tz_localize(None) if df.index.tz is not None else df.index
    c, l, h, v = (df[k].to_numpy(float) for k in ("Close", "Low", "High", "Volume"))
    cs = pd.Series(c)
    s50, s200 = cs.rolling(50).mean(), cs.rolling(200).mean()
    turn = (cs * pd.Series(v)).rolling(20).mean()
    f20 = cs.shift(-20) / cs - 1
    mn = pd.Series(l[::-1]).rolling(20).min()[::-1].shift(-1).to_numpy() / c - 1
    mx = pd.Series(c[::-1]).rolling(20).max()[::-1].shift(-1).to_numpy() / c - 1
    X = pd.DataFrame({"r60": cs / cs.shift(60) - 1, "r20": cs / cs.shift(20) - 1, "r5": cs / cs.shift(5) - 1,
                      "a50": cs > s50, "range20": pd.Series(h).rolling(20).max() / pd.Series(l).rolling(20).min() - 1,
                      "dist_lo": cs / pd.Series(l).rolling(250).min() - 1, "f20": f20, "mn": mn, "mx": mx, "yr": ix.year})
    m = (c < s200.to_numpy()) & (turn.to_numpy() >= 20e6) & (ix >= ix[-1] - pd.DateOffset(years=4))
    fr.append(X[m])
A = pd.concat(fr).dropna()
def show(lab, m):
    g = A[m]
    print(f"  {lab:58} n{len(g):6} · 20g ort getiri %{g.f20.mean()*100:+5.1f} (medyan %{g.f20.median()*100:+.1f}) · ≥%25 yükseliş %{(g.mx>=0.25).mean()*100:4.1f} · 20g içinde ≥%15 düşüş %{(g.mn<=-0.15).mean()*100:4.1f}")
show("Tüm A bölgesi günleri", np.ones(len(A), bool))
show("60g ≤ −%25 düşüş + SMA50 üstünde", (A.r60 <= -0.25) & A.a50)
show("60g ≤ −%25 düşüş + 20g getiri ≥ +%3", (A.r60 <= -0.25) & (A.r20 >= 0.03))
show("20g getiri ≥ +%3 + 5g getiri ≤ −%6 (ilk itki + geri çekilme)", (A.r20 >= 0.03) & (A.r5 <= -0.06))
show("1y dipten ≥ +%51 + 20g aralık ≥ %33 (yüksek oynaklık)", (A.dist_lo >= 0.51) & (A.range20 >= 0.33))
show("1y dibe ≤ %7 yakın (dipte)", A.dist_lo <= 0.07)
for y in (2022, 2023, 2024, 2025, 2026):
    show(f"   {y}: 60g ≤ −%25 + SMA50 üstü", (A.r60 <= -0.25) & A.a50 & (A.yr == y))
