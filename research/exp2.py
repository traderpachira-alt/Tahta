import sys
import numpy as np, pandas as pd
sys.path.insert(0, "research/_veri")
import lab
from lab import evaluate
from exp1 import ALL, ZA, avwap_from_high, weekly, rng_max, rng_min, C2, W1


def A3v(F, dd=0.30, min_age=40, volx=0.0, week_end=False):
    c, out = F["c"], []
    av, anc = avwap_from_high(F)
    _, end, _ = weekly(F)
    for t in range(F["start"], len(c)):
        a = anc[t]
        if a < 0 or t - a < min_age or not np.isfinite(av[t]):
            continue
        if not np.min(F["l"][a:t + 1]) <= F["h"][a] * (1 - dd):
            continue
        if not (c[t] > av[t] and c[t - 1] <= av[t - 1]) or anc[t - 1] != a:
            continue
        if np.any(c[a + 5:t] > av[a + 5:t]):
            continue
        if volx and not F["v"][t] >= volx * F["v20"][t]:
            continue
        if week_end:
            # haftanın son gününe kadar üstünde kalırsa hafta kapanışında giriş
            e = t
            while e < len(c) and not end[e]:
                e += 1
            if e >= len(c) or not c[e] > av[e]:
                continue
            t = e
        out.append((t, c[t] - 2 * F["atr"][t]))
    return out


def C2v(F, tol=1.03, ext=1.20, rising=True):
    c, h, l, s200, out = F["c"], F["h"], F["l"], F["s200"], []
    for t in range(F["start"], len(c)):
        if not (F["s50"][t] > s200[t] and c[t] > s200[t]):
            continue
        if rising and not s200[t] > s200[t - 20]:
            continue
        if not np.max(c[t - 60:t] / s200[t - 60:t]) >= ext:
            continue
        if not np.min(l[t - 3:t + 1] / s200[t - 3:t + 1]) <= tol:
            continue
        if not (c[t] > h[t - 1] and F["clv"][t] >= 0.6):
            continue
        out.append((t, min(np.min(l[t - 3:t + 1]), s200[t]) - 0.5 * F["atr"][t]))
    return out


def W1v(F, gap=0.005, zone=None):
    c, o, h, l, out = F["c"], F["o"], F["h"], F["l"], []
    wk, end, _ = weekly(F)
    starts = np.r_[0, np.where(end[:-1])[0] + 1]
    ends = np.where(end)[0]
    for k in range(1, len(ends)):
        a, b = starts[k], ends[k]
        pa, pb = starts[k - 1], ends[k - 1]
        if b < F["start"]:
            continue
        if zone == "below" and not c[pb] < F["s200"][pb]:
            continue
        if zone == "above" and not c[pb] > F["s200"][pb]:
            continue
        ph = np.max(h[pa:pb + 1])
        wo, wh, wl, wc = o[a], np.max(h[a:b + 1]), np.min(l[a:b + 1]), c[b]
        if not wo > ph * (1 + gap) or not wl > ph:
            continue
        if not (wc - wl) / (wh - wl + 1e-9) >= 0.5:
            continue
        out.append((b, ph - 0.5 * F["atr"][b]))
    return out


def M1(F):
    """Aylık boşluk: ayın açılışı önceki ayın tepesinin üstünde ve ayın ilk haftası boyunca boşluk dolmaz → ilk haftanın son günü giriş."""
    c, o, h, l, out = F["c"], F["o"], F["h"], F["l"], []
    _, end, idx = weekly(F)
    mon = idx.to_period("M").astype(str).to_numpy()
    starts = np.r_[0, np.where(mon[1:] != mon[:-1])[0] + 1]
    for k in range(1, len(starts)):
        a, pa = starts[k], starts[k - 1]
        if a + 5 >= len(c) or a + 4 < F["start"]:
            continue
        ph = np.max(h[pa:a])
        if not o[a] > ph * 1.005:
            continue
        b = a + 4
        if not np.min(l[a:b + 1]) > ph:
            continue
        out.append((b, ph - 0.5 * F["atr"][b]))
    return out


def D3(F, weeks=6, width=0.15):
    """Haftalık sıkışma: son N haftanın (bu hafta hariç) aralığı ≤ %W; hafta kapanışı bu kutunun üstünde ve haftanın üst %30'unda;
    haftalık hacim önceki N haftanın ortalamasının ≥1,3 katı → hafta son günü giriş; stop kutunun dibi (en fazla 3 ATR)."""
    c, h, l, v, out = F["c"], F["h"], F["l"], F["v"], []
    _, end, _ = weekly(F)
    starts = np.r_[0, np.where(end[:-1])[0] + 1]
    ends = np.where(end)[0]
    for k in range(weeks, len(ends)):
        a, b = starts[k], ends[k]
        if b < F["start"]:
            continue
        pa, pb = starts[k - weeks], ends[k - 1]
        bh, bl = np.max(h[pa:pb + 1]), np.min(l[pa:pb + 1])
        if bh / bl - 1 > width:
            continue
        wh, wl, wc = np.max(h[a:b + 1]), np.min(l[a:b + 1]), c[b]
        if not wc > bh or (wc - wl) / (wh - wl + 1e-9) < 0.7:
            continue
        wv = np.sum(v[a:b + 1]) / (b - a + 1)
        if not wv >= 1.3 * np.mean(v[pa:pb + 1]):
            continue
        out.append((b, max(bl, c[b] - 3 * F["atr"][b])))
    return out


