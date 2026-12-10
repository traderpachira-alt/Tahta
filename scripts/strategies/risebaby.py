"""Rise Baby: dipte çekiç ve ertesi gün onay (alım kurulumu).

Kurallar (yalnızca o güne kadarki veri; canlı sinyal ve test aynı kodu kullanır):
  Çekiç (t-1): alt fitil ≥ 2 × gövde ve mumun en az yarısı, üst fitil ≤ mumun %25'i, mum boyu (en yüksek − en düşük) ≥ 0,5 ATR;
               en düşüğü son 10 mumun (kendisi dahil) en düşüğü. Hepsi çekiç gününün kapanışında bilinir.
  Onay (t):    yeşil mum, kapanış çekicin en yükseğinin üstünde. Onay yalnızca ertesi mumda aranır; gelmezse kurulum düşer.
  FVG:         çekiçten önceki 80 mumda oluşmuş, çekiç anında doldurulmamış ve girişin ÜSTÜNDE kalan bir düşüş FVG'si varsa işlem
               yok (morning star'daki kuralın aynısı; hedefe giden yolda direnç).
İşlem: giriş onay mumunun kapanışında; başlangıç stopu = iki mumun en düşüğü × (1 − %0,1). Varsayılan çıkış takip eden stop
(+1R'den sonra en yüksek fiyatın 1R altı); karşılaştırma için sabit 3R ve 5R.

Araştırma (2016–2026, günlük; 2016 öncesi Yahoo BIST verisinde açılış fiyatı güvenilir olmadığı için dışarıda): kurallar ve
ayarlar 2016–2020'de seçildi, 2021–2026'da değiştirilmeden sınandı. Yutan boğa ve içeride mum kırılımı aynı testte geçmedi.
"""
from __future__ import annotations

import numpy as np

from .morningstar import unfilled_bearish_fvgs

ID = "risebaby"
TIMEFRAMES = ("1D",)
VARIANTS = {"trail": "Takip eden stop (+1R sonrası 1R)", "3": "Sabit hedef 3R", "5": "Sabit hedef 5R"}
DEFAULT_V = "trail"
TRAIL = (1.0, 1.0)
WARMUP = 22
ACCOUNT_RISK = 0.01
LOW_LOOK = 10            # çekicin en düşüğü son 10 mumun en düşüğü (kendisi dahil)
MIN_RANGE_ATR = 0.5      # çekiç mumunun boyu ≥ 0,5 ATR (fiyat adımı kadar oynayan mikro mumlar elenir)
WICK_BODY = 2.0          # alt fitil ≥ 2 × gövde
WICK_MIN = 0.5           # alt fitil ≥ mumun yarısı
UPPER_MAX = 0.25         # üst fitil ≤ mumun %25'i
STOP_BUF = 0.001
CAND_MAX_DIST = 0.06

