"""Kalıcı veri arşivi (depoda ayrı `veri` dalı; iş akışı her başarılı veri güncellemesinden sonra çalıştırır).

1. Sinyal kaydı (sinyal/kayit.json): her sinyal ilk yayımlandığı anki hâliyle (giriş, stop, yayın zamanı) bir kez yazılır,
   sonuçlandığında çıkış bilgisi eklenir; sonradan değişmez. Böylece geriye dönük testten bağımsız, gerçek bir canlı sicil
   oluşur. Arşiv başladıktan sonra ilk kez sonuçlanmış hâlde görülenler "sonradan" işaretlidir.
2. Mali tablo yedeği (mali/donemler.json.gz): İş Yatırım önbelleğindeki çeyreklik kalemler; eski dönemler silinmez, birikir.
3. Günlük anlık görüntüler (kapanıştan sonra, piyasa tarihine göre; aynı gün tekrar çalışırsa üzerine yazılır):
   ozet/YYYY/GG.json.gz   — hisse başına fiyat, değerleme ve gösterge özeti, piyasa göstergeleri
   sinyal/gunluk/YYYY/GG.json.gz — o gün yayımlanan açık sinyaller ve hazırlanan kurulumlar
Dosyalar sabit sıralı ve sıkıştırma zamanı sıfır yazılır: içerik değişmediyse git değişiklik görmez.
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import json
from pathlib import Path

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


def run(site: Path, cache: Path, out: Path, now: dt.datetime | None = None) -> list[str]:
    now = now or dt.datetime.now(dt.timezone.utc)
    done = []
    D = _read_json(site / "data" / "summary.json", None)
    S = _read_json(site / "data" / "signals.json", None)
    out.mkdir(parents=True, exist_ok=True)
    if not (out / "README.md").exists():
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
    a = ap.parse_args()
    print("Arşiv: " + (", ".join(run(Path(a.site), Path(a.cache), Path(a.out))) or "yazılacak bir şey yok"), flush=True)
