import sys
import numpy as np, pandas as pd
sys.path.insert(0, "research/_veri")
import lab
from lab import evaluate

ALL = lambda F: np.isfinite(F["s200"])
ZA = lambda F: F["c"] < F["s200"]
ZC = lambda F: (F["s50"] > F["s200"]) & (F["c"] / pd.Series(F["c"]).rolling(50).max().to_numpy() <= 0.88)


def rng_max(a, i0, i1):
    return np.max(a[max(0, i0):i1])


def rng_min(a, i0, i1):
    return np.min(a[max(0, i0):i1])


# ---------- A: düşüş trendinden dönüş ----------
def A1(F, need_below=True, B=30, W=0.25):
    """Taban kırılımı: 1y tepeden ≥%30 düşmüş, son B mum dar bir taban (genişlik ≤ W), kapanışla tabanın üstü, güçlü kapanış, hacim."""
    c, h, l, out = F["c"], F["h"], F["l"], []
    for t in range(F["start"], len(c)):
        if need_below and not c[t] < F["s200"][t]:
            continue
        if not c[t] / F["hi250"][t] <= 0.70:
            continue
        bh, bl = rng_max(h, t - B, t), rng_min(l, t - B, t)
        if bh / bl - 1 > W or not (c[t] > bh >= c[t - 1]):
            continue
        if F["clv"][t] < 0.6 or not F["v"][t] >= 1.5 * F["v20"][t]:
            continue
        out.append((t, max(bl, c[t] - 2.5 * F["atr"][t])))
    return out


def swing_lows(l, k=5):
    n = len(l)
    s = pd.Series(l)
    m = s.rolling(2 * k + 1, center=True).min().to_numpy()
    return [i for i in range(k, n - k) if l[i] == m[i]]


def A2(F):
    """Çift dip: belirgin dip (önceki 120 mumun en düşüğü) ve 15–80 mum sonra benzer/yüksek ikinci dip; boyun çizgisinin kapanışla kırılması."""
    c, h, l, out = F["c"], F["h"], F["l"], []
    sl = swing_lows(l)
    last = -1
    for t in range(F["start"], len(c)):
        conf = [i for i in sl if i <= t - 5 and i >= t - 60]
        done = False
        for i2 in reversed(conf):
            for i1 in [i for i in sl if 15 <= i2 - i <= 80]:
                if l[i1] > np.min(l[max(0, i1 - 120):i1 + 1]):
                    continue
                if not (l[i1] * 0.97 <= l[i2] <= l[i1] * 1.10):
                    continue
                if not l[i1] <= F["hi250"][i1] * 0.75:
                    continue
                if np.min(l[i2:t]) < l[i2]:
                    continue
                neck = np.max(h[i1:i2 + 1])
                if c[t] > neck >= c[t - 1] and F["clv"][t] >= 0.5 and t > last:
                    out.append((t, l[i2] - 0.5 * F["atr"][t]))
                    last = t; done = True
                    break
            if done:
                break
    return out


def avwap_from_high(F):
    if "_avh" in F:
        return F["_avh"]
    c, h, l, v = F["c"], F["h"], F["l"], F["v"]
    tp = (h + l + c) / 3
    cpv, cv = np.cumsum(tp * v), np.cumsum(v)
    n = len(c); av = np.full(n, np.nan); anc = np.full(n, -1)
    for t in range(250, n):
        a = t - 250 + int(np.argmax(h[t - 250:t + 1]))
        anc[t] = a
        den = cv[t] - (cv[a - 1] if a > 0 else 0)
        if den > 0:
            av[t] = (cpv[t] - (cpv[a - 1] if a > 0 else 0)) / den
    F["_avh"] = (av, anc)
    return F["_avh"]


def A3(F):
    """Tepeden çapalı VWAP'ı geri alma: 1y tepeden ≥%30 düşüş, tepeden bu yana ilk kez kapanış tepe-VWAP'ının üstünde."""
    c, out = F["c"], []
    av, anc = avwap_from_high(F)
    for t in range(F["start"], len(c)):
        a = anc[t]
        if a < 0 or t - a < 40 or not np.isfinite(av[t]):
            continue
        if not np.min(F["l"][a:t + 1]) <= F["h"][a] * 0.70:
            continue
        if not (c[t] > av[t] and c[t - 1] <= av[t - 1]):
            continue
        if np.any(c[a + 5:t] > av[a + 5:t]) or anc[t - 1] != a:
            continue
        out.append((t, c[t] - 2 * F["atr"][t]))
    return out


