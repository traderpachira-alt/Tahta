"""Veri kaynakları: hisse evreni ve endeks dilimleri (Borsa İstanbul), pazarlar (KAP), tedbirler (GCM Yatırım),
yaklaşan temettüler (temettuhisseleri.com), altın/döviz/kripto fiyatları. fetch_data.py'nin bir adımı."""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
from pathlib import Path

from stock_metrics import pct


HERE = Path(__file__).resolve().parent
INDEX = "XU100"

# Borsa İstanbul'un resmi endeks bileşen dosyası (her çalışmada güncel hali çekilir).
BIST_CSV_URL = "https://www.borsaistanbul.com/datum/hisse_endeks_ds.csv"
BIST_CSV_FALLBACK = HERE / "endeks_bilesenleri.csv"  # indirme olmazsa kullanılan yedek
# En dar endeksten genişe: bir hisse hangi endekste ilk görünüyorsa o etiketi alır.
TIERS = [("XU030", "30"), ("XU050", "50"), ("XU100", "100"), ("XUTUM", "TÜM")]


# ----------------------------------------------------------------------------
# Veri kaynakları
# ----------------------------------------------------------------------------
def _decode(raw: bytes) -> str:
    for enc in ("utf-8-sig", "cp1254", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def load_universe(cache_dir: Path):
    """BIST TÜM hisselerini ve her birinin en dar endeksini (30/50/100/TÜM) döner."""
    import urllib.request

    cached = cache_dir / "endeks.csv"
    text, source = None, None
    try:
        req = urllib.request.Request(BIST_CSV_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            t = _decode(r.read())
        if ";XUTUM;" in t:
            text, source = t, "borsaistanbul.com"
            cached.parent.mkdir(parents=True, exist_ok=True)
            cached.write_text(text, encoding="utf-8")
    except Exception as e:
        print(f"  Endeks listesi indirilemedi ({e}); yedek kullanılacak.", flush=True)
    if text is None:
        for p in (cached, BIST_CSV_FALLBACK):
            if p.exists():
                text, source = p.read_text(encoding="utf-8"), f"yedek: {p.name}"
                break
    if text is None:
        sys.exit("HATA: endeks bileşen listesi bulunamadı.")

    members: dict[str, set[str]] = {code: set() for code, _ in TIERS}
    names: dict[str, str] = {}
    date = None
    for line in text.splitlines():
        r = line.split(";")
        if len(r) < 6 or r[2] not in members:
            continue
        code = r[0].split(".")[0].strip().upper()
        members[r[2]].add(code)
        names.setdefault(code, r[1].strip())
        date = r[5].strip()
    tier = {}
    for code, label in TIERS:
        for t in members[code]:
            tier.setdefault(t, label)
    universe = sorted(tier)
    print(f"Endeks listesi ({source}, {date}): " +
          ", ".join(f"{c} {len(members[c])}" for c, _ in TIERS), flush=True)
    return universe, tier, names, date


# KAP "Pazarlar" sayfası tüm pay piyasası pazarlarını ve şirket kodlarını içerir (sayfa herkese açık).
KAP_MARKETS_URL = "https://www.kap.org.tr/tr/Pazarlar?market=WUlMRElaIFBBWkFS"
MARKET_SHORT = {  # KAP pazar adı -> kısa etiket (sıra = öncelik, birden fazla pazarda görünen kod için)
    "YILDIZ PAZAR": "Yıldız", "ANA PAZAR": "Ana", "ALT PAZAR": "Alt", "YAKIN İZLEME PAZARI": "YİP",
    "GİRİŞİM SERMAYESİ PAZARI": "GSP", "PİYASA ÖNCESİ İŞLEM PLATFORMU": "PÖİP",
}


def load_markets(cache_dir: Path, max_age_h: float = 20) -> dict[str, str]:
    """{KOD: 'Yıldız' | 'Ana' | 'Alt' | 'YİP' | ...}; KAP'a ulaşılamazsa önbellek."""
    import re
    import urllib.request

    cache = cache_dir / "pazar.json"
    try:
        old = json.loads(cache.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        old = {}
    if old.get("data") and time.time() - old.get("_ts", 0) < max_age_h * 3600:
        return old["data"]
    try:
        req = urllib.request.Request(KAP_MARKETS_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            t = r.read().decode("utf-8", "replace").replace('\\"', '"')
        rank = {k: i for i, k in enumerate(MARKET_SHORT)}
        out, fin, cur = {}, None, None
        for m in re.finditer(r'"financialMarketName":"([^"]+)"|"marketName":"([^"]+)"|"stockCode":"([^"]*)"', t):
            if m.group(1):
                fin = m.group(1)
            elif m.group(2):
                cur = m.group(2) if fin == "PAY PİYASASI" and m.group(2) in MARKET_SHORT else None
            elif cur:
                for code in m.group(3).split(","):
                    code = code.strip()
                    if code and (code not in out or rank[cur] < rank[out[code]]):
                        out[code] = cur
        data = {c: MARKET_SHORT[m] for c, m in out.items()}
        if sum(v == "Yıldız" for v in data.values()) < 50:
            raise RuntimeError(f"beklenenden az hisse ({len(data)})")
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"_ts": time.time(), "data": data}, ensure_ascii=False), encoding="utf-8")
        print("Pazarlar (KAP): " + ", ".join(f"{v} {sum(x == v for x in data.values())}" for v in MARKET_SHORT.values()), flush=True)
        return data
    except Exception as e:
        print(f"  Pazar listesi alınamadı ({e}); önbellek kullanılacak.", flush=True)
        return old.get("data") or {}


MEASURES_FILE = HERE / "tedbirler.csv"
# GCM Yatırım'ın herkese açık "Tedbir Kapsamındaki Pay Senetleri" tablosu (sayfanın kendi HTML'inde gelir).
GCM_MEASURES_URL = "https://www.gcmyatirim.com.tr/borsa/tedbir-kapsamindaki-pay-senetleri"
MEASURE_COLS = {  # tablo başlığı -> arayüzde gösterilecek ad
    "AÇIĞA SATIŞ YASAĞI": "Açığa satış yasağı", "BRÜT TAKAS": "Brüt takas", "EMİR İPTALİ": "Emir iptali yasağı",
    "KREDİLİ İŞLEM YASAĞI": "Kredili işlem yasağı", "PİYASA EMRİ YASAĞI": "Piyasa emri yasağı",
    "TEK FİYAT UYGULANMASI": "Tek fiyat", "EMİR KISITLAMASI": "Emir kısıtlaması",
}


def _tr_date(x: str):
    try:
        return dt.datetime.strptime(x.strip(), "%d.%m.%Y").date()
    except ValueError:
        return None


def fetch_gcm_measures(cache_dir: Path) -> tuple[dict[str, list[dict]], str | None]:
    """GCM tablosundan tedbirler; alınamazsa son başarılı sonuç (önbellek). Döner: (tedbirler, güncelleme zamanı)."""
    import html as html_lib
    import re
    import urllib.request

    cache = cache_dir / "tedbir_gcm.json"
    try:
        req = urllib.request.Request(GCM_MEASURES_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=40) as r:
            page = r.read().decode("utf-8", "replace")
        tables = [t for t in re.findall(r"<table.*?</table>", page, re.S) if "HİSSE KODU" in t]
        if not tables:
            raise RuntimeError("tedbir tablosu bulunamadı (sayfa yapısı değişmiş olabilir)")
        rows = [[html_lib.unescape(re.sub(r"<[^>]+>", "", c)).strip()
                 for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)]
                for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tables[0], re.S)]
        head, body = rows[0], rows[1:]
        if head[:3] != ["HİSSE KODU", "BAŞLANGIÇ TARİHİ", "BİTİŞ TARİHİ"]:
            raise RuntimeError(f"beklenmeyen tablo başlığı: {head[:3]}")
        out: dict[str, list[dict]] = {}
        for r in body:
            if len(r) < len(head) or not re.fullmatch(r"[A-Z0-9]{3,6}", r[0]):
                continue
            start, end = _tr_date(r[1]), _tr_date(r[2])
            for col, val in zip(head[3:], r[3:]):
                if val and col in MEASURE_COLS:
                    out.setdefault(r[0], []).append({
                        "type": MEASURE_COLS[col], "from": start.isoformat() if start else None,
                        "to": end.isoformat() if end else None, "note": None})
        stamp = dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"at": stamp, "data": out}, ensure_ascii=False), encoding="utf-8")
        return out, stamp
    except Exception as e:
        print(f"  GCM tedbir listesi alınamadı ({e}); önbellek kullanılacak.", flush=True)
        try:
            old = json.loads(cache.read_text(encoding="utf-8"))
            return old.get("data") or {}, old.get("at")
        except (OSError, ValueError):
            return {}, None


