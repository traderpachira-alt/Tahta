"""Üç mum formasyonu (araştırma): yutan boğa, çekiç + onay, içeride mum kırılımı. Motor arayüzüne uyar (signals.run)."""
from types import SimpleNamespace
import numpy as np, pandas as pd

START = pd.Timestamp("2016-01-01")    # 2016 öncesi Yahoo BIST verisinde açılış fiyatı güvenilmez
BUF = 0.001
FVG_LOOK = 80


def sma(F, n):
    k = f"sma{n}"
    if k not in F:
        F[k] = pd.Series(F["c"]).rolling(n).mean().to_numpy()
    return F[k]


def fvg_block(F, a, entry):
    """a. mumdan önceki 80 mumda oluşmuş, a anında doldurulmamış ve girişin üstünde kalan düşüş FVG'si var mı."""
    h, lo = F["h"], F["l"]
    for i in range(max(2, a - FVG_LOOK), a):
        if h[i] < lo[i - 2] and h[i] > entry and h[i + 1:a + 1].max() < lo[i - 2]:
            return True
    return False


def ok_date(F, t):
    return F["idx"][t] >= START


# ---- 1. Yutan boğa: t-1 kırmızı, t yeşil ve gövdesi t-1 gövdesini içine alır; öncesinde düşüş (t-1 kapanışı N mum öncesinden k ATR aşağıda)
def eng_ctx(F, t, N, k):
    c, atr = F["c"], F["atr"]
    j = t - 1 - N
    return j >= 0 and np.isfinite(atr[t - 1]) and c[t - 1] <= c[j] - k * atr[t - 1]


def eng_sig(F, t, N, k, fvg):
    o, c, lo = F["o"], F["c"], F["l"]
    if not (c[t - 1] < o[t - 1] and c[t] > o[t] and o[t] <= c[t - 1] and c[t] > o[t - 1]):
        return None
    if not eng_ctx(F, t, N, k):
        return None
    if fvg and fvg_block(F, t - 1, c[t]):
        return None
    return {"entry": c[t], "stop": min(lo[t - 1], lo[t]) * (1 - BUF)}


# ---- 2. Çekiç + onay: t-1 çekiç (alt fitil ≥ 2 × gövde, üst fitil ≤ aralığın %25'i, aralık ≥ m ATR, en düşük son L mumun en düşüğü);
#         t yeşil ve çekicin en yükseğinin üstünde kapanış
def is_hammer(F, b, L, m):
    o, h, lo, c, atr = F["o"], F["h"], F["l"], F["c"], F["atr"]
    rng = h[b] - lo[b]
    if not (rng > 0 and np.isfinite(atr[b]) and rng >= m * atr[b]):
        return False
    body = abs(c[b] - o[b]); lower = min(o[b], c[b]) - lo[b]; upper = h[b] - max(o[b], c[b])
    return lower >= 2 * body and lower >= 0.5 * rng and upper <= 0.25 * rng and lo[b] <= lo[max(0, b - L + 1):b + 1].min()


def ham_ctx(F, t, L):
    lo = F["l"]
    return lo[t - 1] <= lo[max(0, t - L):t].min()


def ham_sig(F, t, L, m, fvg):
    o, h, lo, c = F["o"], F["h"], F["l"], F["c"]
    if not (c[t] > o[t] and c[t] > h[t - 1] and is_hammer(F, t - 1, L, m)):
        return None
    if fvg and fvg_block(F, t - 1, c[t]):
        return None
    return {"entry": c[t], "stop": min(lo[t - 1], lo[t]) * (1 - BUF)}


# ---- 3. İçeride mum kırılımı: t-2 ana mum, t-1 tamamen içinde; t ana mumun en yükseğinin üstünde kapanış; yükselen trend
def ib_ctx(F, t, trend):
    c = F["c"]; s50 = sma(F, 50)
    if not (np.isfinite(s50[t - 2]) and c[t - 2] > s50[t - 2]):
        return False
    if trend == 2:
        s200 = sma(F, 200)
        return np.isfinite(s200[t - 2]) and s50[t - 2] > s200[t - 2]
    return True


def ib_sig(F, t, trend, stopk, fvg):
    h, lo, c = F["h"], F["l"], F["c"]
    m = t - 2
    if not (h[t - 1] <= h[m] and lo[t - 1] >= lo[m] and (h[t - 1] - lo[t - 1]) < (h[m] - lo[m]) and c[t] > h[m]):
        return None
    if not ib_ctx(F, t, trend):
        return None
    if fvg and fvg_block(F, m, c[t]):
        return None
    st = lo[m] if stopk == "ana" else lo[t - 1]
    return {"entry": c[t], "stop": min(st, lo[t]) * (1 - BUF)}


def make(pid, cfg):
    """cfg: formasyon parametreleri (+ fvg). Döner: motorun strateji arayüzü + bağlam (rastgele kıyas için)."""
    fvg = cfg.get("fvg", True)
    if pid == "eng":
        sig = lambda F, t: eng_sig(F, t, cfg["N"], cfg["k"], fvg) if ok_date(F, t) else None
        ctx = lambda F, t: eng_ctx(F, t, cfg["N"], cfg["k"])
        bstop = lambda F, t: min(F["l"][t - 1], F["l"][t]) * (1 - BUF)
    elif pid == "ham":
        sig = lambda F, t: ham_sig(F, t, cfg["L"], cfg["m"], fvg) if ok_date(F, t) else None
        ctx = lambda F, t: ham_ctx(F, t, cfg["L"])
        bstop = lambda F, t: min(F["l"][t - 1], F["l"][t]) * (1 - BUF)
    else:
        sig = lambda F, t: ib_sig(F, t, cfg["trend"], cfg["stop"], fvg) if ok_date(F, t) else None
        ctx = lambda F, t: ib_ctx(F, t, cfg["trend"])
        bstop = (lambda F, t: min(F["l"][t - 2], F["l"][t]) * (1 - BUF)) if cfg["stop"] == "ana" else \
                (lambda F, t: min(F["l"][t - 1], F["l"][t]) * (1 - BUF))
    return SimpleNamespace(ID=pid, TIMEFRAMES=("1D",), VARIANTS={"trail": "trail"}, DEFAULT_V="trail", TRAIL=(1.0, 1.0),
                           WARMUP=210, signal=sig, baseline_stop=bstop, baseline_ok=lambda F, t: ok_date(F, t), ctx=ctx)