def A4(F):
    """Kapitülasyon dönüşü: son 10 mumda hacmi ≥3 kat, ≥%5 düşüşlü, RSI ≤ 30 bir gün; kapanış o günün tepesinin üstüne çıkınca."""
    c, h, l, v, out = F["c"], F["h"], F["l"], F["v"], []
    last = -1
    for t in range(F["start"], len(c)):
        if not c[t] < F["s200"][t]:
            continue
        for j in range(t - 1, t - 11, -1):
            if v[j] >= 3 * F["v20"][j] and c[j] / c[j - 1] - 1 <= -0.05 and F["rsi"][j] <= 30:
                if c[t] > h[j] and np.all(c[j + 1:t] <= h[j]) and t > last:
                    out.append((t, np.min(l[j:t + 1]) - 0.3 * F["atr"][t])); last = t
                break
    return out


def A5(F):
    """Uzun düşüşten sonra SMA50'yi geri alma ve yükselen dip: 60 mumun %90'ı SMA50 altında, son 20 mumun dibi önceki 40'ın dibinden yüksek."""
    c, l, s50, out = F["c"], F["l"], F["s50"], []
    for t in range(F["start"], len(c)):
        if not (c[t] < F["s200"][t] and c[t] > s50[t] and c[t - 1] <= s50[t - 1]):
            continue
        if np.mean(c[t - 60:t] < s50[t - 60:t]) < 0.9:
            continue
        lo20, lo_prev = np.min(l[t - 20:t + 1]), np.min(l[t - 60:t - 20])
        if not lo20 > lo_prev * 1.02 or F["clv"][t] < 0.5:
            continue
        out.append((t, lo20 - 0.3 * F["atr"][t]))
    return out


# ---------- C: trendde sert geri çekilme ----------
def C1(F):
    """Derin geri çekilme (50 günlük tepeden ≥%15) sonrası dönüş: kapanış önceki 2 günün tepesinin üstünde, güçlü kapanış."""
    c, h, l, out = F["c"], F["h"], F["l"], []
    hi50 = pd.Series(c).rolling(50).max().to_numpy()
    for t in range(F["start"], len(c)):
        if not (F["s50"][t] > F["s200"][t] and c[t] >= 0.9 * F["s200"][t]):
            continue
        if not np.min(c[t - 5:t]) / hi50[t - 1] <= 0.85:
            continue
        if not (c[t] > max(h[t - 1], h[t - 2]) and F["clv"][t] >= 0.6):
            continue
        out.append((t, np.min(l[t - 10:t + 1]) - 0.3 * F["atr"][t]))
    return out


def C2(F):
    """SMA200 testi: yükselen SMA200, son 60 günde fiyat SMA200'ün ≥%20 üstüne çıkmış; son 3 günde dip SMA200'ün %3 yakınına inmiş; dönüş günü."""
    c, h, l, s200, out = F["c"], F["h"], F["l"], F["s200"], []
    for t in range(F["start"], len(c)):
        if not (F["s50"][t] > s200[t] and s200[t] > s200[t - 20] and c[t] > s200[t]):
            continue
        if not np.max(c[t - 60:t] / s200[t - 60:t]) >= 1.20:
            continue
        if not np.min(l[t - 3:t + 1] / s200[t - 3:t + 1]) <= 1.03:
            continue
        if not (c[t] > h[t - 1] and F["clv"][t] >= 0.6):
            continue
        out.append((t, min(np.min(l[t - 3:t + 1]), s200[t]) - 0.5 * F["atr"][t]))
    return out


def C3(F):
    """Hacmi kuruyan geri çekilme: trend, 30 günlük tepeden ≥%10 aşağı, son 5 günün hacmi 20 günlük ortalamanın %70'i altında;
    kapanış son 5 günün tepesinin üstüne hacimle çıkınca."""
    c, h, l, v, out = F["c"], F["h"], F["l"], F["v"], []
    for t in range(F["start"], len(c)):
        if not (F["s50"][t] > F["s200"][t]):
            continue
        if not c[t - 1] / np.max(c[t - 30:t]) <= 0.90:
            continue
        if not np.mean(v[t - 5:t]) <= 0.7 * F["v20"][t - 5]:
            continue
        if not (c[t] > np.max(h[t - 5:t]) and v[t] >= 1.3 * F["v20"][t]):
            continue
        out.append((t, np.min(l[t - 10:t + 1]) - 0.3 * F["atr"][t]))
    return out