def load_measures(cache_dir: Path, path: Path = MEASURES_FILE) -> tuple[dict[str, list[dict]], str | None]:
    """Süresi dolmamış tedbirler: GCM tablosu + elle tutulan tedbirler.csv.
    Döner: ({KOD: [{"type", "from", "to", "note"}]}, GCM güncelleme zamanı)."""
    today = dt.date.today()
    gcm, stamp = fetch_gcm_measures(cache_dir)
    out: dict[str, list[dict]] = {}
    for code, items in gcm.items():
        for m in items:
            if m["to"] and dt.date.fromisoformat(m["to"]) < today:
                continue
            out.setdefault(code, []).append(m)
    d = _tr_date
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    for line in lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        r = [x.strip() for x in line.split(";")] + [""] * 5
        code, kind, start, end, note = r[:5]
        if code.lower() == "kod" or not code:
            continue
        e = d(end) if end else None
        if e and e < today:
            continue
        item = {"type": kind, "from": d(start).isoformat() if d(start) else None, "to": e.isoformat() if e else None, "note": note or None}
        lst = out.setdefault(code.upper(), [])
        same = next((m for m in lst if m["type"].lower() == kind.lower()), None)
        if same:  # GCM'de de varsa elle yazılan açıklama/tarih öncelikli
            same.update({k: v for k, v in item.items() if v})
        else:
            lst.append(item)
    print(f"Tedbirler: {sum(len(v) for v in out.values())} aktif tedbir, {len(out)} hisse "
          f"(GCM: {stamp or 'alınamadı'}).", flush=True)
    return out, stamp


