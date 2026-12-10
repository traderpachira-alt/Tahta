import sys, types, pickle
import numpy as np, pandas as pd
sys.path.insert(0, "scripts")
import signals
from strategies import donchian as DC, sqzbrk as SQ
D = pickle.load(open(f"research/_veri/ch_data.pkl", "rb"))
def make(W, thr, k=2.5, risk=0.01):
    m = types.SimpleNamespace(ID="risebaby", TIMEFRAMES=("1D",), VARIANTS={"chan": "Kanal çıkışı", "t20": "20 gün tut", "trail": "Takip stopu", "3": "Sabit 3R"},
                              DEFAULT_V="chan", CUSTOM_EXITS=("chan", "t20"), TRAIL=(1.0, 1.0), WARMUP=210, ACCOUNT_RISK=risk, META={"name": "Rise Baby"})
    def prep(F):
        if "_rb" not in F:
            c = F["c"]; s200 = pd.Series(c).rolling(200).mean().to_numpy()
            rW = np.r_[np.full(W, np.nan), c[W:] / c[:-W] - 1]
            ok = (rW >= thr) & (c > s200)
            F["_rb"] = (ok, s200)
        return F["_rb"]
    def signal(F, t):
        ok, _ = prep(F)
        if t < 210 or not (ok[t] and not ok[t - 1]) or not np.isfinite(F["atr"][t]):
            return None
        return {"entry": F["c"][t], "stop": F["c"][t] - k * F["atr"][t]}
    m.signal = signal
    m.baseline_stop = lambda F, t: F["c"][t] - k * F["atr"][t]
    m.baseline_ok = lambda F, t: t >= 210 and bool(F["c"][t] > prep(F)[1][t])
    m.simulate = SQ.simulate
    return m
for W, thr in ((10, 0.20), (10, 0.25), (15, 0.30)):
    for risk in (0.01, 0.005):
        m = make(W, thr, risk=risk)
        r = signals.run(D["prices"], D["tier"], m, tf="1D")
        print(f"\n== {W} gün ≥ %{int(thr*100)} · risk %{risk*100:.1f}")
        for g in ("BIST TÜM", "BIST 100"):
            for v, vn in m.VARIANTS.items():
                st, ac = r["stats"][g][v], r["accounts"][g][v]
                print(f"  {g:8} {vn:13} n{st['n']:5} %{st['win']*100:3.0f} {st['avgR']:+.2f}R rast {st['randR']:+.2f} PF {st['pf']} seri {st['streak']:3} | "
                      f"sınırlı {ac['final']:>10,} (yıllık %{ac['cagr']*100:+.0f}, −%{ac['mdd']*100:.0f}, kaçan {ac['missed']}) | sınırsız {ac['u']['final']:>11,} (−%{ac['u']['mdd']*100:.0f}, {ac['u']['maxExp']}×)")
        if risk == 0.01:
            print("  yıllar (TÜM, kanal):", {y: (d['n'], d['avgR']) for y, d in r["stats"]["BIST TÜM"]["chan"]["byYear"].items()})
