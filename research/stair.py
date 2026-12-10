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
    c, h, l, v = (df[k].to_numpy(float) for k in ("Close", "High", "Low", "Volume"))
    cs = pd.Series(c); d = cs.diff()
    er10 = (cs - cs.shift(10)) / d.abs().rolling(10).sum()
    r10 = cs / cs.shift(10) - 1; r5 = cs / cs.shift(5) - 1
    up7 = (d > 0).rolling(7).sum()
    mx7 = (cs.pct_change().abs()).rolling(7).max()
    vr = pd.Series(v).rolling(5).mean() / pd.Series(v).shift(5).rolling(20).mean()
    s200 = cs.rolling(200).mean(); s50 = cs.rolling(50).mean(); s20 = cs.rolling(20).mean()
    hi20 = pd.Series(h).shift(1).rolling(20).max()
    turn = (cs * pd.Series(v)).rolling(20).mean()
    f20 = cs.shift(-20) / cs - 1
    mx = pd.Series(c[::-1]).rolling(20).max()[::-1].shift(-1).to_numpy() / c - 1
    mn = pd.Series(l[::-1]).rolling(20).min()[::-1].shift(-1).to_numpy() / c - 1
    X = pd.DataFrame({"er10": er10, "r10": r10, "r5": r5, "up7": up7, "mx7": mx7, "vr": vr, "below": cs < s200,
                      "trend": (cs > s200) & (s50 > s200), "a20": cs > s20, "nearhi": cs / hi20,
                      "f20": f20, "mx": mx, "mn": mn, "yr": ix.year})
    m = (turn.to_numpy() >= 20e6) & (ix >= ix[-1] - pd.DateOffset(years=4))
    fr.append(X[m])
A = pd.concat(fr).dropna()
def show(lab, mk):
    g = A[mk]
    p1 = g[g.yr <= 2024].f20.mean(); p2 = g[g.yr >= 2025].f20.mean()
    print(f"  {lab:62} n{len(g):6} · 20g ort %{g.f20.mean()*100:+5.1f} (22–24 %{p1*100:+.1f} · 25–26 %{p2*100:+.1f}) · ≥%25 ralli %{(g.mx>=0.25).mean()*100:4.1f} · ≥%15 düşüş %{(g.mn<=-0.15).mean()*100:4.1f}")
print("Tüm günler"); show("hepsi", np.ones(len(A), bool))
for zl, z in (("SMA200 altı", A.below), ("Trendde (SMA50>SMA200, fiyat üstünde)", A.trend), ("Diğer", ~A.below & ~A.trend)):
    print(f"\n{zl}")
    show("hepsi", z)
    show("düzgün yükseliş: ER10 ≥ 0,6, 10g getiri +%5…+%15", z & (A.er10 >= 0.6) & A.r10.between(0.05, 0.15))
    show("+ sessiz: 7 günde en büyük günlük hareket ≤ %4", z & (A.er10 >= 0.6) & A.r10.between(0.05, 0.15) & (A.mx7 <= 0.04))
    show("+ 7 günün ≥5'i artı", z & (A.er10 >= 0.6) & A.r10.between(0.05, 0.15) & (A.up7 >= 5))
    show("+ hacim artıyor (5g/20g ≥ 1,2)", z & (A.er10 >= 0.6) & A.r10.between(0.05, 0.15) & (A.vr >= 1.2))
    show("+ 20 günlük zirvenin %5 altında (kırılım öncesi)", z & (A.er10 >= 0.6) & A.r10.between(0.05, 0.15) & (A.nearhi < 0.95))
    show("çok düzgün: ER10 ≥ 0,8, 10g getiri +%5…+%20", z & (A.er10 >= 0.8) & A.r10.between(0.05, 0.20))
    show("hızlı: 10g getiri ≥ +%20", z & (A.r10 >= 0.20))
