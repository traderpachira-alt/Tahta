"""Hisse göstergeleri: getiriler, teknik göstergeler (web/ind.js ile aynı formüller), temettü ölçüleri,
destek/direnç (confluence) bölgeleri ve kalite skorları. fetch_data.py'nin bir adımı."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

import dcf
import scores
import valuation
from indicators import ema, fisher, ichimoku, rma, sma, stoch_rsi, supertrend, true_range, vwma, wilder_rsi


# ----------------------------------------------------------------------------
# Göstergeler (web/ind.js ile aynı formüller)
# ----------------------------------------------------------------------------
def avg_price_yields(df: pd.DataFrame) -> pd.Series:
    """Her temettü için 'dönem ortalama fiyatı verimi': ödenen tutar / önceki temettünün hak kullanım gününden bu
    temettünün hak kullanım gününe kadarki (o gün hariç) günlük kapanışların ortalaması. Öncesinde temettü yoksa
    son 365 günün ortalaması; yeterli fiyat geçmişi yoksa (60 işlem gününden az) boş."""
    if "Dividends" not in df.columns:
        return pd.Series(dtype=float)
    d = df["Dividends"]
    d = d[d > 0]
    close, out, prev = df["Close"], {}, None
    for day, amt in d.items():
        start = prev if prev is not None else day - pd.DateOffset(days=365)
        win = close[(close.index >= start) & (close.index < day)]
        if prev is None and close.index[0] > start + pd.DateOffset(days=30):
            win = win.iloc[:0]  # geçmiş bir yılı kapsamıyor
        out[day] = float(amt) / float(win.mean()) if len(win) >= (1 if prev is not None else 60) and win.mean() > 0 else None
        prev = day
    return pd.Series(out, dtype=float)


def div_metrics(df: pd.DataFrame) -> dict:
    """Temettü ölçütleri, TAKVİM YILI bazında (Yahoo temettü geçmişi, bölünmelere göre düzeltilmiş, hisse başı brüt TL).
    divCur: bu yıl şimdiye kadar ödenen toplam; divPrev: geçen yılın toplamı; verimler güncel fiyata göre."""
    keys = ("divCur", "divPrev", "divYield", "divYieldPrev", "lastDivDate", "lastDivAmt", "divFreq",
            "divYears5", "divStreak", "divGrowth", "divAvg5", "divRecent", "divYieldAvg", "divYieldAvgPrev", "lastDivYieldAvg")
    out = dict.fromkeys(keys)
    if "Dividends" not in df.columns:
        return out
    last_px, end = float(df["Close"].iloc[-1]), df.index[-1]
    d = df["Dividends"]
    d = d[d > 0]
    out["divYears5"], out["divStreak"] = 0, 0
    if d.empty:
        out.update(divCur=0.0, divPrev=0.0, divYield=0.0, divYieldPrev=0.0, divFreq=0, divYieldAvg=0.0, divYieldAvgPrev=0.0)
        return out
    this = end.year
    by_year = d.groupby(d.index.year).sum()
    cur, prev = float(by_year.get(this, 0.0)), float(by_year.get(this - 1, 0.0))
    out["divCur"], out["divPrev"] = cur, prev
    out["divYield"] = cur / last_px if last_px else None
    out["divYieldPrev"] = prev / last_px if last_px else None
    out["divFreq"] = int((d.index.year == this).sum())
    # Bu yıl (şimdiye kadar) / geçen yıl; bu yıl henüz ödeme yoksa yıl bitmediği için hesaplanmaz (−%100 yanıltıcı olur)
    out["divGrowth"] = (cur / prev - 1) if prev > 0 and cur > 0 else None
    out["lastDivDate"] = d.index[-1].strftime("%Y-%m-%d")
    out["lastDivAmt"] = float(d.iloc[-1])
    # Son ~400 günün temettüleri (portföyde hak sahipliği tespiti için): [[hak kullanım tarihi, hisse başı brüt TL]]
    recent = d[d.index > end - pd.DateOffset(days=400)]
    out["divRecent"] = [[i.strftime("%Y-%m-%d"), round(float(x), 4)] for i, x in recent.items()]
    years = set(d.index.year)
    out["divYears5"] = sum(y in years for y in range(this - 4, this + 1))  # bu yıl dahil son 5 takvim yılı
    # Kesintisiz yıl: bu yıl henüz ödemediyse geçen yıldan saymaya başla
    y = this if this in years else this - 1
    streak = 0
    while y in years:
        streak, y = streak + 1, y - 1
    out["divStreak"] = streak
    full = [by_year.get(yy, 0.0) for yy in range(this - 5, this)]  # tamamlanmış son 5 yıl
    out["divAvg5"] = (sum(full) / 5) / last_px if last_px else None
    # Dönem ortalama fiyatı verimi: yıl içindeki her ödemenin kendi dönem ortalamasına göre verimi toplanır.
    # O yılın bir ödemesi hesaplanamıyorsa (fiyat geçmişi yetersiz) yıl toplamı boş bırakılır.
    ay = avg_price_yields(df)
    for key, yr in (("divYieldAvg", this), ("divYieldAvgPrev", this - 1)):
        v = ay[ay.index.year == yr]
        out[key] = None if v.isna().any() else float(v.sum())
    out["lastDivYieldAvg"] = None if ay.empty or pd.isna(ay.iloc[-1]) else float(ay.iloc[-1])
    return out


# ----------------------------------------------------------------------------
# Destek / direnç: confluence (kesişim) bölgeleri
# ----------------------------------------------------------------------------
SR_W = {  # kaynak kodu -> ağırlık (uzun dönem = daha güçlü)
    "Yh": 4, "Yl": 4, "Ye": 3, "Qh": 3, "Ql": 3, "Qe": 2.25, "Mh": 2, "Ml": 2, "Me": 1.5, "Wh": 1, "Wl": 1, "We": 0.75,
    "Yo": 2.5, "Mo": 1.25, "Wo": 0.75, "SWH": 1.5, "SWL": 1.5, "POC": 3, "VAH": 2, "VAL": 2, "52H": 2.5, "52L": 2.5,
    "S200": 2, "S50": 1.5, "WS50": 2, "PP": 1.25, "PS1": 1, "PR1": 1, "GAP": 1, "RND": 0.5,
}


def _period_levels(df: pd.DataFrame, rule: str, key: str, completed: bool) -> list[tuple[float, str]]:
    """Önceki tamamlanmış dönemin yüksek/düşük/orta seviyeleri + içinde bulunulan dönemin açılışı."""
    g = df.resample(rule).agg({"Open": "first", "High": "max", "Low": "min", "Close": "last"}).dropna()
    if len(g) < 2:
        return []
    prev = g.iloc[-1] if completed else g.iloc[-2]
    out = [(prev.High, f"{key}h"), (prev.Low, f"{key}l"), ((prev.High + prev.Low) / 2, f"{key}e")]
    if not completed and key in ("W", "M", "Y"):
        out.append((g.iloc[-1].Open, f"{key}o"))
    return out


def _volume_profile(h, lo, v, bins=50):
    top, bot = float(np.nanmax(h)), float(np.nanmin(lo))
    if not (top > bot):
        return []
    edges = np.linspace(bot, top, bins + 1)
    prof = np.zeros(bins)
    for hi_, lo_, vol in zip(h, lo, v):
        if not (vol > 0) or not np.isfinite(hi_) or not np.isfinite(lo_):
            continue
        i0 = min(bins - 1, max(0, int((lo_ - bot) / (top - bot) * bins)))
        i1 = min(bins - 1, max(0, int((hi_ - bot) / (top - bot) * bins)))
        prof[i0:i1 + 1] += vol / (i1 - i0 + 1)
    if prof.sum() <= 0:
        return []
    mid = (edges[:-1] + edges[1:]) / 2
    poc = int(prof.argmax())
    lo_i = hi_i = poc
    acc, total = prof[poc], prof.sum()
    while acc < 0.7 * total and (lo_i > 0 or hi_i < bins - 1):  # değer alanı: POC'tan büyük komşuya doğru genişle
        up = prof[hi_i + 1] if hi_i < bins - 1 else -1
        dn = prof[lo_i - 1] if lo_i > 0 else -1
        if up >= dn:
            hi_i += 1; acc += up
        else:
            lo_i -= 1; acc += dn
    return [(mid[poc], "POC"), (edges[hi_i + 1], "VAH"), (edges[lo_i], "VAL")]


def sr_metrics(df: pd.DataFrame) -> dict:
    """Aday seviyeleri toplar, ATR toleransıyla bölgelere birleştirir, ağırlık ve kesişim sayısıyla puanlar.
    Döner: sup/res (en güçlü 3 bölge, yakından uzağa) + en yakın destek/dirence uzaklık."""
    out = {"srSup": [], "srRes": [], "supDist": None, "resDist": None, "supN": None, "resN": None, "supS": None, "resS": None, "supLvl": None}
    if len(df) < 120:
        return out
    c, h, lo, v = (df[k].to_numpy(float) for k in ("Close", "High", "Low", "Volume"))
    p, last_day = c[-1], df.index[-1]
    atr = rma(true_range(h, lo, c), 14)[-1]
    tol = max(0.5 * atr if np.isfinite(atr) else 0, 0.005 * p)
    nb = last_day + pd.offsets.BDay(1)
    cands: list[tuple[float, str]] = []
    cands += _period_levels(df, "W-FRI", "W", last_day.weekday() == 4)
    cands += _period_levels(df, "ME", "M", nb.month != last_day.month)
    cands += _period_levels(df, "QE", "Q", nb.quarter != last_day.quarter)
    cands += _period_levels(df, "YE", "Y", nb.year != last_day.year)
    # Haftalık dönüş noktaları (2 yıl, iki yanda 2 bar)
    w = df.resample("W-FRI").agg({"High": "max", "Low": "min", "Close": "last"}).dropna().iloc[-104:]
    wh, wl = w["High"].to_numpy(), w["Low"].to_numpy()
    for i in range(2, len(w) - 2):
        if wh[i] == max(wh[i - 2:i + 3]):
            cands.append((wh[i], "SWH"))
        if wl[i] == min(wl[i - 2:i + 3]):
            cands.append((wl[i], "SWL"))
    # Hacim profili (1 yıl), 52 hafta, ortalamalar
    y1 = slice(-252, None)
    cands += _volume_profile(h[y1], lo[y1], v[y1])
    cands += [(np.nanmax(h[y1]), "52H"), (np.nanmin(lo[y1]), "52L")]
    for n, key in ((200, "S200"), (50, "S50"), (250, "WS50")):
        if len(c) >= n:
            cands.append((c[-n:].mean(), key))
    # Aylık klasik pivot (önceki ay)
    mo = df.resample("ME").agg({"High": "max", "Low": "min", "Close": "last"}).dropna()
    if len(mo) >= 2:
        pm = mo.iloc[-1] if nb.month != last_day.month else mo.iloc[-2]
        pp = (pm.High + pm.Low + pm.Close) / 3
        cands += [(pp, "PP"), (2 * pp - pm.High, "PS1"), (2 * pp - pm.Low, "PR1")]
    # Kapanmamış boşluklar (1 yıl)
    hh, ll = h[y1], lo[y1]
    for i in range(1, len(hh)):
        if ll[i] > hh[i - 1] * 1.005 and np.nanmin(ll[i:]) > hh[i - 1]:
            cands.append(((ll[i] + hh[i - 1]) / 2, "GAP"))
        elif hh[i] < ll[i - 1] * 0.995 and np.nanmax(hh[i:]) < ll[i - 1]:
            cands.append(((hh[i] + ll[i - 1]) / 2, "GAP"))
    # Yuvarlak sayılar
    m = 10 ** math.floor(math.log10(p))
    step = m / 2 if p / m < 3 else m
    k = math.ceil(p * 0.7 / step)
    while k * step <= p * 1.3:
        cands.append((k * step, "RND")); k += 1
    cands = sorted((float(x), s) for x, s in cands if np.isfinite(x) and p * 0.7 <= x <= p * 1.3)
    # Bölgelere birleştir: bir öncekine tol'dan yakın ve bölge genişliği 2·tol'u aşmıyorsa aynı bölge
    zones, cur = [], []
    for x, src in cands:
        if cur and (x - cur[-1][0] > tol or x - cur[0][0] > 2 * tol):
            zones.append(cur); cur = []
        cur.append((x, src))
    if cur:
        zones.append(cur)
    res_z = []
    for z in zones:
        xs = [x for x, _ in z]
        wts = [SR_W[s] for _, s in z]
        srcs = sorted({s for _, s in z}, key=lambda s: -SR_W[s])
        # Kesişim sayısı = farklı YÖNTEM sayısı (haftalık tepe ve dip aynı yöntem: rol değişimi ağırlığa eklenir, sayıya değil)
        n = len({"SW" if s in ("SWH", "SWL") else s for s in srcs if s != "RND"})
        if n < 2:
            continue  # tek yöntemli seviye "major" sayılmaz
        mid = float(np.average(xs, weights=wts))
        res_z.append({"lo": min(xs), "hi": max(xs), "m": mid, "s": round(sum(wts), 2), "n": n, "src": srcs})
    sup = sorted([z for z in res_z if z["m"] < p], key=lambda z: -z["s"])[:3]
    res = sorted([z for z in res_z if z["m"] >= p], key=lambda z: -z["s"])[:3]
    sup.sort(key=lambda z: -z["m"]); res.sort(key=lambda z: z["m"])  # yakından uzağa
    rnd = lambda x: round(x, 2 if x >= 1 else 4)  # noqa: E731
    for z in sup + res:
        z["lo"], z["hi"], z["m"] = rnd(z["lo"]), rnd(z["hi"]), rnd(z["m"])
    out["srSup"], out["srRes"] = sup, res
    if sup:
        out["supDist"] = max(0.0, (p - sup[0]["hi"]) / p); out["supN"] = sup[0]["n"]; out["supS"] = sup[0]["s"]; out["supLvl"] = sup[0]["m"]
    if res:
        out["resDist"] = max(0.0, (res[0]["lo"] - p) / p); out["resN"] = res[0]["n"]; out["resS"] = res[0]["s"]
    return out


def pct(a, b):
    try:
        a, b = float(a), float(b)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(a) and math.isfinite(b)) or b == 0:
        return None
    return a / b - 1


def last_cross(a: np.ndarray, b: np.ndarray, lookback: int):
    """a, b'yi son `lookback` barda yukarı ('up') ya da aşağı ('down') kestiyse döner."""
    diff = a - b
    for i in range(len(diff) - 1, max(len(diff) - lookback, 1) - 1, -1):
        p, q = diff[i - 1], diff[i]
        if not (np.isfinite(p) and np.isfinite(q)):
            break
        if p <= 0 < q:
            return "up"
        if p >= 0 > q:
            return "down"
    return None


