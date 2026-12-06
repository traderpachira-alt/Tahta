"""Kalıcı veri arşivi (depoda ayrı `veri` dalı; iş akışı her başarılı veri güncellemesinden sonra çalıştırır).

1. Sinyal kaydı (sinyal/kayit.json): her sinyal ilk yayımlandığı anki hâliyle (giriş, stop, yayın zamanı) bir kez yazılır,
   sonuçlandığında çıkış bilgisi eklenir; sonradan değişmez. Böylece geriye dönük testten bağımsız, gerçek bir canlı sicil
   oluşur. Arşiv başladıktan sonra ilk kez sonuçlanmış hâlde görülenler "sonradan" işaretlidir.
2. Mali tablo yedeği (mali/donemler.json.gz): İş Yatırım önbelleğindeki çeyreklik kalemler; eski dönemler silinmez, birikir.
3. Günlük anlık görüntüler (kapanıştan sonra, piyasa tarihine göre; aynı gün tekrar çalışırsa üzerine yazılır):
   ozet/YYYY/GG.json.gz   — hisse başına fiyat, değerleme ve gösterge özeti, piyasa göstergeleri
   sinyal/gunluk/YYYY/GG.json.gz — o gün yayımlanan açık sinyaller ve hazırlanan kurulumlar
4. Fiyat geçmişi (fiyat/): Yahoo'dan indirildiği hâliyle (kurumsal işlem düzeltmesinden önce) günlük ve saatlik çubuklar.
   Yahoo günlükte yalnızca son 5 yılı, saatlikte son 730 günü verdiği için eski veri kaynakta kaybolur; burada birikir.
   Biten aylar tek dosya (YYYY/YYYY-AA.csv.gz) ve bir kez yazılır, sonra değişmez; içinde bulunulan ayın günleri ayrı
   dosyalardır (YYYY/YYYY-AA/YYYY-AA-GG.csv.gz), ay bitince aylık dosyada birleştirilir. Bir kerelik başlangıç dolumu:
   günlük veri 2010'dan itibaren.
5. Önbellek yedeği (onbellek/): temettü geçmişi. İş akışının önbelleği silinirse (7 gün kullanılmazsa GitHub siler) mali
   tablolar ve temettü geçmişi arşivden geri yüklenir (--restore), kaynaklardan baştan çekilmeleri beklenmez.
Dosyalar sabit sıralı ve sıkıştırma zamanı sıfır yazılır: içerik değişmediyse git değişiklik görmez.
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import json
import shutil
import time
from pathlib import Path

import pandas as pd

TSI = dt.timezone(dt.timedelta(hours=3))
CLOSE_DONE = (18, 10)       # bu saatten sonra günün kapanışı kesinleşmiş sayılır
OZET_COLS = ["t", "idx", "sector", "last", "chg1d", "turnover", "mcap", "pe", "pb", "evEbitda", "roe", "netMargin", "revGrowthUsd",
             "epsGrowthUsd", "valScore", "valSec", "valHist", "valCf", "peP", "pbP", "evEbitdaP", "pbFairRatio", "dcfImpliedG", "fScore",
             "dsScore", "ttmYield", "divYield", "rsi", "trend", "stTrend", "vsSma50", "vsSma200", "distHi52", "volRatio"]
README = """# Tahta veri arşivi

Bu dal yalnızca veri içerir; iş akışı (`.github/workflows/update.yml`, `scripts/archive.py`) her başarılı veri güncellemesinden
sonra yazar. Elle düzenlemeyin.

- `sinyal/kayit.json` — canlı sinyal sicili: her sinyal ilk yayımlandığı hâliyle (`ilk` = yayın zamanı), sonuçlanınca `cikis`.
  Anahtar `strateji|periyot|hisse|sinyal tarihi`. `sonradan: true` = arşiv ilk kez gördüğünde zaten sonuçlanmıştı.
