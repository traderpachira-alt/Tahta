"""Değerleme: kendi geçmişine göre bant, dolar bazlı büyüme, finansal şirketlerde gerekçeli PD/DD ve değerleme skoru.

1. Değerleme bandı: F/K, PD/DD ve FD/FAVÖK'ün her işlem günü için, o gün bilinebilecek son mali tabloyla (dönem sonundan
   sonra yayın gecikmesi kadar beklenir) hesaplanmış geçmişi; bugünkü değerin bu geçmişteki yüzdelik dilimi. Piyasa değeri =
   bugünkü pay sayısı × bölünme/bedelsize göre düzeltilmiş fiyat. Mali tablo geçmişi 12 çeyrek olduğu için son 12 ay toplamı
   gerektiren oranlarda (F/K, FD/FAVÖK) geçmiş yaklaşık 2 yıl, PD/DD'de yaklaşık 3 yıldır.
2. Dolar bazlı büyüme: son dört çeyreğin satışı ve net kârı, her çeyrek kendi dönem sonu kuruyla dolara çevrilerek, bir önceki
   dört çeyrekle karşılaştırılır. TL tutarlar enflasyon muhasebesi (TMS 29) ve fiyat artışlarından etkilendiği için kur ve
   enflasyon etkisini büyük ölçüde arındırır.
3. Gerekçeli PD/DD (banka, sigorta ve diğer finansal şirketler): aynı grubun şirketlerinde log(PD/DD) ile özkaynak kârlılığı
   arasındaki ilişkiden (aykırı değerlere dayanıklı Theil–Sen doğrusu; PD/DD 0,05–20 dışı ve imtiyazlı pay sınıfları gibi
   aykırılar doğruya katılmaz) şirketin kârlılığına karşılık gelen PD/DD. Gerçek PD/DD / gerekçeli PD/DD < 1: kârlılığına
   göre ucuz. Dış veri (faiz, enflasyon beklentisi) gerektirmez; grup içinde göreli bir ölçüdür.
4. Değerleme skoru (0–100, yüksek = ucuz): sektöre göre (F/K, PD/DD, FD/FAVÖK'ün sektör içindeki yeri), kendi geçmişine göre
   (bant dilimleri) ve nakit akışına göre (ters DCF'nin ima ettiği büyümenin bütün şirketler içindeki sırası; finansallarda
   gerekçeli PD/DD oranının finansallar içindeki sırası) bileşenlerinin ortalaması; en az iki bileşen gerekir. Sektör ve nakit
   akışı bileşenleri kesitseldir (ortası ≈ 50); geçmiş bileşeni şirketin kendi geçmişine göredir, piyasa genelinde ucuzlama
   olduğunda bütün hisselerde yükselir. Kalite (F-skoru) skora girmez, yanında ayrıca gösterilir.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from scores import Fin

LAG = {3: 60, 6: 70, 9: 60, 12: 75}   # dönem sonundan yayına kadar beklenen gün (ara dönem ~2 ay, yıllık ~2,5 ay)
BAND_YEARS = 3
KEYS = ("pe", "pb", "evEbitda")


def _end(y: int, m: int) -> pd.Timestamp:
    return pd.Timestamp(y, m, 1) + pd.offsets.MonthEnd(0)


def point_in_time(fin: dict | None) -> list[dict]:
    """Her dönem için: bilinir olduğu gün, son 12 ay net kâr ve FAVÖK, özkaynak, net borç."""
    F = Fin(fin)
    if not F.P:
        return []
    out = []
    for k in sorted(F.P, key=lambda p: tuple(map(int, p.split("/")))):
        y, m = map(int, k.split("/"))
        net = F.ttm(y, m, "net")
        op, dep = F.ttm(y, m, "op"), F.ttm(y, m, "dep")
        ebitda = op + abs(dep) if op is not None and dep is not None else None
        debt = (F.get(y, m, "debtS") or 0) + (F.get(y, m, "debtL") or 0)
        nd = debt - (F.get(y, m, "cash") or 0) - (F.get(y, m, "fininv") or 0)
        out.append({"p": k, "known": _end(y, m) + pd.Timedelta(days=LAG.get(m, 75)), "net": net, "ebitda": ebitda,
                    "eq": F.get(y, m, "eq"), "nd": nd if F.group == "XI_29" else None})
    return out


def ratio_history(close: pd.Series, fin: dict | None, shares: float | None) -> pd.DataFrame | None:
    """Günlük F/K, PD/DD, FD/FAVÖK (son BAND_YEARS yıl). Son gün her zaman en son dönemi kullanır (yayımlanmış)."""
    pts = point_in_time(fin)
    if not pts or not shares or close is None or close.empty:
        return None
    c = close.dropna().copy()
    idx = pd.DatetimeIndex(c.index)
    c.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
    c = c[c.index >= c.index[-1] - pd.DateOffset(years=BAND_YEARS)]
    known = pd.DatetimeIndex([p["known"] for p in pts])
    pos = known.searchsorted(c.index, side="right") - 1          # her gün için bilinen son dönem
    pos[-1] = len(pts) - 1                                        # bugün: yayımlanmış en son dönem
    mc = c.to_numpy() * shares
    out = {k: np.full(len(c), np.nan) for k in KEYS}
    for i, j in enumerate(pos):
        if j < 0:
            continue
        p = pts[j]
        if p["net"] and p["net"] > 0:
            out["pe"][i] = mc[i] / p["net"]
        if p["eq"] and p["eq"] > 0:
            out["pb"][i] = mc[i] / p["eq"]
        if p["nd"] is not None and p["ebitda"] and p["ebitda"] > 0:
            out["evEbitda"][i] = (mc[i] + p["nd"]) / p["ebitda"]
    return pd.DataFrame(out, index=c.index)


def bands(h: pd.DataFrame | None, min_days: int = 120) -> dict:
    """{anahtar: {now, p (bugünün dilimi 0–1), min, med, max, n, from, w (haftalık seri)}}; yeterli geçmiş yoksa yok."""
    out = {}
    if h is None:
        return out
    for k in KEYS:
        s = h[k].dropna()
        if len(s) < min_days or not np.isfinite(h[k].iloc[-1]):
            continue
        now = float(h[k].iloc[-1])
        w = s.resample("W-FRI").last().dropna()
        out[k] = {"now": round(now, 3), "p": round(float((s <= now).mean()), 3), "min": round(float(s.min()), 3),
                  "med": round(float(s.median()), 3), "max": round(float(s.max()), 3), "n": int(len(s)),
                  "from": s.index[0].strftime("%Y-%m-%d"), "w": [round(float(x), 3) for x in w]}
    return out


def usd_growth(fin: dict | None, fx: pd.Series | None) -> dict:
    """Son 4 çeyrek / önceki 4 çeyrek, her çeyrek kendi dönem sonu kuruyla dolara çevrilmiş (satış ve net kâr)."""
    out = {"revGrowthUsd": None, "epsGrowthUsd": None}
    F = Fin(fin)
    if not F.latest or fx is None or fx.empty:
        return out
    qs = F.quarters(8)
    if len(qs) < 8:
        return out
    fxi = fx.copy()
    idx = pd.DatetimeIndex(fxi.index)
    fxi.index = idx.tz_localize(None) if idx.tz is not None else idx

    def rate(y, m):
        s = fxi[fxi.index <= _end(y, m)]
        return float(s.iloc[-1]) if len(s) else None

    def usd(k):
        vals = []
        for y, m in qs:
            v, r = F.quarter(y, m, k), rate(y, m)
            if v is None or not r:
                return None
            vals.append(v / r)
        return sum(vals[:4]), sum(vals[4:])

    rv = usd("rev")
    if rv and rv[0] > 0:
        out["revGrowthUsd"] = round(rv[1] / rv[0] - 1, 4)
    nt = usd("net")
    if nt and nt[0] > 0 and nt[1] > 0:
        out["epsGrowthUsd"] = round(nt[1] / nt[0] - 1, 4)
    return out


def justified_pb(stocks: list[dict], min_n: int = 6) -> None:
    """Finansal şirketler (İş Yatırım UFRS grubu): grup içinde PD/DD ~ özkaynak kârlılığı doğrusu; pbFair ve pbFairRatio yazar."""
    fins = [s for s in stocks if s.get("finGroup") and s.get("finGroup") != "XI_29"
            and s.get("pb") and 0.05 <= s["pb"] <= 20 and s.get("roe") is not None and -0.2 <= s["roe"] <= 0.8]
    groups = {}
    for s in fins:
        groups.setdefault(s.get("sector") or "—", []).append(s)
    other = [s for g, v in groups.items() if len(v) < min_n for s in v]
    sets = [v for v in groups.values() if len(v) >= min_n] + ([other] if len(other) >= min_n else [])
    for grp in sets:
        x = np.array([s["roe"] for s in grp], float)
        y = np.log(np.array([s["pb"] for s in grp], float))
        sl = [(y[j] - y[i]) / (x[j] - x[i]) for i in range(len(x)) for j in range(i + 1, len(x)) if abs(x[j] - x[i]) > 1e-6]
        if not sl:
            continue
        b = float(np.median(sl))                      # Theil–Sen: log(PD/DD) = a + b·ÖK kârlılığı, aykırılara dayanıklı
        a = float(np.median(y - b * x))
        if b <= 0:                                    # kârlılık arttıkça PD/DD artmıyorsa ölçü anlamsız
            continue
        for s, xi in zip(grp, x):
            fair = float(np.exp(a + b * xi))
            s["pbFair"] = round(fair, 3)
            s["pbFairRatio"] = round(s["pb"] / fair, 3)
            s["pbFairN"] = len(grp)


def _pct_rank(vals: list[float], v: float) -> float:
    """Orta sıra (0–1): eşitler ortadan sayılır; en küçük ≈ 0,5/n, en büyük ≈ 1 − 0,5/n."""
    a = np.sort(np.asarray(vals, float))
    return float((np.searchsorted(a, v, side="left") + np.searchsorted(a, v, side="right")) / 2 / len(a))


def val_scores(stocks: list[dict], min_peers: int = 5) -> None:
    """Değerleme skoru ve bileşenleri (valSec, valHist, valCf, valScore) — 0–100, yüksek = ucuz."""
    by_sec = {}
    for s in stocks:
        by_sec.setdefault(s.get("sector") or "—", []).append(s)
    ig = [s["dcfImpliedG"] for s in stocks if s.get("dcfImpliedG") is not None]
    fr = [s["pbFairRatio"] for s in stocks if s.get("pbFairRatio") is not None]
    for s in stocks:
        parts = {}
        peers = by_sec.get(s.get("sector") or "—", [])
        sec = []
        for k in KEYS:
            v = s.get(k)
            pv = [p[k] for p in peers if p.get(k) is not None and p[k] > 0]
            if v is not None and v > 0 and len(pv) >= min_peers:
                sec.append(100 * (1 - _pct_rank(pv, v)))   # en ucuz ≈ 100, en pahalı ≈ 0
        if sec:
            parts["valSec"] = min(100.0, sum(sec) / len(sec))
        hist = [100 * (1 - s[k + "P"]) for k in KEYS if s.get(k + "P") is not None]
        if hist:
            parts["valHist"] = sum(hist) / len(hist)
        # nakit akışına göre: ima edilen büyüme (düşük = ucuz) bütün şirketler içinde; finansallarda gerekçeli PD/DD oranı
        if s.get("dcfImpliedG") is not None and len(ig) >= min_peers:
            parts["valCf"] = 100 * (1 - _pct_rank(ig, s["dcfImpliedG"]))
        elif s.get("pbFairRatio") is not None and len(fr) >= min_peers:
            parts["valCf"] = 100 * (1 - _pct_rank(fr, s["pbFairRatio"]))
        for k, v in parts.items():
            s[k] = round(min(v, 100.0))
        s["valScore"] = round(sum(parts.values()) / len(parts)) if len(parts) >= 2 else None
