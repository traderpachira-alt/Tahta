import sys
import numpy as np, pandas as pd
sys.path.insert(0, "research/_veri")
import lab
from lab import evaluate

def RB(F, W=10, thr=0.20, k=2.5, zone="s200", nolimit=False, delay=0):
    """Rise Baby: W günlük getiri ≥ thr olduğu ilk gün. zone: s200 = kapanış SMA200 üstü · trend = ayrıca SMA50 > SMA200 · none.
    nolimit: sinyal günü tavan (günlük ≥ %9,5 ve kapanış = en yüksek) ise alınmaz. delay=1: giriş ertesi günün kapanışında
    (o gün hâlâ koşul sağlanıyor ya da sağlanmıyor fark etmez; yalnızca tavan sonrası ilk alım fırsatı). Stop: giriş − k ATR."""
    c, h = F["c"], F["h"]
    rW = np.r_[np.full(W, np.nan), c[W:] / c[:-W] - 1]
    ok = rW >= thr
    if zone in ("s200", "trend"):
        ok &= c > F["s200"]
    if zone == "trend":
        ok &= F["s50"] > F["s200"]
    out = []
    for t in range(F["start"], len(c) - delay):
        if not (ok[t] and not ok[t - 1]):
            continue
        if nolimit and c[t] / c[t - 1] - 1 >= 0.095 and c[t] >= h[t] * 0.999:
            continue
        e = t + delay
        out.append((e, c[e] - k * F["atr"][e]))
    return out

ZUP = lambda F: F["c"] > F["s200"]
ZALL = lambda F: np.isfinite(F["s200"])
def line(name, r):
    g = lambda grp, ex: r.get((grp, ex), (0, np.nan, np.nan))
    (p1, r1), (p2, r2) = r[("p", "t20")]
    ex = " ".join(f"{e}:{g('BIST TÜM', e)[1]:+.2f}/{g('BIST TÜM', e)[1]-g('BIST TÜM', e)[2]:+.2f}" for e in ("t20", "chan", "trail", "2", "3"))
    print(f"{name:46} n{r['n']:5} | TÜM ort/fark {ex} | B100 t20 {g('BIST 100','t20')[1]:+.2f} (rast {g('BIST 100','t20')[2]:+.2f}) | 22–24 {p1-r1:+.2f} · 25–26 {p2-r2:+.2f} | örtüşme %{r['overlap']*100:.0f}", flush=True)

if __name__ == "__main__":
    lab.prep()
    runs = [("10g ≥%20 · 2,5 ATR (temel)", dict())]
    runs += [(f"{W}g ≥%{int(t*100)}", dict(W=W, thr=t)) for W, t in ((5, .10), (5, .15), (5, .20), (10, .15), (10, .25), (10, .30), (15, .20), (15, .25), (15, .30))]
    runs += [("10g ≥%20 · stop 2 ATR", dict(k=2.0)), ("10g ≥%20 · stop 3 ATR", dict(k=3.0))]
    runs += [("10g ≥%20 · tavan günleri hariç", dict(nolimit=True)), ("10g ≥%20 · giriş ertesi gün kapanış", dict(delay=1))]
    runs += [("10g ≥%20 · SMA50 > SMA200 de", dict(zone="trend")), ("10g ≥%20 · bölge filtresi yok", dict(zone="none"))]
    for name, kw in runs:
        z = ZALL if kw.get("zone") == "none" else ZUP
        r = evaluate(name, lambda F, kw=kw: RB(F, **kw), z, quiet=True)
        line(name, r)
