import pickle
import numpy as np, pandas as pd
SP = "research/_veri"
D = pickle.load(open(f"{SP}/ch_data.pkl", "rb")); P, T = D["prices"], D["tier"]
TR = pickle.load(open(f"{SP}/alltr_def3.pkl", "rb"))
OLD = ("morningstar", "donchian", "fvgpb"); NEW = ("sqzbrk", "sma200rt", "vwaprc", "msbrk")
nz = lambda x: pd.Timestamp(x).tz_localize(None) if pd.Timestamp(x).tz else pd.Timestamp(x)
pos = {}
for k, L in TR.items():
    for x in L:
        pos.setdefault(x["sym"], []).append((nz(x["d0"]), nz(x["d1"]), k))
def rallies(H, GAIN):
    out = []
    for sym, df in P.items():
        if T.get(sym) not in ("30", "50", "100", "TÜM"): continue
        df = df.dropna()
        if len(df) < 300: continue
        ix = df.index.tz_localize(None) if df.index.tz is not None else df.index
        c, v = df["Close"].to_numpy(), df["Volume"].to_numpy()
        s200 = pd.Series(c).rolling(200).mean().to_numpy()
        turn = pd.Series(c * v).rolling(20).mean().to_numpy()
        start = ix[-1] - pd.DateOffset(years=4); t = 250
        while t < len(c) - H:
            if ix[t] < start or not turn[t] >= 20e6: t += 1; continue
            seg = c[t:t + 1 + H]; fwd = seg[1:].max() / c[t] - 1
            if fwd >= GAIN and np.max(np.abs(np.diff(seg) / seg[:-1])) < 0.22:
                pk = t + 1 + int(np.argmax(seg[1:]))
                hit = {k for d0, d1, k in pos.get(sym, []) if d0 <= ix[t + 5] and d1 >= ix[t + 1]}
                out.append({"sym": sym, "A": c[t] < s200[t], "hit": hit, "days": pk - t, "gain": fwd}); t = pk + 1
            else: t += 1
    return pd.DataFrame(out)
for H, G in ((20, 0.25), (40, 0.25), (40, 0.35), (60, 0.25), (60, 0.50)):
    R = rallies(H, G)
    old = R.hit.apply(lambda h: bool(h & set(OLD))); anyh = R.hit.apply(bool)
    A = R[R.A]; Aany = A.hit.apply(bool)
    print(f"{H} gün ≥%{int(G*100)}: {len(R)} ralli (medyan {R.days.median():.0f} günde zirve) · eski 3 %{old.mean()*100:.0f} → 7 strateji %{anyh.mean()*100:.0f} · A bölgesi {len(A)} ralli, kapsama %{Aany.mean()*100:.0f}")