def D4(F, B=30, width=0.15):
    """Birikimli sıkışma: B mumluk kutu ≤ %W genişlikte; kutunun son 10 kapanışı ağırlıkla üst yarıda ve kutu boyunca yön hacmi (OBV) artı;
    kapanış kutunun 0,1 ATR üstünde, güçlü kapanış (üst %30, gövde ≥ yarı), hacim ≥ 1,5 kat. Stop kutunun ortası ile dibi arası: dip (en fazla 3 ATR)."""
    c, h, l, v, out = F["c"], F["h"], F["l"], F["v"], []
    sv = np.sign(np.r_[0, np.diff(c)]) * v
    last = -1
    for t in range(F["start"], len(c)):
        bh, bl = rng_max(h, t - B, t), rng_min(l, t - B, t)
        if bh / bl - 1 > width or not (c[t] > bh + 0.1 * F["atr"][t] and c[t - 1] <= bh):
            continue
        pos = (c[t - 10:t] - bl) / (bh - bl)
        if np.mean(pos) < 0.55 or np.sum(sv[t - B:t]) <= 0:
            continue
        if F["clv"][t] < 0.7 or F["body"][t] < 0.5 or not F["v"][t] >= 1.5 * F["v20"][t]:
            continue
        if t <= last + 5:
            continue
        out.append((t, max(bl, c[t] - 3 * F["atr"][t]))); last = t
    return out


if __name__ == "__main__":
    lab.prep()
    which = sys.argv[1:] or ["A", "C", "W", "D"]
    if "A" in which:
        evaluate("A3 temel (dd%30, yaş40)", A3v, ZA)
        evaluate("A3 dd%20", lambda F: A3v(F, dd=0.20), ZA)
        evaluate("A3 dd%40", lambda F: A3v(F, dd=0.40), ZA)
        evaluate("A3 yaş 80", lambda F: A3v(F, min_age=80), ZA)
        evaluate("A3 hacim ≥1,5x", lambda F: A3v(F, volx=1.5), ZA)
        evaluate("A3 hafta kapanışı teyidi", lambda F: A3v(F, week_end=True), ZA)
    if "C" in which:
        evaluate("C2 tol %2", lambda F: C2v(F, tol=1.02), lambda F: (F["s50"] > F["s200"]) & (F["c"] > F["s200"]))
        evaluate("C2 tol %5", lambda F: C2v(F, tol=1.05), lambda F: (F["s50"] > F["s200"]) & (F["c"] > F["s200"]))
        evaluate("C2 uzama %15", lambda F: C2v(F, ext=1.15), lambda F: (F["s50"] > F["s200"]) & (F["c"] > F["s200"]))
        evaluate("C2 uzama %30", lambda F: C2v(F, ext=1.30), lambda F: (F["s50"] > F["s200"]) & (F["c"] > F["s200"]))
        evaluate("C2 SMA200 yükselme şartı yok", lambda F: C2v(F, rising=False), lambda F: (F["s50"] > F["s200"]) & (F["c"] > F["s200"]))
    if "W" in which:
        evaluate("W1 boşluk ≥%0,5 (temel)", W1v, ALL)
        evaluate("W1 boşluk ≥%2", lambda F: W1v(F, 0.02), ALL)
        evaluate("W1 SMA200 altında", lambda F: W1v(F, zone="below"), ZA)
        evaluate("W1 SMA200 üstünde", lambda F: W1v(F, zone="above"), lambda F: F["c"] > F["s200"])
        evaluate("M1 aylık boşluk", M1, ALL)
    if "D" in which:
        evaluate("D3 haftalık sıkışma 6 hafta %15", D3, ALL)
        evaluate("D3 haftalık sıkışma 8 hafta %20", lambda F: D3(F, 8, 0.20), ALL)
        evaluate("D3 haftalık sıkışma 4 hafta %10", lambda F: D3(F, 4, 0.10), ALL)
        evaluate("D4 birikimli sıkışma 30 mum %15", D4, ALL)
        evaluate("D4 birikimli sıkışma 40 mum %20", lambda F: D4(F, 40, 0.20), ALL)
        evaluate("D4 birikimli sıkışma 20 mum %10", lambda F: D4(F, 20, 0.10), ALL)