def avwap_from_low(F, look=120):
    key = f"_avl{look}"
    if key in F:
        return F[key]
    c, h, l, v = F["c"], F["h"], F["l"], F["v"]
    tp = (h + l + c) / 3
    cpv, cv = np.cumsum(tp * v), np.cumsum(v)
    n = len(c); av = np.full(n, np.nan)
    for t in range(look, n):
        a = t - look + int(np.argmin(l[t - look:t + 1]))
        den = cv[t] - (cv[a - 1] if a > 0 else 0)
        if den > 0 and t - a >= 20:
            av[t] = (cpv[t] - (cpv[a - 1] if a > 0 else 0)) / den
    F[key] = av
    return av


def C4(F):
    """Dipten çapalı VWAP desteği: trend; son 6 ayın dibinden çapalı VWAP'a geri çekilme (dip VWAP'ın altına sarkar) ve üstünde güçlü kapanış."""
    c, l, out = F["c"], F["l"], []
    av = avwap_from_low(F)
    for t in range(F["start"], len(c)):
        if not (F["s50"][t] > F["s200"][t]) or not np.isfinite(av[t]):
            continue
        if not (l[t] <= av[t] * 1.01 or l[t - 1] <= av[t - 1] * 1.01):
            continue
        if not (c[t] > av[t] and c[t] > F["h"][t - 1] and F["clv"][t] >= 0.6):
            continue
        if not np.max(c[t - 40:t]) / av[t] >= 1.15:
            continue
        out.append((t, min(l[t], l[t - 1]) - 0.5 * F["atr"][t]))
    return out


# ---------- D: oynaklık sıkışması ----------
def D1(F, mode="any", confirm=False):
    """Sıkışma: son 5 günde Bollinger genişliği 1 yılın en dar %10'unda; 15 mumluk kutu ≤ 4 ATR; kapanışla kutunun üstü,
    sahte fitile karşı: kapanış günün üst %30'unda ve gövde ≥ aralığın yarısı; hacim ≥ 1,5 kat. confirm: ertesi gün de kutunun üstünde kapanış."""
    c, h, l, out = F["c"], F["h"], F["l"], []
    last = -1
    for t in range(F["start"], len(c) - (1 if confirm else 0)):
        if mode == "below" and not c[t] < F["s200"][t]:
            continue
        if mode == "trend" and not (c[t] > F["s200"][t] and F["s50"][t] > F["s200"][t]):
            continue
        if not np.nanmin(F["bbw_rank"][t - 5:t]) <= 0.10:
            continue
        bh, bl = rng_max(h, t - 15, t), rng_min(l, t - 15, t)
        if bh - bl > 4 * F["atr"][t - 1] or not (c[t] > bh >= c[t - 1]):
            continue
        if F["clv"][t] < 0.7 or F["body"][t] < 0.5 or not F["v"][t] >= 1.5 * F["v20"][t]:
            continue
        e = t + 1 if confirm else t
        if confirm and not (c[e] > bh and c[e] >= c[t] * 0.99):
            continue
        if e <= last:
            continue
        out.append((e, bl - 0.2 * F["atr"][t])); last = e
    return out


# ---------- W: haftalık / aylık yapılar ----------
def weekly(F):
    if "_wk" in F:
        return F["_wk"]
    idx = pd.DatetimeIndex(F["idx"]).tz_localize(None) if getattr(F["idx"], "tz", None) is not None else pd.DatetimeIndex(F["idx"])
    wk = idx.to_period("W").astype(str).to_numpy()
    n = len(wk)
    end = np.r_[wk[1:] != wk[:-1], True]
    F["_wk"] = (wk, end, idx)
    return F["_wk"]


def W1(F, filled_ok=False):
    """Haftalık boşluk: haftanın açılışı önceki haftanın tepesinin üstünde; hafta boyunca boşluk dolmaz (en düşük > önceki hafta tepesi);
    hafta kapanışı haftanın üst yarısında → hafta son günü kapanışta giriş; stop önceki hafta tepesinin 0,5 ATR altı."""
    c, o, h, l, out = F["c"], F["o"], F["h"], F["l"], []
    wk, end, _ = weekly(F)
    starts = np.r_[0, np.where(end[:-1])[0] + 1]
    ends = np.where(end)[0]
    for k in range(1, len(ends)):
        a, b = starts[k], ends[k]
        pa, pb = starts[k - 1], ends[k - 1]
        if b < F["start"] or b >= len(c):
            continue
        ph = np.max(h[pa:pb + 1])
        wo, wh, wl, wc = o[a], np.max(h[a:b + 1]), np.min(l[a:b + 1]), c[b]
        if not wo > ph * 1.005:
            continue
        if not filled_ok and not wl > ph:
            continue
        if filled_ok and not wc > ph:
            continue
        if not (wc - wl) / (wh - wl + 1e-9) >= 0.5:
            continue
        out.append((b, ph - 0.5 * F["atr"][b]))
    return out


