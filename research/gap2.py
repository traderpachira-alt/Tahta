import sys, pickle
import numpy as np, pandas as pd
D = pickle.load(open(sys.argv[1], "rb")); prices, tiers = D["prices"], D["tier"]
cap = pickle.load(open(sys.argv[2], "rb"))
cov = {}
for k, L in cap.items():
    for x in L:
        cov.setdefault(x["sym"], []).append((x["d0"], x["d1"], k))
H, GAIN = 20, 0.25
rows = []
for sym, df in prices.items():
    if tiers.get(sym) not in ("30", "50", "100", "TÜM"): continue
    df = df.dropna()
    if len(df) < 300: continue
    idx = df.index.tz_localize(None) if df.index.tz is not None else df.index
    c, h, l, v = df["Close"].to_numpy(), df["High"].to_numpy(), df["Low"].to_numpy(), df["Volume"].to_numpy()
    r = np.diff(c) / c[:-1]
    if np.nanmax(np.abs(r[-1000:])) > 0.35: pass
    cs = pd.Series(c); s50, s200 = cs.rolling(50).mean().to_numpy(), cs.rolling(200).mean().to_numpy()
    turn = pd.Series(c * v).rolling(20).mean().to_numpy()
    tr = np.maximum(h[1:] - l[1:], np.maximum(abs(h[1:] - c[:-1]), abs(l[1:] - c[:-1])))
    atr = pd.Series(np.r_[np.nan, tr]).rolling(14).mean().to_numpy() / c
    atrp = pd.Series(atr).rolling(250).rank(pct=True).to_numpy()
    hi250 = pd.Series(h).rolling(250).max().to_numpy(); lo250 = pd.Series(l).rolling(250).min().to_numpy()
    delta = cs.diff(); up = delta.clip(lower=0).ewm(alpha=1/14).mean(); dn = (-delta.clip(upper=0)).ewm(alpha=1/14).mean()
    rsi = (100 - 100 / (1 + up / dn)).to_numpy()
    start = idx[-1] - pd.DateOffset(years=4)
    t = 250
    while t < len(c) - H:
        if idx[t] < start or not turn[t] >= 20e6:
            t += 1; continue
        fwd = c[t + 1:t + 1 + H].max() / c[t] - 1
        # tek günlük >%22 hareket (veri hatası) içeren aralıkları atla
        seg = np.abs(np.diff(c[t:t + 1 + H]) / c[t:t + H])
        if fwd >= GAIN and seg.max() < 0.22:
            peak_i = t + 1 + int(np.argmax(c[t + 1:t + 1 + H]))
            hit = [k for (d0, d1, k) in cov.get(sym, []) if d0 <= idx[min(t + 5, len(c) - 1)] and d1 >= idx[t + 1]]
            rows.append({"sym": sym, "tier": tiers[sym], "d": idx[t], "gain": fwd, "y": idx[t].year,
                         "hit": ",".join(sorted(set(hit))) or "-",
                         "above200": c[t] > s200[t], "trend": c[t] > s200[t] and s50[t] > s200[t],
                         "r20": c[t] / c[t - 20] - 1, "r60": c[t] / c[t - 60] - 1,
                         "fromHi": c[t] / hi250[t] - 1, "fromLo": c[t] / lo250[t] - 1,
                         "atrp": atrp[t], "rsi": rsi[t],
                         "vol5": v[t + 1:t + 6].mean() / max(v[t - 20:t].mean(), 1)})
            t = peak_i + 1
        else:
            t += 1
R = pd.DataFrame(rows)
R.to_pickle(sys.argv[3])
print("Büyük yükseliş (20 günde ≥%25):", len(R), "| hiçbir stratejide yakalanmayan:", (R.hit == "-").sum(), f"(%{(R.hit=='-').mean()*100:.0f})")
print(R.groupby("tier").apply(lambda g: f"{len(g)} hareket, yakalanmayan %{(g.hit=='-').mean()*100:.0f}"))
M = R[R.hit == "-"]; C = R[R.hit != "-"]
def prof(g, lab):
    print(f"\n{lab} ({len(g)}): SMA200 üstü %{g.above200.mean()*100:.0f}, tam trend %{g.trend.mean()*100:.0f}, "
          f"öncesi 20g medyan %{g.r20.median()*100:.0f}, 60g medyan %{g.r60.median()*100:.0f}, "
          f"1y tepeye uzaklık medyan %{g.fromHi.median()*100:.0f}, 1y dipten medyan +%{g.fromLo.median()*100:.0f}, "
          f"ATR dilimi medyan {g.atrp.median():.2f}, RSI medyan {g.rsi.median():.0f}, hacim (sonraki 5g / önceki 20g) medyan {g.vol5.median():.1f}x, kazanç medyan %{g.gain.median()*100:.0f}")
prof(C, "Yakalanan"); prof(M, "Yakalanmayan")
# Yakalanmayanları bölgelere ayır
def zone(x):
    if not x.above200: return "A. Düşüş trendinden dönüş (SMA200 altı)"
    if not x.trend: return "B. Trend kuruluyor (SMA200 üstü, SMA50 henüz altında)"
    if x.r20 < -0.05: return "C. Trendde sert geri çekilme sonrası"
    if x.atrp < 0.3: return "D. Trendde sıkışma (düşük oynaklık) sonrası"
    return "E. Trend içinde, diğer"
M = M.assign(z=M.apply(zone, axis=1)); C = C.assign(z=C.apply(zone, axis=1))
print("\nYakalanmayan bölgeler:"); print(M.z.value_counts().to_string())
print("\nYakalananlar bölgeleri:"); print(C.z.value_counts().to_string())
A = M[M.z.str.startswith("A")]
print(f"\nA bölgesi alt profil: 1y dibe yakın (<%15) %{(A.fromLo<0.15).mean()*100:.0f}, RSI<35 %{(A.rsi<35).mean()*100:.0f}, öncesi 20g ≤ −%10 %{(A.r20<=-0.10).mean()*100:.0f}, hacim patlaması ≥2x %{(A.vol5>=2).mean()*100:.0f}")
print("Yıllara göre yakalanmayan oranı:", R.groupby("y").apply(lambda g: f"%{(g.hit=='-').mean()*100:.0f}/{len(g)}").to_dict())
