"""Rise Baby 1 saatlik (BIST, arşivdeki saatlik çubuklar) ve 4 saatlik 0,8 ATR tamamlayıcı test."""
import sys, pickle, zlib
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, "scripts"); sys.path.insert(0, ".")
import signals, pat, archive, intraday
D = pickle.load(open("data.pkl", "rb")); T = D["tier"]; fx = D["fx"]; now = float(fx.iloc[-1])
signals.TIMEFRAMES["1H"] = {"name": "1 saat", "hold": 540, "bars_per_day": 9, "fmt": "%Y-%m-%d %H:%M"}

def to_h1(h, daily):
    """Saatlik çubuklar, her gün son kapanış düzeltilmiş günlük kapanışa eşitlenecek şekilde ölçeklenir; turn = önceki günün
    20 günlük ortalama işlem hacmi (intraday.to_h4 ile aynı mantık)."""
    h = h.dropna(subset=["Close"]).copy()
    day = h.index.normalize()
    dclose = daily["Close"].copy(); dclose.index = pd.DatetimeIndex(dclose.index).normalize()
    last = h.groupby(day)["Close"].last()
    fac = (dclose.reindex(last.index) / last).ffill().bfill()
    f = pd.Series(day, index=h.index).map(fac).to_numpy()
    if not np.isfinite(f).all(): return None
    for k in ("Open", "High", "Low", "Close"): h[k] = h[k] * f
    h["Volume"] = h["Volume"] / f
    turn = (daily["Close"] * daily["Volume"]).rolling(20).mean().shift(1); turn.index = pd.DatetimeIndex(turn.index).normalize()
    h["turn"] = pd.Series(day, index=h.index).map(turn).to_numpy()
    return h

H = archive.load_prices(Path("../veri"), "saatlik")
P1 = {}
for s, h in H.items():
    d = D["P"].get(s)
    if d is None: continue
    d = d.copy(); d["Volume"] = d["Volume"] / (now / fx.reindex(d.index, method="ffill").bfill()).to_numpy()
    g = to_h1(h, d)
    if g is not None and len(g) > 300: P1[s] = g
P4 = pickle.load(open("h4.pkl", "rb"))
print("1S hisse", len(P1), flush=True)

def random_ctx(P, st, hold):
    out = []
    for sym, df in P.items():
        if T.get(sym) not in ("30", "50", "100", "TÜM"): continue
        F = signals.frame(df)
        if F is None: continue
        n = len(F["c"])
        cand = [t for t in range(st.WARMUP, n - 1) if F["turn"][t] >= signals.MIN_TURNOVER and st.ctx(F, t)]
        if not cand: continue
        rng = np.random.default_rng(zlib.crc32(sym.encode()))
        for t in rng.choice(cand, size=min(150, len(cand)), replace=False):
            e = F["c"][t]; s = st.baseline_stop(F, t)
            if not (signals.RISK_MIN <= (e - s) / e <= signals.RISK_MAX): continue
            r = signals.simulate(F, t, e, s, "trail", hold, (1.0, 1.0))
            if r["status"] != "open": out.append({"y": F["idx"][t].year, "d": F["idx"][t], "r": r["r"], "tier": T.get(sym)})
    return out

res = {}
for tf, P, grid in (("1H", P1, [(L, m) for L in (10, 20) for m in (0.5, 0.8, 1.2)]), ("4H", P4, [(10, 0.8)])):
    hold = signals.TIMEFRAMES[tf]["hold"]
    for L, m in grid:
        for fvg in (True, False):
            c = dict(L=L, m=m, fvg=fvg); st = pat.make("ham", c); st.WARMUP = 30
            R = signals.run(P, T, st, years=5, tf=tf)
            res[(tf, L, m, fvg)] = {"H": R["history"], "rndCtx": random_ctx(P, st, hold) if fvg else None}
            print(tf, c, len(R["history"]), flush=True)
pickle.dump(res, open("res_1h.pkl", "wb"))
