"""A bölgesi: ilk itki + geri çekilme. Derin düşüşten sonra dipten ilk güçlü itki, ardından itkinin bir kısmını geri veren
çekilme (daha yüksek dip), dönüş teyidiyle giriş."""
import sys
import numpy as np
sys.path.insert(0, "research/_veri")
import lab
from exp1 import ZA
from exp6 import run


def IP(F, imp=0.20, rmin=0.30, rmax=0.70, ctx="below", trig="prevhigh", stop="pb", look=60, maxage=25):
    """Dip: son `look` mumun en düşüğü (L, i0). İtki: dipten sonraki en yüksek (Hm, i1), Hm/L − 1 ≥ imp, i1 − i0 ≥ 3.
    Geri çekilme: i1'den sonra en düşük P; geri verilen oran (Hm − P)/(Hm − L) rmin…rmax arasında; P > L (yükselen dip).
    Bağlam: below = dipte (i0) fiyat SMA200 altında ve 1y tepenin ≥%30 altında; deep = ayrıca dipten önceki 60 günde ≥%25 düşüş.
    Tetik: prevhigh = kapanış önceki mumun tepesinin üstünde ve güçlü (üst %40); hi3 = kapanış son 3 mumun tepesinin üstünde.
    Stop: pb = geri çekilme dibi − 0,2 ATR (en fazla 3 ATR) · atr2 = giriş − 2 ATR.
    Tekrar yok: aynı itki için tek sinyal."""
    c, h, l, out = F["c"], F["h"], F["l"], []
    used = set()
    for t in range(max(F["start"], look + 60), len(c)):
        w0 = t - look
        i0 = w0 + int(np.argmin(l[w0:t]))
        L = l[i0]
        if i0 >= t - 5:
            continue
        i1 = i0 + 1 + int(np.argmax(h[i0 + 1:t]))
        Hm = h[i1]
        if i1 - i0 < 3 or Hm / L - 1 < imp or i1 >= t - 1 or t - i1 > maxage:
            continue
        if (i0, i1) in used:
            continue
        if not (c[i0] < F["s200"][i0] and F["c"][i0] / F["hi250"][i0] <= 0.70):
            continue
        if ctx == "deep" and not c[i0] / np.max(c[max(0, i0 - 60):i0 + 1]) <= 0.75:
            continue
        P = np.min(l[i1 + 1:t + 1])
        ret = (Hm - P) / (Hm - L)
        if not (rmin <= ret <= rmax) or P <= L:
            continue
        if c[t] >= Hm:
            continue
        if trig == "prevhigh":
            ok = c[t] > h[t - 1] and F["clv"][t] >= 0.6
        else:
            ok = c[t] > np.max(h[t - 3:t])
        if not ok:
            continue
        a = F["atr"][t]
        st = max(P - 0.2 * a, c[t] - 3 * a) if stop == "pb" else c[t] - 2 * a
        out.append((t, st, (round(float(P), 4), round(float(Hm), 4))))
        used.add((i0, i1))
    return out


if __name__ == "__main__":
    lab.prep()
    run("İtki ≥%20, geri çekilme %30–70, önceki tepe tetiği, stop çekilme dibi", IP, ZA)
    run("İtki ≥%15", lambda F: IP(F, imp=0.15), ZA)
    run("İtki ≥%30", lambda F: IP(F, imp=0.30), ZA)
    run("Geri çekilme %38–62", lambda F: IP(F, rmin=0.38, rmax=0.62), ZA)
    run("Geri çekilme %20–80", lambda F: IP(F, rmin=0.20, rmax=0.80), ZA)
    run("Derin düşüş bağlamı (dipten önce 60 günde ≥%25)", lambda F: IP(F, ctx="deep"), ZA)
    run("3 günlük tepe tetiği", lambda F: IP(F, trig="hi3"), ZA)
    run("Stop giriş − 2 ATR", lambda F: IP(F, stop="atr2"), ZA)
    run("Bakış 120 gün, itki yaşı ≤ 40", lambda F: IP(F, look=120, maxage=40), ZA)