- `sinyal/gunluk/YYYY/YYYY-MM-DD.json.gz` — günün kapanışından sonra açık sinyaller ve hazırlanan kurulumlar.
- `ozet/YYYY/YYYY-MM-DD.json.gz` — günün kapanışından sonra hisse özeti (`cols` + `rows`) ve piyasa göstergeleri.
- `mali/donemler.json.gz` — İş Yatırım çeyreklik mali tablo kalemleri; eski dönemler birikir (kaynak yalnızca son 12 çeyreği verir).
- `fiyat/gunluk/` — günlük fiyatlar (`t,d,o,h,l,c,v,div,split`), Yahoo'dan indirildiği hâliyle: fiyatlar bölünmelere göre
  düzeltilmiş, temettüye göre düzeltilmemiş; Tahta'nın %11 kuralıyla yaptığı bedelsiz düzeltmesi uygulanmamış. 2010'dan beri.
- `fiyat/saatlik/` — saatlik çubuklar (`t,z,o,h,l,c,v`; `z` = TSİ saat, çubuğun başlangıcı), 4 saatlik sinyallerdeki likit
  hisseler, düzeltilmemiş. Yahoo yalnızca son 730 günü verir; öncesi yalnızca burada kalır.
  Her iki klasörde: biten ay `YYYY/YYYY-AA.csv.gz` (bir kez yazılır, değişmez), içinde bulunulan ayın günleri
  `YYYY/YYYY-AA/YYYY-AA-GG.csv.gz`. Okumak için `scripts/archive.py` içindeki `load_prices`.
  Not: biten aylar yazıldıkları hâliyle kalır; sonradan bir bölünme olursa Yahoo eski fiyatları geriye doğru düzeltir ama
  arşivdeki eski aylar düzeltilmez (`split` sütunu olayı gösterir).
