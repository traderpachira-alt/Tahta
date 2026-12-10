import sys, pickle
import numpy as np, pandas as pd
SP = "research/_veri"
D = pickle.load(open(f"{SP}/ch_data.pkl", "rb"))
G = pd.read_pickle(f"{SP}/gaps.pkl")
TR = pickle.load(open(f"{SP}/alltr_def5.pkl", "rb"))
OLD = ("morningstar", "donchian", "fvgpb")
NEW = ("sqzbrk", "sma200rt", "vwaprc", "msbrk", "risebaby")
# işlem gün indeksleri: rallinin başlangıcından 5 işlem günü sonrası
idx = {s: (df.index.tz_localize(None) if df.index.tz is not None else df.index) for s, df in D["prices"].items()}
pos = {}
for k, L in TR.items():
    for x in L:
        pos.setdefault(x["sym"], []).append((pd.Timestamp(x["d0"]).tz_localize(None) if pd.Timestamp(x["d0"]).tz else pd.Timestamp(x["d0"]),
                                             pd.Timestamp(x["d1"]).tz_localize(None) if pd.Timestamp(x["d1"]).tz else pd.Timestamp(x["d1"]), k, x["pct"], x["r"]))
rows = []
for _, g in G.iterrows():
    ix = idx[g.sym]; i = ix.get_loc(g.d)
    d1, d5 = ix[min(i + 1, len(ix) - 1)], ix[min(i + 5, len(ix) - 1)]
    hit = {k: (pct, r) for d0, dd1, k, pct, r in pos.get(g.sym, []) if d0 <= d5 and dd1 >= d1}
    rows.append({**g.to_dict(), "hits": hit})
R = pd.DataFrame(rows)
def zone(x):
    if not x.above200: return "A · düşüş trendinden dönüş"
    if not x.trend: return "B · trend kuruluyor"
    if x.r20 < -0.05: return "C · trendde sert geri çekilme"
    if x.atrp < 0.3: return "D · trendde sıkışma"
    return "E · trend içinde, diğer"
R["z"] = R.apply(zone, axis=1)
old = R.hits.apply(lambda h: any(k in h for k in OLD))
new = R.hits.apply(lambda h: any(k in h for k in NEW))
anyc = old | new
print(f"Rallı: {len(R)} · eski 3 strateji (varsayılan çıkış) yakaladı: {old.sum()} (%{old.mean()*100:.0f}) · şimdi 7 strateji: {anyc.sum()} (%{anyc.mean()*100:.0f})")
missed = ~old
print(f"Eskilerin kaçırdığı {missed.sum()} ralliden yeni stratejilerle yakalanan: {(missed & new).sum()} (%{(missed & new).sum()/missed.sum()*100:.1f})")
print("\nYeni stratejilerin katkısı (eskilerin kaçırdıklarından):")
for k in NEW:
    m = missed & R.hits.apply(lambda h: k in h)
    only = missed & R.hits.apply(lambda h: set(h) & set(NEW) == {k})
    print(f"  {k:9} {m.sum():4}  (yalnızca bu strateji: {only.sum()})")
print("\nBölgelere göre (rally sayısı · eski · şimdi):")
for z, g in R.groupby("z"):
    o = g.hits.apply(lambda h: any(k in h for k in OLD)); a = g.hits.apply(lambda h: len(h) > 0)
    print(f"  {z:32} {len(g):5} · %{o.mean()*100:4.1f} → %{a.mean()*100:4.1f}")
print("\nEndeks grubuna göre:")
for t, g in R.groupby(R.tier.map(lambda x: 'BIST 100' if x in ('30','50','100') else 'TÜM dışı 100')):
    o = g.hits.apply(lambda h: any(k in h for k in OLD)); a = g.hits.apply(lambda h: len(h) > 0)
    print(f"  {t:14} {len(g):5} · %{o.mean()*100:4.1f} → %{a.mean()*100:4.1f}")
# yakalanan rallilerde işlemin aldığı pay
cap = []
for _, x in R[missed & new].iterrows():
    best = max((x.hits[k][0] for k in x.hits if k in NEW))
    cap.append(best / x.gain)
cap = np.array(cap)
print(f"\nYeni yakalananlarda işlemin rallinin ne kadarını aldığı (en iyi işlem, getiri / ralli zirvesi): medyan %{np.median(cap)*100:.0f}, ortalama %{cap.mean()*100:.0f}, zararla kapanan %{(cap<0).mean()*100:.0f}")