def W2(F):
    """Haftalık VWAP dönüşü: 100 günlük (≈20 hafta) hacim ağırlıklı ortalamanın altında en az 8 hafta kaldıktan sonra hafta kapanışı üstünde."""
    c, h, l, v, out = F["c"], F["h"], F["l"], F["v"], []
    tp = (h + l + c) / 3
    vw = (pd.Series(tp * v).rolling(100).sum() / pd.Series(v).rolling(100).sum()).to_numpy()
    wk, end, _ = weekly(F)
    ends = np.where(end)[0]
    for k in range(9, len(ends)):
        b = ends[k]
        if b < F["start"] or not np.isfinite(vw[b]):
            continue
        prev = ends[k - 9:k]
        if not (c[b] > vw[b] and np.all(c[prev] < vw[prev])):
            continue
        out.append((b, c[b] - 2 * F["atr"][b]))
    return out


def W3(F):
    """Aylık açılış aralığı: ayın ilk 5 işlem gününün aralığı; ayın 6.–15. gününde ilk kez kapanış aralığın tepesinin üstünde (güçlü kapanış)
    → giriş; stop aralığın dibi."""
    c, h, l, out = F["c"], F["h"], F["l"], []
    _, _, idx = weekly(F)
    mon = idx.to_period("M").astype(str).to_numpy()
    starts = np.r_[0, np.where(mon[1:] != mon[:-1])[0] + 1]
    for s in starts:
        if s + 15 >= len(c) or s + 15 < F["start"]:
            continue
        rh, rl = np.max(h[s:s + 5]), np.min(l[s:s + 5])
        for t in range(s + 5, s + 15):
            if mon[t] != mon[s]:
                break
            if c[t] > rh and np.all(c[s + 5:t] <= rh) and F["clv"][t] >= 0.6:
                out.append((t, rl - 0.2 * F["atr"][t]))
                break
    return out


if __name__ == "__main__":
    lab.prep()
    which = sys.argv[1:] or ["A", "C", "D", "W"]
    if "A" in which:
        evaluate("A1 taban kırılımı (SMA200 altı)", A1, ZA)
        evaluate("A1b taban kırılımı (SMA200 şartı yok)", lambda F: A1(F, need_below=False), lambda F: F["c"] / F["hi250"] <= 0.7)
        evaluate("A2 çift dip boyun kırılımı", A2, ZA)
        evaluate("A3 tepeden çapalı VWAP geri alma", A3, ZA)
        evaluate("A4 kapitülasyon dönüşü", A4, ZA)
        evaluate("A5 SMA50 geri alma + yükselen dip", A5, ZA)
    if "C" in which:
        evaluate("C1 derin geri çekilme dönüşü", C1, ZC)
        evaluate("C2 SMA200 testi", C2, lambda F: (F["s50"] > F["s200"]) & (F["c"] > F["s200"]))
        evaluate("C3 hacmi kuruyan geri çekilme", C3, ZC)
        evaluate("C4 dipten çapalı VWAP desteği", C4, lambda F: (F["s50"] > F["s200"]))
    if "D" in which:
        evaluate("D1 sıkışma kırılımı (tümü)", D1, ALL)
        evaluate("D1 sıkışma kırılımı (SMA200 altı)", lambda F: D1(F, "below"), ZA)
        evaluate("D1 sıkışma kırılımı (trend)", lambda F: D1(F, "trend"), lambda F: (F["c"] > F["s200"]) & (F["s50"] > F["s200"]))
        evaluate("D2 sıkışma kırılımı + ertesi gün teyit", lambda F: D1(F, "any", True), ALL)
    if "W" in which:
        evaluate("W1 haftalık boşluk (dolmayan)", W1, ALL)
        evaluate("W1b haftalık boşluk (kapanış üstünde)", lambda F: W1(F, True), ALL)
        evaluate("W2 haftalık VWAP dönüşü", W2, ZA)
        evaluate("W3 aylık açılış aralığı kırılımı", W3, ALL)