def metrics(df: pd.DataFrame, idx: pd.DataFrame | None) -> dict:
    c = df["Close"].to_numpy(float)
    h = df["High"].to_numpy(float)
    lo = df["Low"].to_numpy(float)
    v = df["Volume"].fillna(0).to_numpy(float)
    n, last = len(c), c[-1]

    def ago(k):
        return c[-1 - k] if n > k else None

    m = {
        "date": df.index[-1].strftime("%Y-%m-%d"),
        "last": last,
        "chg1d": pct(last, ago(1)),
        "chg1w": pct(last, ago(5)),
        "chg1m": pct(last, ago(21)),
        "chg3m": pct(last, ago(63)),
        "chg6m": pct(last, ago(126)),
        "chg1y": pct(last, ago(252)),
    }
    prev_year = df["Close"][df.index.year < df.index[-1].year]
    m["ytd"] = pct(last, prev_year.iloc[-1]) if len(prev_year) else None

    s20, s50, s200 = sma(c, 20), sma(c, 50), sma(c, 200)
    m["vsSma20"] = pct(last, s20[-1])
    m["vsSma50"] = pct(last, s50[-1])
    m["vsSma200"] = pct(last, s200[-1])
    if np.isfinite(s50[-1]) and np.isfinite(s200[-1]):
        m["trend"] = "up" if last > s50[-1] > s200[-1] else "down" if last < s50[-1] < s200[-1] else "flat"
    else:
        m["trend"] = None
    cross = last_cross(s50, s200, 10)
    m["cross"] = {"up": "golden", "down": "death"}.get(cross)

    m["rsi"] = wilder_rsi(c)[-1]
    macd = ema(c, 12) - ema(c, 26)
    hist = macd - ema(macd, 9)
    m["macdPct"] = hist[-1] / last if last else None
    m["macdCross"] = last_cross(hist, np.zeros_like(hist), 3)

    k, d = stoch_rsi(c)
    m["stochK"], m["stochD"] = k[-1], d[-1]
    m["stochCross"] = last_cross(k, d, 3)
    atr14 = rma(true_range(h, lo, c), 14)
    m["atrPct"] = atr14[-1] / last if np.isfinite(atr14[-1]) else None
    fi, tr = fisher(h, lo)
    m["fisher"] = fi[-1]
    m["fisherCross"] = last_cross(fi, tr, 2)
    st_line, st_tr = supertrend(h, lo, c)
    if np.isfinite(st_tr[-1]):
        m["stTrend"] = "up" if st_tr[-1] > 0 else "down"
        m["stDist"] = pct(last, st_line[-1])
        flip = last_cross(st_tr, np.zeros_like(st_tr), 3)
        m["stFlip"] = flip
    else:
        m["stTrend"] = m["stDist"] = m["stFlip"] = None
    tenkan, kijun, sa, sb = ichimoku(h, lo)
    if np.isfinite(sa[-1]) and np.isfinite(sb[-1]):
        top, bot = max(sa[-1], sb[-1]), min(sa[-1], sb[-1])
        m["ichi"] = "above" if last > top else "below" if last < bot else "in"
    else:
        m["ichi"] = None
    m["tkCross"] = last_cross(tenkan, kijun, 3)
    vw = vwma(c, v, 20)
    m["vsVwma20"] = pct(last, vw[-1])

    hi52, lo52 = np.nanmax(h[-252:]), np.nanmin(lo[-252:])
    m["hi52"], m["lo52"] = hi52, lo52
    m["distHi52"] = pct(last, hi52)
    m["distLo52"] = pct(last, lo52)

    avg20 = v[-21:-1].mean() if n > 21 else np.nan
    m["volRatio"] = v[-1] / avg20 if avg20 and np.isfinite(avg20) and avg20 > 0 else None
    m["turnover"] = float((c[-20:] * v[-20:]).mean())

    lr = np.diff(np.log(c))
    m["volat"] = float(lr[-63:].std(ddof=1) * math.sqrt(252)) if len(lr) >= 63 else None

    m["beta"] = m["rs3m"] = None
    if idx is not None and len(idx):
        j = pd.concat([df["Close"], idx["Close"]], axis=1, join="inner").iloc[-253:]
        r = j.pct_change().dropna()
        if len(r) > 60 and r.iloc[:, 1].var() > 0:
            m["beta"] = float(r.iloc[:, 0].cov(r.iloc[:, 1]) / r.iloc[:, 1].var())
        ic = idx["Close"].to_numpy(float)
        if m["chg3m"] is not None and len(ic) > 63:
            m["rs3m"] = m["chg3m"] - pct(ic[-1], ic[-64])
    m["points"] = n
    return m


