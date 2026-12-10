import sys, types, pickle
import numpy as np, pandas as pd
sys.path.insert(0, "scripts")
import signals
from strategies import sqzbrk as SQ
D = pickle.load(open("research/_veri/ch_data.pkl", "rb"))
W, THR, K = 10, 0.25, 2.5
LIM = 0.095

def locked(F, d):
    """Alınamayan gün: önceki kapanışa göre ≥ %9,5 ve günün en yükseğinde kapanış (tavanda alıcılı kapanış)."""
    c, h = F["c"], F["h"]
    return c[d] / c[d - 1] - 1 >= LIM and c[d] >= h[d] * 0.999

stats = {"sig": 0, "lock": 0, "series": [], "paid": []}
def make(mode, risk=0.005):
    m = types.SimpleNamespace(ID="risebaby", TIMEFRAMES=("1D",), VARIANTS={"chan": "Kanal çıkışı", "t20": "20 gün tut", "trail": "Takip stopu", "3": "Sabit 3R"},
                              DEFAULT_V="chan", CUSTOM_EXITS=("chan", "t20"), TRAIL=(1.0, 1.0), WARMUP=210, ACCOUNT_RISK=risk, META={"name": "Rise Baby"})
    def prep(F):
        if "_rb" not in F:
            c, o = F["c"], F["o"]; n = len(c)
            s200 = pd.Series(c).rolling(200).mean().to_numpy()
            rW = np.r_[np.full(W, np.nan), c[W:] / c[:-W] - 1]
            ok = (rW >= THR) & (c > s200)
            sig = {}
            for t in range(211, n):
                if not (ok[t] and not ok[t - 1]):
                    continue
                if mode == "ideal":
                    sig[t] = c[t]; continue
                d = t
                while d < n and locked(F, d):
                    d += 1
                if mode == "stats" and F.get("_count") is None:
                    stats["sig"] += 1; stats["lock"] += d > t; stats["series"].append(d - t)
                    stats["paid"].append(c[d] / c[t] - 1 if d < n else np.nan)
                if d >= n:
                    continue
                if mode == "close":          # serinin bittiği ilk alınabilir günün kapanışı (sinyal günü alınabilirse o gün)
                    sig[d] = c[d]
                elif mode == "open":         # sinyal günü alınabilirse kapanış; değilse seri bittikten sonraki ilk günün açılışı
                    if d == t:
                        sig[t] = c[t]
                    else:
                        sig[d - 1] = o[d]     # giriş d günü açılışında: motor d-1'i giriş mumu sayar, d mumundan itibaren yürütür
            F["_rb"] = (sig, s200)
        return F["_rb"]
    def signal(F, t):
        sig, _ = prep(F)
        if t < 210 or t not in sig or not np.isfinite(F["atr"][t]):
            return None
        e = sig[t]
        return {"entry": e, "stop": e - K * F["atr"][t]}
    m.signal = signal
    m.baseline_stop = lambda F, t: F["c"][t] - K * F["atr"][t]
    m.baseline_ok = lambda F, t: t >= 210 and bool(F["c"][t] > prep(F)[1][t])
    m.simulate = SQ.simulate
    return m

# 1) tavan istatistikleri (son 4 yıl)
for sym, df in D["prices"].items():
    if D["tier"].get(sym) not in ("30", "50", "100", "TÜM"): continue
    F = signals.frame(df)
    if F is None or len(F["c"]) < 260: continue
    F["c"] = F["c"]; mm = make("stats"); n = len(F["c"])
    mm.signal(F, n - 1)   # prep çalışsın
S = np.array(stats["series"]); P = np.array(stats["paid"])
print(f"Sinyal {stats['sig']} · sinyal günü tavanda (alınamaz) %{stats['lock']/stats['sig']*100:.0f}")
print(f"Tavan serisi uzunluğu (alınamayan gün): " + ", ".join(f"{k} gün %{(S==k).mean()*100:.0f}" for k in range(0, 5)) + f", 5+ gün %{(S>=5).mean()*100:.0f}")
print(f"Seri bitince giriş fiyatı sinyal kapanışına göre: medyan %{np.nanmedian(P[S>0])*100:+.0f}, ortalama %{np.nanmean(P[S>0])*100:+.0f} (yalnızca tavanda sinyal verenler)")
# 2) motorla: ideal / gerçekçi kapanış / gerçekçi açılış
for mode, lab in (("ideal", "İdeal: sinyal günü kapanışı"), ("close", "Gerçekçi A: tavan serisi bitince kapanış"), ("open", "Gerçekçi B: seri bitince ertesi açılış")):
    m = make(mode)
    r = signals.run(D["prices"], D["tier"], m, tf="1D")
    print(f"\n== {lab}")
    for g in ("BIST TÜM", "BIST 100"):
        for v, vn in m.VARIANTS.items():
            st, ac = r["stats"][g][v], r["accounts"][g][v]
            print(f"  {g:8} {vn:13} n{st['n']:5} %{st['win']*100:3.0f} {st['avgR']:+.2f}R rast {st['randR']:+.2f} PF {st['pf']} | sınırlı {ac['final']:>9,} (−%{ac['mdd']*100:.0f}) | sınırsız {ac['u']['final']:>10,} (−%{ac['u']['mdd']*100:.0f})")
    print("  yıllar (TÜM, kanal):", {y: (d['n'], d['avgR']) for y, d in r["stats"]["BIST TÜM"]["chan"]["byYear"].items()})
