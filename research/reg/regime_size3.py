"""Donchian Break: pozisyon büyüklüğünü piyasa kademesine (1–5) göre ayarlamak sonucu nasıl etkiler? (yalnızca araştırma)"""
import sys, pickle
import numpy as np, pandas as pd
sys.path.insert(0, "scripts")
import signals, breadth, robust
import importlib
STRAT = importlib.import_module('strategies.' + sys.argv[1])
SP = "research/_veri"
D = pickle.load(open(f"{SP}/reg/data.pkl", "rb")); P = {k: v for k, v in D["prices"].items() if k != "XU100"}; T = D["tier"]
R = signals.run(P, T, STRAT)
H = R["history"]
b = breadth.series(P, T); lvl_of = robust.level_lookup(b["a200"])
for x in H: x["lvl"] = lvl_of(x["d0"])
print("işlem:", len(H), "· kademe dağılımı:", pd.Series([x["lvl"] for x in H]).value_counts().sort_index().to_dict())
df = pd.DataFrame([{"lvl": x["lvl"], "r": x["r"], "y": x["d0"].year} for x in H])
print("kademe başına ort. R:", df.groupby("lvl").r.agg(["size", "mean"]).round(2).to_dict("index"))
BASE = getattr(STRAT, "ACCOUNT_RISK", signals.ACCOUNT["risk"])

def sim(tr, mult, limited=True, cap=100000):
    T_ = sorted(tr, key=lambda x: (x["d0"], x["sym"]))
    days = sorted({x["d0"] for x in T_} | {x["d1"] for x in T_}); by = {}
    for x in T_: by.setdefault(x["d0"], []).append(x)
    bal, op, tk, ms, pk, mdd, curve = float(cap), [], 0, 0, float(cap), 0.0, []
    for d in days:
        for p in [p for p in op if p["d1"] <= d]: bal += p["pos"] * p["pct"]; op.remove(p)
        pk = max(pk, bal); mdd = max(mdd, 1 - bal / pk); curve.append((d, bal))
        for x in by.get(d, []):
            m = mult.get(x["lvl"], 1.0) if x["lvl"] else 1.0
            if m <= 0: continue
            pos = bal * BASE * m / max(x["rp"], 1e-6); used = sum(p["pos"] for p in op)
            if limited and pos > bal - used: ms += 1; continue
            op.append({"pos": pos, "pct": x["pct"], "d1": x["d1"]}); tk += 1
    fin = bal + sum(p["pos"] * p["pct"] for p in op)
    yrs = (days[-1] - days[0]).days / 365.25
    c = pd.Series([v for _, v in curve], index=[d for d, _ in curve])
    yr = {y: round(float(g.iloc[-1] / g.iloc[0] - 1) * 100) for y, g in c.groupby(c.index.year) if len(g) > 5}
    return dict(son=round(fin), yillik=round(((fin / cap) ** (1 / yrs) - 1) * 100, 1), dusus=round(mdd * 100, 1),
                oran=round(((fin / cap) ** (1 / yrs) - 1) / mdd, 2), alinan=tk, kacan=ms, yillar=yr)

S = {
    "Sabit (bugünkü)":                    {1: 1, 2: 1, 3: 1, 4: 1, 5: 1},
    "A · kademe 1'de girme":               {1: 0, 2: 1, 3: 1, 4: 1, 5: 1},
    "B · kademe 1–2'de yarım":             {1: 0.5, 2: 0.5, 3: 1, 4: 1, 5: 1},
    "C · doğrusal (¼ ½ ¾ 1 1¼)":           {1: 0.25, 2: 0.5, 3: 0.75, 4: 1, 5: 1.25},
    "D · kötüde sıfır, iyide 1,5 kat":     {1: 0, 2: 0.5, 3: 1, 4: 1.25, 5: 1.5},
    "E · ters (kötüde büyük, iyide küçük)": {1: 1.25, 2: 1, 3: 0.75, 4: 0.5, 5: 0.25},
    "F · kademe 1'de girme, 5'te yarım":   {1: 0, 2: 1, 3: 1, 4: 1, 5: 0.5},
    "G · kademe 5'te 1,5 kat":             {1: 1, 2: 1, 3: 1, 4: 1, 5: 1.5},
}
for limited in (True, False):
    print(f"\n=== {'Nakitle sınırlı' if limited else 'Sınırsız'} hesap, 100.000 ₺, temel risk %{BASE*100:.1f}")
    for name, m in S.items():
        r = sim(H, m, limited)
        print(f"  {name:38} {r['son']:>12,} ₺ · yıllık %{r['yillik']:5.1f} · düşüş −%{r['dusus']:4.1f} · yıllık/düşüş {r['oran']:4.2f} · alınan {r['alinan']:4} · kaçan {r['kacan']:4} · yıllar {r['yillar']}")
# ortalama riski eşitleyerek (aynı ortalama pozisyon) karşılaştırma: çarpanları işlem ağırlıklı ortalaması 1 olacak şekilde ölçekle
print("\n=== Ortalama riski eşitlenmiş (çarpanlar, işlemlerin ortalaması 1 olacak şekilde ölçeklendi) · nakitle sınırlı")
cnt = pd.Series([x["lvl"] for x in H]).value_counts(normalize=True).to_dict()
for name, m in S.items():
    avg = sum(cnt.get(k, 0) * v for k, v in m.items())
    mm = {k: v / avg for k, v in m.items()} if avg > 0 else m
    r = sim(H, mm, True)
    print(f"  {name:38} {r['son']:>12,} ₺ · yıllık %{r['yillik']:5.1f} · düşüş −%{r['dusus']:4.1f} · yıllık/düşüş {r['oran']:4.2f} · kaçan {r['kacan']:4}")