META = {
    "name": "Rise Baby",
    "group": "formasyon",
    "status": "live",
    "short": "Dipte çekiç + ertesi gün onay",
    "candNote": "Son 10 günün dibinde çekiç mumu oluşmuş; bir sonraki mum yeşil ve çekicin en yükseğinin üstünde kapanırsa sinyal "
                "oluşur. Onay gelmezse kurulum düşer. Kesin stop, onay mumunun en düşüğü de hesaba katılarak kapanıştan sonra belirlenir.",
    "summary": "Son 10 günün dibinde uzun alt fitilli çekiç (satıcılar fiyatı bastırdı, alıcılar geri aldı) ve ertesi gün çekicin "
               "tepesinin üstünde kapanan yeşil mum",
    "rules": [
        "Çekiç: alt fitil gövdenin en az 2 katı ve mumun en az yarısı, üst fitil mumun en fazla %25'i",
        "Çekicin boyu (en yüksek − en düşük) en az 0,5 ATR",
        "Çekicin en düşüğü son 10 günün (kendisi dahil) en düşüğü",
        "Onay: ertesi gün yeşil mum, kapanış çekicin en yükseğinin üstünde (yalnızca ertesi gün)",
        "Yol açık: çekiçten önceki 80 günde oluşmuş, doldurulmamış ve girişin üstünde kalan bir düşüş FVG'si (fiyat boşluğu) yok",
        "Likidite: 20 günlük ortalama işlem hacmi en az 20 mn ₺",
        "Giriş: onay mumunun kapanışı · Başlangıç stopu: iki mumun en düşüğünün %0,1 altı (1R = giriş − stop)",
        "Çıkış: fiyat +1R'ye ulaşınca stop, görülen en yüksek fiyatın 1R altından takip eder (yalnızca yukarı); sabit hedef yok · En fazla 60 işlem günü",
    ],
    "notes": [
        "Araştırma 2016–2026: kurallar 2016–2020'de seçildi, 2021–2026'da değiştirilmeden sınandı. İşlem başına +0,42R / +0,32R; "
        "aynı koşulda (10 günlük dipte) rastgele giriş +0,12R / +0,13R. 11 yılın 9'unda rastgeleden iyi; medyan işlem kârlı, "
        "uçlar atılınca da artıda.",
        "Doldurulmamış düşüş FVG'si filtresi belirleyici: filtre olmadan işlem sayısı ~4 kat, işlem başına sonuç yarıya iner.",
        "BIST 30, 31–100. sıralar ve endeks dışında ayrı ayrı rastgeleden iyi; en güçlü BIST 30'da.",
        "Büyük çekiçler (boyu ≥ 1,2 ATR) işlem başına daha iyi (+0,42R, yılda ~25 işlem) ama seyrek; 0,5 ATR yılda ~70 işlem verir.",
        "Diğer stratejilerle örtüşmesi düşük (±3 gün içinde Donchian %6, FVG Push %7, Morning star %7).",
        "2016 öncesi test edilmedi: Yahoo'nun eski BIST verisinde açılış fiyatı çoğu zaman kapanışa eşit, mum gövdesi ölçülemiyor.",
        "4 saatlik mumlarda da denendi (2024–2026): rastgeleden iyi ama günlükten belirgin zayıf ve birkaç işleme bağlı; saatlik veri "
        "biriktikçe yeniden test edilecek.",
        "Eski \"Rise Baby\" (10 günde +%25 momentum) pasif stratejinin adı Hızlı Yükseliş Devamı oldu.",
    ],
}


def is_hammer(F, b) -> bool:
    """b mumu, son LOW_LOOK mumun dibinde çekiç mi (yalnızca b'ye kadarki veri)."""
    o, h, lo, c, atr = F["o"], F["h"], F["l"], F["c"], F["atr"]
    rng = h[b] - lo[b]
    if not (rng > 0 and np.isfinite(atr[b]) and rng >= MIN_RANGE_ATR * atr[b]):
        return False
    body = abs(c[b] - o[b])
    lower = min(o[b], c[b]) - lo[b]
    upper = h[b] - max(o[b], c[b])
    return bool(lower >= WICK_BODY * body and lower >= WICK_MIN * rng and upper <= UPPER_MAX * rng
                and lo[b] <= lo[max(0, b - LOW_LOOK + 1):b + 1].min())


def overhead_fvg(F, a, entry) -> tuple[float, float] | None:
    """a anında doldurulmamış ve girişin üstünde kalan düşüş FVG'si (en düşük olanı) ya da None."""
    gs = [g for g in unfilled_bearish_fvgs(F, a) if g[0] > entry]
    return min(gs) if gs else None


def signal(F, t) -> dict | None:
    if t < WARMUP:
        return None
    o, h, lo, c = F["o"], F["h"], F["l"], F["c"]
    if not (c[t] > o[t] and c[t] > h[t - 1] and is_hammer(F, t - 1)):
        return None
    if overhead_fvg(F, t - 1, c[t]) is not None:
        return None
    return {"entry": c[t], "stop": min(lo[t - 1], lo[t]) * (1 - STOP_BUF)}


def baseline_stop(F, t) -> float:
    return min(F["l"][t - 1], F["l"][t]) * (1 - STOP_BUF)


def candidate(F, b) -> dict | None:
    """b kapanışında çekiç hazırsa bir sonraki mum için tetik. Girişin üstünde kalan doldurulmamış düşüş FVG'si sinyali
    engellediği için kapanış bu boşlukların alt sınırını da geçmelidir (etkin tetik)."""
    if b < WARMUP or not is_hammer(F, b):
        return None
    h, lo, c = F["h"], F["l"], F["c"]
    trig = h[b]
    blocks = [g for g in unfilled_bearish_fvgs(F, b) if g[0] > trig]
    eff = max([trig] + [g[0] for g in blocks])
    dist = eff / c[b] - 1
    if dist > CAND_MAX_DIST:
        return None
    stop = lo[b] * (1 - STOP_BUF)
    return {"trig": trig, "eff": eff, "dist": dist, "stop": stop, "risk": (eff - stop) / eff,
            "fvg": max(blocks, key=lambda g: g[0]) if blocks else None, "d1": b, "d2": b}