# temettuhisseleri.com "Temettü Tarihleri" sayfası: açıklanmış ama henüz ödenmemiş temettüler.
# Yalnızca olgusal bilgiler alınır (kod, tarih, net pay başı tutar); sitenin tahminleri kullanılmaz.
UPCOMING_DIV_URL = "https://temettuhisseleri.com/temettutarihleri/"
TR_MONTHS = {m: i for i, m in enumerate(
    ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"], 1)}


def fetch_upcoming_dividends(cache_dir: Path, max_age_h: float = 6) -> tuple[dict[str, list[dict]], str | None]:
    """{KOD: [{"date": ISO | None, "net": TL}]}: tarihi belli yaklaşan ve tarihi açıklanmamış temettüler."""
    import html as html_lib
    import re
    import urllib.request

    cache = cache_dir / "temettu_yaklasan.json"
    try:
        old = json.loads(cache.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        old = {}
    if old.get("data") is not None and time.time() - old.get("_ts", 0) < max_age_h * 3600:
        return old["data"], old.get("at")

    def rows_of(table):
        return [[html_lib.unescape(re.sub(r"<[^>]+>", "", c)).strip()
                 for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)]
                for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", table, re.S)]

    def money(x):
        try:
            return float(x.replace("₺", "").replace(",", ".").strip())
        except ValueError:
            return None

    try:
        req = urllib.request.Request(UPCOMING_DIV_URL, headers={"User-Agent": "Mozilla/5.0 (Tahta; personal BIST dashboard)"})
        with urllib.request.urlopen(req, timeout=40) as r:
            page = r.read().decode("utf-8", "replace")
        tables = re.findall(r"<table.*?</table>", page, re.S)
        today = dt.date.today()
        out: dict[str, list[dict]] = {}
        # 1) Takvim: ay başlığı satırı ("Kasım 2026 | Yüzde | Pay Başı") ardından "KOD | 17 Kasım | %… | 0.36₺"
        cal = next((t for t in tables if re.search(r"(Ocak|Şubat|Mart|Nisan|Mayıs|Haziran|Temmuz|Ağustos|Eylül|Ekim|Kasım|Aralık) 20\d\d", t)), None)
        if cal is None:
            raise RuntimeError("temettü takvimi tablosu bulunamadı")
        year = None
        for r in rows_of(cal):
            m = re.fullmatch(r"(\w+) (20\d\d)", r[0]) if r else None
            if m and m.group(1) in TR_MONTHS:
                year = int(m.group(2))
                continue
            if len(r) >= 4 and year and re.fullmatch(r"[A-Z0-9]{3,6}", r[0]):
                dm = re.fullmatch(r"(\d{1,2}) (\w+)", r[1])
                if not dm or dm.group(2) not in TR_MONTHS:
                    continue
                d = dt.date(year, TR_MONTHS[dm.group(2)], int(dm.group(1)))
                if d >= today:
                    out.setdefault(r[0], []).append({"date": d.isoformat(), "net": money(r[3])})
        # 2) "Temettü kararı alınmış ama ödeme tarihi henüz açıklanmamış hisseler" (tarihsiz tablo)
        marker = page.find("ödeme tarihi henüz açıklanmamış")
        if marker > 0:
            t2 = re.search(r"<table.*?</table>", page[marker:], re.S)
            for r in rows_of(t2.group(0)) if t2 else []:
                if len(r) >= 3 and re.fullmatch(r"[A-Z0-9]{3,6}", r[0]):
                    out.setdefault(r[0], []).append({"date": None, "net": money(r[2])})
        for v in out.values():
            v.sort(key=lambda x: x["date"] or "9999")
        stamp = dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"_ts": time.time(), "at": stamp, "data": out}, ensure_ascii=False), encoding="utf-8")
        print(f"Yaklaşan temettüler: {sum(len(v) for v in out.values())} kayıt, {len(out)} hisse.", flush=True)
        return out, stamp
    except Exception as e:
        print(f"  Yaklaşan temettüler alınamadı ({e}); önbellek kullanılacak.", flush=True)
        return old.get("data") or {}, old.get("at")


