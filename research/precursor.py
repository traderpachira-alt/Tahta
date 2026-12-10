import pickle, itertools
import numpy as np, pandas as pd
SP = "research/_veri"
D = pickle.load(open(f"{SP}/ch_data.pkl", "rb")); P, T = D["prices"], D["tier"]
frames = []
for sym, df in P.items():
    if T.get(sym) not in ("30", "50", "100", "TÜM"): continue
    df = df.dropna()
    if len(df) < 320: continue
    ix = df.index.tz_localize(None) if df.index.tz is not None else df.index
    o, h, l, c, v = (df[k].to_numpy(float) for k in ("Open", "High", "Low", "Close", "Volume"))
    cs, ls, hs, vs = pd.Series(c), pd.Series(l), pd.Series(h), pd.Series(v)
    s20, s50, s200 = (cs.rolling(k).mean() for k in (20, 50, 200))
    turn = (cs * vs).rolling(20).mean()
    d = cs.diff(); up = d.clip(lower=0).ewm(alpha=1/14).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1/14).mean()
    rsi = 100 - 100 / (1 + up / dn)
    tr = pd.concat([hs - ls, (hs - cs.shift()).abs(), (ls - cs.shift()).abs()], axis=1).max(axis=1)
    atrp = tr.rolling(14).mean() / cs
    sd = cs.rolling(20).std(); bbw = 4 * sd / s20
    obv = (np.sign(d.fillna(0)) * vs).cumsum()
    rng = (hs - ls).replace(0, np.nan)
    clv = ((cs - ls) / rng).fillna(0.5)
    lo20 = ls.rolling(20).min(); lo_prev = ls.shift(20).rolling(20).min()
    rsi_at_lo_now = rsi.rolling(20).min(); rsi_prev = rsi.shift(20).rolling(20).min()
    X = pd.DataFrame({
        "r5": cs / cs.shift(5) - 1, "r20": cs / cs.shift(20) - 1, "r60": cs / cs.shift(60) - 1,
        "dist_lo": cs / ls.rolling(250).min() - 1, "dd": cs / hs.rolling(250).max() - 1,
        "rsi": rsi, "vol5_20": vs.rolling(5).mean() / vs.shift(5).rolling(20).mean(), "volx": vs / vs.shift(1).rolling(20).mean(),
        "atr_rank": atrp.rolling(250, min_periods=120).rank(pct=True), "bbw_rank": bbw.rolling(250, min_periods=120).rank(pct=True),
        "obv_div": ((obv - obv.shift(20)) > 0) & ((cs - cs.shift(20)) < 0),
        "rsi_div": (lo20 < lo_prev) & (rsi_at_lo_now > rsi_prev),
        "clv5": clv.rolling(5).mean(), "above_s20": cs > s20, "above_s50": cs > s50, "s20_up": s20 > s20.shift(5),
        "range20": hs.rolling(20).max() / ls.rolling(20).min() - 1,
        "since_lo": pd.Series(np.arange(len(c))) - ls.rolling(250).apply(np.argmin, raw=True) - (np.arange(len(c)) - 249),
        "updays10": (d > 0).rolling(10).sum(), "gap_up": pd.Series(o) > hs.shift(1),
        "s50_vs_200": s50 / s200 - 1,
    })
    fwd = pd.Series(c[::-1]).rolling(20, min_periods=20).max()[::-1].shift(-1).to_numpy() / c - 1
    X["y"] = fwd >= 0.25
    X["yr"] = ix.year
    mask = (c < s200.to_numpy()) & (turn.to_numpy() >= 20e6) & (ix >= ix[-1] - pd.DateOffset(years=4)) & ~np.isnan(fwd)
    frames.append(X[mask])
A = pd.concat(frames).dropna()
base = A.y.mean()
print(f"A bölgesi (SMA200 altı, likit) gün sayısı {len(A)} · sonraki 20 günde ≥%25 yükseliş oranı (taban) %{base*100:.1f}")
conds = {}
for f in [c for c in A.columns if c not in ("y", "yr")]:
    s = A[f]
    if s.dtype == bool:
        conds[f"{f}"] = s; conds[f"not {f}"] = ~s
    else:
        qs = s.quantile([0.2, 0.4, 0.6, 0.8]).to_numpy()
        lab = ["en düşük %20", "%20–40", "%40–60", "%60–80", "en yüksek %20"]
        b = np.digitize(s, qs)
        for i in range(5):
            lo = s[b == i].min(); hi = s[b == i].max()
            conds[f"{f} {lab[i]} [{lo:.2f}…{hi:.2f}]"] = pd.Series(b == i, index=A.index)
rows = []
for k, m in conds.items():
    m = m.to_numpy()
    if m.sum() < 0.03 * len(A): continue
    p = A.y.to_numpy()[m].mean()
    p1 = A.y[(A.yr <= 2024).to_numpy() & m].mean(); p2 = A.y[(A.yr >= 2025).to_numpy() & m].mean()
    rows.append((p / base, k, m.sum(), p, p1, p2))
rows.sort(reverse=True)
b1, b2 = A.y[A.yr <= 2024].mean(), A.y[A.yr >= 2025].mean()
print(f"taban 2022–24 %{b1*100:.1f} · 2025–26 %{b2*100:.1f}\n\nEn yüksek kaldıraçlı tekil koşullar:")
for lift, k, n, p, p1, p2 in rows[:14]:
    print(f"  {lift:4.2f}× {k:45} n{n:6} oran %{p*100:4.1f} (22–24 %{p1*100:.1f} · 25–26 %{p2*100:.1f})")
print("\nEn düşük:")
for lift, k, n, p, p1, p2 in rows[-5:]:
    print(f"  {lift:4.2f}× {k:45} n{n:6} oran %{p*100:4.1f}")
# ikili birleşimler: farklı göstergelerden en iyi 12 koşul
top, seen = [], set()
for lift, k, n, p, p1, p2 in rows:
    f = k.split(" ")[0] if not k.startswith("not ") else k.split(" ")[1]
    if f in seen: continue
    seen.add(f); top.append(k)
    if len(top) == 12: break
pairs = []
for a, b in itertools.combinations(top, 2):
    m = (conds[a] & conds[b]).to_numpy()
    if m.sum() < 400: continue
    p = A.y.to_numpy()[m].mean()
    p1 = A.y[(A.yr <= 2024).to_numpy() & m].mean(); p2 = A.y[(A.yr >= 2025).to_numpy() & m].mean()
    pairs.append((p / base, a, b, m.sum(), p, p1, p2))
pairs.sort(reverse=True)
print("\nEn iyi ikili birleşimler (en az 400 gün):")
for lift, a, b, n, p, p1, p2 in pairs[:10]:
    print(f"  {lift:4.2f}× {a} + {b} · n{n} oran %{p*100:.1f} (22–24 %{p1*100:.1f} · 25–26 %{p2*100:.1f})")
A.to_pickle(f"{SP}/precursor_A.pkl")