- `onbellek/temettuhisseleri.json.gz` — temettü geçmişi (hisse → [tarih, net]); önbellek silinirse buradan geri yüklenir.
"""


def _read_json(p: Path, default):
    try:
        if p.suffix == ".gz":
            return json.loads(gzip.decompress(p.read_bytes()).decode("utf-8"))
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write(p: Path, obj, gz: bool = False) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), indent=None if gz else 0).encode("utf-8")
    p.write_bytes(gzip.compress(data, mtime=0) if gz else data)


def _strip(a: dict) -> dict:
    return {k: v for k, v in a.items() if k not in ("bars",)}


def signal_log(log: dict, S: dict) -> dict:
    """Sinyal kaydını güncelle: yeni açık sinyalleri ekle, sonuçlananların çıkışını bir kez yaz."""
    sig = log.setdefault("sinyaller", {})
    at = S.get("updated")
    key = lambda a: f"{a['k']}|{a.get('tf') or '1D'}|{a['t']}|{a['d']}"  # noqa: E731
    for a in S.get("active", []):
        k = key(a)
        if k not in sig:
            sig[k] = {"k": a["k"], "tf": a.get("tf") or "1D", "t": a["t"], "d": a["d"], "idx": a.get("idx"), "e": a.get("e"),
                      "s0": a.get("s0"), "info": a.get("info"), "ilk": at}
    for a in S.get("recent", []):
        if not a.get("xd"):
            continue
        k = key(a)
        if k not in sig:
            sig[k] = {"k": a["k"], "tf": a.get("tf") or "1D", "t": a["t"], "d": a["d"], "idx": a.get("idx"), "e": a.get("e"),
                      "s0": a.get("s0"), "ilk": at, "sonradan": True}
        if "cikis" not in sig[k]:
            sig[k]["cikis"] = {"d": a["xd"], "x": a.get("x"), "r": a.get("r"), "st": a.get("st"), "kayit": at}
    log["guncelleme"] = at
    return log


def merge_fin(old: dict, cache: dict) -> dict:
    """{kod: {"group", "periods": {dönem: kalemler}}}: yeni değerler eskilerin üzerine, eski dönemler korunur."""
    out = {k: {"group": v.get("group"), "periods": dict(v.get("periods") or {})} for k, v in (old or {}).items()}
    for code, e in (cache.get("fin") or {}).items():
        if not e.get("periods"):
            continue
        cur = out.setdefault(code, {"group": e.get("group"), "periods": {}})
        cur["group"] = e.get("group") or cur.get("group")
        cur["periods"].update(e["periods"])
    return out


def snapshot_due(last_date: str, now: dt.datetime) -> bool:
    """Günlük anlık görüntü: piyasa günü bittiyse (kapanıştan sonra ya da sonraki günlerde) yazılır."""
    n = now.astimezone(TSI)
    return last_date < n.strftime("%Y-%m-%d") or (n.hour, n.minute) >= CLOSE_DONE


# ---------------------------------------------------------------- fiyat geçmişi

DAILY_COLS = ["t", "d", "o", "h", "l", "c", "v", "div", "split"]
HOURLY_COLS = ["t", "z", "o", "h", "l", "c", "v"]
KIND = {"gunluk": ("d", DAILY_COLS), "saatlik": ("z", HOURLY_COLS)}
SEED_FROM = "2010-01-01"
SEED_MARK = "BASLANGIC.txt"


def _num(df: pd.DataFrame, col: str, nd: int):
    return pd.to_numeric(df[col], errors="coerce").round(nd).to_numpy() if col in df.columns else 0.0


def daily_rows(prices: dict[str, pd.DataFrame]) -> pd.DataFrame:
    parts = []
    for s, df in prices.items():
        if df is None or not len(df):
            continue
        idx = pd.DatetimeIndex(df.index)
        idx = idx.tz_localize(None) if idx.tz is not None else idx
        parts.append(pd.DataFrame({"t": s, "d": idx.strftime("%Y-%m-%d"), "o": _num(df, "Open", 4), "h": _num(df, "High", 4),
                                   "l": _num(df, "Low", 4), "c": _num(df, "Close", 4),
                                   "v": pd.to_numeric(df["Volume"], errors="coerce").fillna(0).round().astype("int64").to_numpy(),
                                   "div": _num(df, "Dividends", 6), "split": _num(df, "Stock Splits", 6)}))
    out = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=DAILY_COLS)
    return out.dropna(subset=["c"])


def hourly_rows(bars: dict[str, pd.DataFrame]) -> pd.DataFrame:
    parts = []
    for s, df in bars.items():
        if df is None or not len(df):
            continue
        idx = pd.DatetimeIndex(df.index)
        idx = idx.tz_convert("Europe/Istanbul") if idx.tz is not None else idx
        parts.append(pd.DataFrame({"t": s, "z": idx.strftime("%Y-%m-%d %H:%M"), "o": _num(df, "Open", 4), "h": _num(df, "High", 4),
                                   "l": _num(df, "Low", 4), "c": _num(df, "Close", 4),
                                   "v": pd.to_numeric(df["Volume"], errors="coerce").fillna(0).round().astype("int64").to_numpy()}))
    out = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=HOURLY_COLS)
    return out.dropna(subset=["c"])


def _csv(df: pd.DataFrame, cols: list[str]) -> bytes:
    d = df[cols].sort_values(cols[:2], kind="mergesort")
    return gzip.compress(d.to_csv(index=False, lineterminator="\n").encode("utf-8"), mtime=0)


def _read_csv(p: Path, cols: list[str]) -> pd.DataFrame:
    df = pd.read_csv(p, compression="gzip", dtype=str, keep_default_na=False)
    for c in cols[2:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def _merge(old: pd.DataFrame | None, new: pd.DataFrame, key: str) -> pd.DataFrame:
    """Aynı (hisse, zaman) satırında yeni veri geçerli; eskide olup yenide olmayan satırlar korunur."""
    if old is None or not len(old):
        return new
    return pd.concat([old, new], ignore_index=True).drop_duplicates(["t", key], keep="last")


def _put(p: Path, data: bytes) -> bool:
    if p.exists() and p.read_bytes() == data:
        return False
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return True


def write_prices(kind: str, rows: pd.DataFrame, out: Path, cutoff: str, month_now: str, skip_first_month: bool = True) -> dict:
    """rows: daily_rows / hourly_rows. cutoff: bu günden sonraki satırlar yazılmaz (kapanışı kesinleşmemiş gün).
    month_now'dan önceki aylar biter: aylık dosya yoksa yazılır (gün dosyalarıyla birleştirilerek), sonra gün dosyaları silinir.
    İçinde bulunulan ay: olmayan gün dosyaları yazılır, en son gün her çalışmada yenisiyle birleştirilir.
    skip_first_month: indirilen pencerenin ilk ayı yarımdır (5 yıl / 730 gün ay ortasında başlar), aylık dosya olarak yazılmaz."""
    key, cols = KIND[kind]
    base = out / "fiyat" / kind
    rows = rows[rows[key].str[:10] <= cutoff]
    month = rows[key].str[:7]
    if skip_first_month and len(rows):
        rows, month = rows[month > month.min()], month[month > month.min()]
    n_month = n_day = 0
    done = rows[month < month_now]
    by_m = dict(tuple(done.groupby(month[month < month_now])))
    months = set(by_m) | {p.name for p in base.glob("*/*") if p.is_dir() and p.name < month_now}
    for m in sorted(months):
        mp, ddir = base / m[:4] / f"{m}.csv.gz", base / m[:4] / m
        if not mp.exists():
            g = by_m.get(m, done.iloc[:0])
            old = pd.concat([_read_csv(p, cols) for p in sorted(ddir.glob("*.csv.gz"))], ignore_index=True) if ddir.exists() else None
            g = _merge(old, g, key)
            if len(g):
                n_month += _put(mp, _csv(g, cols))
        if ddir.exists() and mp.exists():
            shutil.rmtree(ddir)
    cur = rows[month == month_now]
    day = cur[key].str[:10]
    last = day.max() if len(cur) else None
    for d in sorted(set(day)):
        p = base / d[:4] / d[:7] / f"{d}.csv.gz"
        if p.exists() and d != last:
            continue
        g = _merge(_read_csv(p, cols) if p.exists() else None, cur[day == d], key)
        n_day += _put(p, _csv(g, cols))
    return {"months": n_month, "days": n_day}


def load_prices(out: Path, kind: str = "gunluk") -> dict[str, pd.DataFrame]:
    """Arşivden geri okuma: {hisse: DataFrame (Open, High, Low, Close, Volume[, Dividends, Stock Splits])}."""
    key, cols = KIND[kind]
    files = sorted((out / "fiyat" / kind).glob("*/*.csv.gz")) + sorted((out / "fiyat" / kind).glob("*/*/*.csv.gz"))
    if not files:
        return {}
    df = pd.concat([_read_csv(p, cols) for p in files], ignore_index=True).drop_duplicates(["t", key], keep="last")
    df[key] = pd.to_datetime(df[key])
    ren = {"o": "Open", "h": "High", "l": "Low", "c": "Close", "v": "Volume", "div": "Dividends", "split": "Stock Splits"}
    return {t: g.set_index(key).sort_index().drop(columns="t").rename(columns=ren) for t, g in df.groupby("t")}


def cutoff_day(now: dt.datetime) -> str:
    """Kapanışı kesinleşmiş son gün: kapanıştan sonra bugün, öncesinde dün."""
    n = now.astimezone(TSI)
    d = n.date() if (n.hour, n.minute) >= CLOSE_DONE else n.date() - dt.timedelta(days=1)
    return d.strftime("%Y-%m-%d")


def seed_daily(out: Path, raw: dict[str, pd.DataFrame], download, start: str = SEED_FROM) -> dict | None:
    """Bir kerelik: indirilen pencerenin (5 yıl) öncesindeki aylar start'tan itibaren. İşaret dosyası yazılınca bir daha çalışmaz;
    indirme başarısız olursa işaret yazılmaz, sonraki çalışma yeniden dener."""
    mark = out / "fiyat" / "gunluk" / SEED_MARK
    if mark.exists() or not raw:
        return None
    first = pd.Timestamp(daily_rows(raw)["d"].min())
    end = (pd.Timestamp(first.year, first.month, 1) + pd.offsets.MonthBegin(1)).strftime("%Y-%m-%d")   # pencerenin ilk (yarım) ayı dahil
    syms = sorted(raw)
    data = download(syms, start, end)
    if not data or len(data) < len(syms) // 2:
        return None
    rows = daily_rows(data)
    rows = rows[rows["d"] < end]
    res = write_prices("gunluk", rows, out, end, end[:7], skip_first_month=False)
    mark.write_text(f"Başlangıç dolumu: {start} – {end} (hariç), {len(data)} sembol.\n", encoding="utf-8")
    return res


def yahoo_daily(syms: list[str], start: str, end: str) -> dict[str, pd.DataFrame]:
    import yfinance as yf
    out = {}
    for i in range(0, len(syms), 100):
        part = syms[i:i + 100]
        for attempt in range(2):
            try:
                d = yf.download([s + ".IS" for s in part], start=start, end=end, interval="1d", auto_adjust=False, actions=True,
                                group_by="ticker", progress=False, threads=True)
                break
            except Exception as e:  # noqa: BLE001
                print(f"  başlangıç dolumu: indirme hatası ({e})", flush=True)
                d = None
                time.sleep(10)
        if d is None or not isinstance(d.columns, pd.MultiIndex):
            continue
        have = set(d.columns.get_level_values(0))
        for s in part:
            if s + ".IS" in have:
                sub = d[s + ".IS"].dropna(subset=["Close"])
                if len(sub):
                    out[s] = sub
    return out


# ---------------------------------------------------------------- önbellek yedeği

def backup_cache(cache: Path, out: Path) -> bool:
    c = _read_json(cache / "temettuhisseleri.json", None)
    if not c:
        return False
    _write(out / "onbellek" / "temettuhisseleri.json.gz", {s: v.get("rows") or [] for s, v in c.items()}, gz=True)
    return True


def restore_cache(arsiv: Path, cache: Path, now: float | None = None) -> list[str]:
    """İş akışı önbelleği yoksa (silinmiş ya da ilk çalışma) mali tablolar ve temettü geçmişi arşivden kurulur. Kayıtlar eski
    sayılır: kaynaklardan her zamanki sırayla, çalışma başına sınırla yenilenir; o zamana kadar arşivdeki veri kullanılır."""
    now = time.time() if now is None else now
    done = []
    cache.mkdir(parents=True, exist_ok=True)
    p = cache / "isyatirim.json"
    cur = _read_json(p, None) or {}
    don = _read_json(arsiv / "mali" / "donemler.json.gz", None)
    if not cur.get("fin") and don:
        import isyatirim
        keep = {f"{y}/{m}" for y, m in isyatirim.recent_periods()}
        cur["fin"] = {c: {"_ts": now, "_full": 0, "_chk": 0, "v": isyatirim.SCHEMA, "group": e.get("group"),
                          "periods": {k: v for k, v in (e.get("periods") or {}).items() if k in keep}}
                      for c, e in don.items()}
        p.write_text(json.dumps(cur, ensure_ascii=False), encoding="utf-8")
        done.append(f"mali tablolar ({len(cur['fin'])} şirket)")
    p = cache / "temettuhisseleri.json"
    tem = _read_json(arsiv / "onbellek" / "temettuhisseleri.json.gz", None)
    if not p.exists() and tem:
        p.write_text(json.dumps({s: {"_ts": 0, "rows": r} for s, r in tem.items()}, ensure_ascii=False, separators=(",", ":")),
                     encoding="utf-8")
        done.append(f"temettü geçmişi ({len(tem)} hisse)")
    return done


def prices_archive(raw: Path | None, out: Path, now: dt.datetime, download=None) -> list[str]:
    done = []
    if not raw:
        return done
    cut, mnow = cutoff_day(now), now.astimezone(TSI).strftime("%Y-%m")
    daily = pd.read_pickle(raw / "gunluk.pkl") if (raw / "gunluk.pkl").exists() else None
    if daily:
        r = write_prices("gunluk", daily_rows(daily), out, cut, mnow)
        done.append(f"günlük fiyat ({r['months']} ay, {r['days']} gün dosyası)")
        if download:
            s = seed_daily(out, daily, download)
            if s:
                done.append(f"günlük fiyat başlangıç dolumu ({s['months']} ay)")
    if (raw / "saatlik.pkl").exists():
        hourly = pd.read_pickle(raw / "saatlik.pkl")
        if hourly:
            r = write_prices("saatlik", hourly_rows(hourly), out, cut, mnow)
            done.append(f"saatlik fiyat ({r['months']} ay, {r['days']} gün dosyası)")
    return done


def run(site: Path, cache: Path, out: Path, now: dt.datetime | None = None, raw: Path | None = None, download=None) -> list[str]:
    now = now or dt.datetime.now(dt.timezone.utc)
    done = []
    D = _read_json(site / "data" / "summary.json", None)
    S = _read_json(site / "data" / "signals.json", None)
    out.mkdir(parents=True, exist_ok=True)
    (out / "README.md").write_text(README, encoding="utf-8")
    if S:
        p = out / "sinyal" / "kayit.json"
        _write(p, signal_log(_read_json(p, {"v": 1}), S))
        done.append("sinyal kaydı")
    c = _read_json(cache / "isyatirim.json", None)
    if c and c.get("fin"):
        p = out / "mali" / "donemler.json.gz"
        _write(p, merge_fin(_read_json(p, {}), c), gz=True)
        done.append("mali tablolar")
    if backup_cache(cache, out):
        done.append("temettü geçmişi")
    done += prices_archive(raw, out, now, download)
    if D and snapshot_due(D["lastDate"], now):
        day = D["lastDate"]
        rows = [[s.get(k) for k in OZET_COLS] for s in sorted(D["stocks"], key=lambda s: s["t"])]
        br = D.get("breadth") or {}
        _write(out / "ozet" / day[:4] / f"{day}.json.gz", {
            "tarih": day, "guncelleme": D.get("updated"), "endeks": D.get("index"), "cols": OZET_COLS, "rows": rows,
            "genislik": {k: br.get(k) for k in ("a50", "a200", "head")}, "nabiz": (br.get("pulse") or {}).get("score"),
            "kademe": ((S or {}).get("regime") or {}).get("now")}, gz=True)
        done.append(f"özet {day}")
        if S:
            _write(out / "sinyal" / "gunluk" / day[:4] / f"{day}.json.gz", {
                "tarih": day, "guncelleme": S.get("updated"), "acik": [_strip(a) for a in S.get("active", [])],
                "hazirlanan": [_strip(a) for a in S.get("candidates", [])], "kademe": (S.get("regime") or {}).get("now")}, gz=True)
            done.append(f"günlük sinyaller {day}")
    return done


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--site", default="site")
    ap.add_argument("--cache", default=".cache")
    ap.add_argument("--out", default="arsiv")
    ap.add_argument("--raw", default=None, help="fetch_data.py --raw-dir klasörü (indirilen ham fiyatlar)")
    ap.add_argument("--restore", action="store_true", help="yalnızca: eksik önbelleği arşivden kur")
    a = ap.parse_args()
    if a.restore:
        got = restore_cache(Path(a.out), Path(a.cache)) if Path(a.out).exists() else []
        print("Önbellek: " + (", ".join(got) + " arşivden kuruldu." if got else "eksik yok (arşivden bir şey alınmadı)."), flush=True)
    else:
        res = run(Path(a.site), Path(a.cache), Path(a.out), raw=Path(a.raw) if a.raw else None, download=yahoo_daily)
        print("Arşiv: " + (", ".join(res) or "yazılacak bir şey yok"), flush=True)