def quality_scores(t: str, df: pd.DataFrame, m: dict, f: dict, fin: dict | None, fin_dir: Path, mkt_yield=None, mk=None) -> dict:
    """F-skoru, temettü güvenlik skoru ve verim bandı; mali tablo özeti ve skor dökümü data/fin/KOD.json'a yazılır."""
    out = {"fScore": None, "dsScore": None}
    fq = scores.piotroski(fin)
    out["fScore"] = fq["fScore"]
    d = df["Dividends"] if "Dividends" in df.columns else pd.Series(dtype=float)
    d = d[d > 0]
    end = df.index[-1]
    per_share12 = float(d[d.index > end - pd.DateOffset(days=365)].sum())
    # Dağıtma oranı: şirketin kendi temettüsü (hisse başı brüt × pay sayısı) / son 12 ay ana ortaklık net kârı.
    # Nakit akışındaki temettü kalemi holdinglerde azınlık paylarına ödenenleri de içerdiği için yalnızca yedektir.
    payout, paid12 = f.get("payout"), None
    F = scores.Fin(fin)
    if f.get("mcap") and m.get("last"):
        paid12 = per_share12 * f["mcap"] / m["last"]
        net = F.ttm(*F.latest, "net") if F.latest else None
        if net and net > 0:
            payout = paid12 / net
        elif net is not None:
            payout = None  # zarar: oran anlamsız
    out["payout"] = payout
    ds = {"dsScore": None, "dsParts": None}
    if (m.get("divCur") or 0) > 0 or (m.get("divPrev") or 0) > 0:  # son iki takvim yılında temettü ödeyenler
        by_year = {int(k): float(v) for k, v in d.groupby(d.index.year).sum().items()}
        ds = scores.dividend_safety(fin, {
            "payout": payout, "roe": f.get("roe"), "fScore": fq["fScore"], "divYears5": m.get("divYears5"),
            "divStreak": m.get("divStreak"), "divByYear": by_year, "curYear": end.year, "divPaid12": per_share12, "paid12": paid12})
    out["dsScore"] = ds["dsScore"]
    out.update(scores.yield_band(df, mkt_yield))
    st = scores.statements(fin)
    # Değerleme bandı (kendi geçmişine göre) ve dolar bazlı büyüme
    shares = f["mcap"] / m["last"] if f.get("mcap") and m.get("last") else None
    val = {}
    try:
        val = valuation.bands(valuation.ratio_history(df["Close"], fin, shares))
        out.update(valuation.usd_growth(fin, mk.get("fx") if mk else None))
    except Exception as e:  # noqa: BLE001 — değerleme hatası hisseyi düşürmesin
        print(f"  {t}: değerleme bandı hesaplanamadı ({e}).", flush=True)
    for k in valuation.KEYS:
        out[k + "P"] = val[k]["p"] if k in val else None
    # DCF (dolar bazında) ve ters DCF; hisse sayfasındaki hesaplayıcı girdileri kullanır
    dc = dcf.inputs(t, {**f, **m}, fin, mk) if fin else {"ok": False, "why": "Mali tablo verisi yok."}
    out.update(dcf.summary_fields(dc))
    if st or ds["dsParts"] or fq["fItems"] or val:
        payload = {"st": st, "f": fq, "ds": ds["dsParts"], "payout": payout, "dcf": dc, "val": val}
        (fin_dir / f"{t}.json").write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return out