OZ_TO_GRAM = 31.1034768
CRYPTO = ("BTC", "ETH", "SOL", "BNB", "USDT", "USDC")


def fetch_assets() -> dict[str, dict]:
    """Portföy için döviz ve emtia (TL karşılığı): USD, EUR, gram altın (XAU), gram gümüş (XAG).
    Altın/gümüş: uluslararası ons fiyatı (vadeli) × USD/TRY / 31,1035 — Kapalıçarşı fiyatından biraz farklıdır."""
    import yfinance as yf

    syms = {"USD": "USDTRY=X", "EUR": "EURTRY=X", "GC": "GC=F", "SI": "SI=F", **{c: f"{c}-USD" for c in CRYPTO}}
    try:
        d = yf.download(list(syms.values()), period="1mo", interval="1d", auto_adjust=False,
                        group_by="ticker", progress=False, threads=True)
        close = {k: d[v]["Close"].dropna() for k, v in syms.items()}
        if any(len(close[k]) < 2 for k in ("USD", "EUR", "GC", "SI")):
            raise RuntimeError("eksik seri")
        usd = close["USD"]
        out = {"TRY": {"last": 1.0, "chg1d": 0.0}}
        for k in ("USD", "EUR"):
            c = close[k]
            out[k] = {"last": float(c.iloc[-1]), "chg1d": pct(c.iloc[-1], c.iloc[-2]), "date": c.index[-1].strftime("%Y-%m-%d")}
        for k, src in (("XAU", "GC"), ("XAG", "SI")):
            g = (close[src] * usd.reindex(close[src].index).ffill() / OZ_TO_GRAM).dropna()
            out[k] = {"last": float(g.iloc[-1]), "chg1d": pct(g.iloc[-1], g.iloc[-2]), "date": g.index[-1].strftime("%Y-%m-%d")}
        # Kripto: USD fiyatı × USD/TRY (kripto hafta sonu da işlem görür; kur son iş gününden taşınır)
        for k in CRYPTO:
            c = close.get(k)
            if c is None or len(c) < 2:
                continue
            t = (c * usd.reindex(c.index).ffill()).dropna()
            if len(t) >= 2:
                out[k] = {"last": float(t.iloc[-1]), "chg1d": pct(c.iloc[-1], c.iloc[-2]), "usd": float(c.iloc[-1]),
                          "date": t.index[-1].strftime("%Y-%m-%d")}
        print("Döviz/emtia/kripto: " + ", ".join(f"{k} {v['last']:.2f}" for k, v in out.items()), flush=True)
        return out
    except Exception as e:
        print(f"  Döviz/emtia alınamadı ({e}).", flush=True)
        return {"TRY": {"last": 1.0, "chg1d": 0.0}}
