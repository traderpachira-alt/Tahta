import pickle, numpy as np, pandas as pd
SP = "research/_veri"
Z = pickle.load(open(f"{SP}/reg/bt8_res.pkl", "rb")); RES, X = Z["res"], Z["xu"]

def sim(tr, risk, mult=None, limited=True, cap=100000):
    T_ = sorted(tr, key=lambda x: (x["d0"], x["sym"]))
    days = sorted({x["d0"] for x in T_} | {x["d1"] for x in T_}); by = {}
    for x in T_: by.setdefault(x["d0"], []).append(x)
    bal, op, tk, ms, pk, mdd, curve = float(cap), [], 0, 0, float(cap), 0.0, []
    for d in days:
        for p in [p for p in op if p["d1"] <= d]: bal += p["pos"] * p["pct"]; op.remove(p)
        pk = max(pk, bal); mdd = max(mdd, 1 - bal / pk); curve.append((d, bal))
        for x in by.get(d, []):
            m = (mult or {}).get(x.get("lvl"), 1.0)
            if m <= 0: continue
            pos = bal * risk * m / max(x["rp"], 1e-6); used = sum(p["pos"] for p in op)
            if limited and pos > bal - used: ms += 1; continue
            op.append({"pos": pos, "pct": x["pct"], "d1": x["d1"]}); tk += 1
    fin = bal + sum(p["pos"] * p["pct"] for p in op)
    c = pd.Series([v for _, v in curve], index=pd.DatetimeIndex([d for d, _ in curve]))
    yrs = (c.index[-1] - c.index[0]).days / 365.25
    ye = c.groupby(c.index.year).last(); prev = cap; yr = {}
    for y, v in ye.items(): yr[y] = round((v / prev - 1) * 100); prev = v
    w = c["2020-01-01":"2020-06-30"]; pan = round(float((1 - w / w.cummax()).max()) * 100, 1) if len(w) else None
    return dict(fin=round(fin), cagr=round(((fin / cap) ** (1 / yrs) - 1) * 100, 1), mdd=round(mdd * 100, 1), tk=tk, ms=ms, yr=yr, pan=pan)

xy = X.groupby(X.index.year).last(); xb = X[X.index < "2019-01-01"].iloc[-1]; prev = xb; xyr = {}
for y, v in xy.items():
    if y >= 2019: xyr[y] = round((v / prev - 1) * 100); prev = v
w = X["2020-01-01":"2020-06-30"]
print("BIST 100 yıllık %:", xyr, "· 2019 başından bugüne x", round(X.iloc[-1] / xb, 2), "· 2020 ilk yarı en büyük düşüş %", round(float((1 - w / w.cummax()).max()) * 100, 1))
print("\n=== Yıllara göre işlem başına R (işlem sayısı)")
for sid, r in RES.items():
    df = pd.DataFrame([{"y": x["d0"].year, "r": x["r"]} for x in r["H"]])
    g = df.groupby("y").r.agg(["size", "mean"])
    print(f"  {r['name']:16}", " · ".join(f"{y}: {m:+.2f} ({n})" for y, (n, m) in g.iterrows()), f"· tümü {df.r.mean():+.2f} ({len(df)}) · rastgele {r['stats'].get('randR')}")
print("\n=== 100.000 ₺ (Aralık 2018 → bugün), nakitle sınırlı | sınırsız")
for sid, r in RES.items():
    L = sim(r["H"], r["risk"]); U = sim(r["H"], r["risk"], limited=False)
    print(f"  {r['name']:16} sınırlı {L['fin']:>12,} ₺ yıllık %{L['cagr']:5.1f} düşüş −%{L['mdd']:4.1f} pandemi düşüşü −%{L['pan']} kaçan {L['ms']} | sınırsız {U['fin']:>14,} ₺ yıllık %{U['cagr']:5.1f} düşüş −%{U['mdd']:4.1f} pandemi −%{U['pan']} · yıllar {L['yr']}")
print("\n=== Pandemi: 20 Şubat – 31 Mart 2020 arasında açılan işlemler")
for sid, r in RES.items():
    t = [x for x in r["H"] if pd.Timestamp("2020-02-20") <= x["d0"] <= pd.Timestamp("2020-03-31")]
    t2 = [x for x in r["H"] if pd.Timestamp("2020-04-01") <= x["d0"] <= pd.Timestamp("2020-06-30")]
    f = lambda L: f"{len(L)} işlem, ort {np.mean([x['r'] for x in L]):+.2f}R, kârlı %{np.mean([x['r'] > 0 for x in L]) * 100:.0f}" if L else "işlem yok"
    print(f"  {r['name']:16} çöküş: {f(t)} | dönüş (Nis–Haz): {f(t2)}")
print("\n=== Piyasa kademesine göre işlem başına R · 2019–21 (yeni, kuralların seçilmediği dönem) / 2022–26")
for sid, r in RES.items():
    df = pd.DataFrame([{"lvl": x["lvl"], "r": x["r"], "p": "2019–21" if x["d0"].year <= 2021 else "2022–26"} for x in r["H"] if x["lvl"]])
    t = df.pivot_table(index="lvl", columns="p", values="r", aggfunc=["mean", "size"])
    print(f"  {r['name']:16}", " · ".join(f"k{int(l)}: {row[('mean','2019–21')]:+.2f} ({int(row[('size','2019–21')]) if not np.isnan(row[('size','2019–21')]) else 0}) / {row[('mean','2022–26')]:+.2f} ({int(row[('size','2022–26')]) if not np.isnan(row[('size','2022–26')]) else 0})" for l, row in t.iterrows()))
print("\n=== Kademe kuralları, yalnızca 2019–2021 işlemleriyle (yeni dönemde sınama) · nakitle sınırlı")
rules = {"Sabit": None, "A · kademe 1'de girme": {1: 0}, "F · kademe 1'de girme, 5'te yarım": {1: 0, 5: 0.5}}
for sid in ("donchian", "morningstar", "msbrk"):
    r = RES[sid]; H = [x for x in r["H"] if x["d0"].year <= 2021]
    print(f"  {r['name']}: " + " | ".join(f"{n}: {sim(H, r['risk'], m)['fin']:,} ₺ (−%{sim(H, r['risk'], m)['mdd']})" for n, m in rules.items()))
lv = Z["lvl_a200"]; lv.index = pd.DatetimeIndex(lv.index)
print("\nKademe 1 (SMA200 üstü < %25) olan günler:", sorted({d.strftime('%Y-%m') for d in lv[lv < 0.25].index}))
