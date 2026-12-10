#!/usr/bin/env python3
"""BIST verisini çekip statik site için JSON dosyaları üretir (ana akış; adımlar ayrı dosyalarda:
sources.py, prices.py, stock_metrics.py, publish_signals.py, output.py).

Fiyatlar Yahoo Finance'ten, mali tablolar İş Yatırım'dan, endeks listesi Borsa İstanbul'dan gelir.

Çıktı:
  <out>/data/summary.json      her hisse için özet (getiriler, teknik göstergeler, temel oranlar)
  <out>/data/signals.json      morning star kurulumu: kurallar, geriye dönük test, açık ve son sinyaller
  <out>/data/hist/<KOD>.json   2 yıllık günlük OHLCV (grafik için)

Kullanım:
  python scripts/fetch_data.py --out site             # gerçek veri
  python scripts/fetch_data.py --out site --sample    # internetsiz deneme için ÖRNEK veri
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
from pathlib import Path

import pandas as pd

import breadth
import corpact
import dcf
import isyatirim
import scores
import temettu
import valuation

# Adımlar (testler ve araştırma betikleri bu adları fetch_data üzerinden de kullanır)
from sources import fetch_assets, fetch_upcoming_dividends, INDEX, load_markets, load_measures, load_universe, TIERS  # noqa: F401
from prices import download_prices, lagging, make_sample, refresh_lagging, save_raw, StaleData  # noqa: F401
from stock_metrics import div_metrics, metrics, quality_scores, sr_metrics  # noqa: F401
from output import clean, data_health, slim_summary, SUMMARY_UNUSED, write_hist, write_stable_history  # noqa: F401
from publish_signals import ARCHIVE_COLS, archive_rows, full_test_due, write_signals  # noqa: F401


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="site", help="çıktı klasörü (varsayılan: site)")
    ap.add_argument("--cache-dir", default=".cache", help="önbellek klasörü (mali tablolar, endeks listesi)")
    ap.add_argument("--fund-max-age-days", type=float, default=3, help="mali tablolar kaç günde bir yenilensin")
    ap.add_argument("--fund-max-per-run", type=int, default=200, help="bir çalışmada mali tablolar için en fazla istek (tam çekim 3, yeni bilanço kontrolü 1 istek)")
    ap.add_argument("--no-fundamentals", action="store_true")
    ap.add_argument("--no-intraday", action="store_true", help="4 saatlik sinyalleri atla (saatlik veri indirilmez)")
    ap.add_argument("--div-max-per-run", type=int, default=120, help="bir çalışmada en fazla kaç hissenin temettü geçmişi (temettuhisseleri) çekilsin")
    ap.add_argument("--sample", action="store_true", help="internetsiz deneme için ÖRNEK veri üret")
    ap.add_argument("--limit", type=int, default=0, help="yalnızca ilk N hisse (deneme için)")
    ap.add_argument("--raw-dir", default=None, help="indirilen ham günlük/saatlik fiyatları bu klasöre yaz (kalıcı arşiv için)")
    args = ap.parse_args()
    raw_dir = Path(args.raw_dir) if args.raw_dir and not args.sample else None

    cache_dir = Path(args.cache_dir)
    tickers, tier, bist_names, index_date = load_universe(cache_dir)
    markets = load_markets(cache_dir)
    measures, measures_at = load_measures(cache_dir)
    upcoming, upcoming_at = ({}, None) if args.sample else fetch_upcoming_dividends(cache_dir)
    # Yakın İzleme Pazarı hisseleri endekslerde yer almaz; riskleri görünsün diye taramaya eklenir.
    yip = sorted(c for c, m in markets.items() if m == "YİP" and c not in tier)
    tickers = tickers + yip
    if args.limit:
        tickers = tickers[: args.limit]
    out = Path(args.out)
    hist_dir = out / "data" / "hist"
    hist_dir.mkdir(parents=True, exist_ok=True)
    fin_dir = out / "data" / "fin"
    fin_dir.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    is_summ, is_fin, sample_funds = {}, {}, {}
    corp = None
    if args.sample:
        prices, sample_funds = make_sample(tickers + [INDEX])
    else:
        print(f"{len(tickers)} hisse + {INDEX} fiyatları indiriliyor…", flush=True)
        prices = download_prices(tickers + [INDEX])
        save_raw(raw_dir, "gunluk", prices)   # düzeltmeden önce, Yahoo'dan geldiği hâliyle
        # Yahoo'nun fiyatlara yansıtmadığı bedelsiz / bölünme / birleşme: açılış önceki kapanıştan %11'den fazla farklıysa
        # (BIST sınırı %10) önceki fiyatlar geriye doğru düzeltilir (scripts/corpact.py)
        corp = corpact.adjust_all(prices)
        print(f"Kurumsal işlem düzeltmesi: {corp['n_events']} olay, {corp['n_stocks']} hisse"
              + (f" · şüpheli veri {len(corp['suspicious'])} hisse ({', '.join(sorted(corp['suspicious']))})" if corp["suspicious"] else "")
              + (f" · piyasa geneli gün (düzeltilmedi): {', '.join(corp['wide'])}" if corp["wide"] else ""), flush=True)

    ok = [t for t in tickers if t in prices]
    failed = [t for t in tickers if t not in prices]
    print(f"Fiyat: {len(ok)}/{len(tickers)} hisse alındı.", flush=True)
    if len(ok) < max(1, len(tickers) // 2):
        print("HATA: hisselerin yarısından azı alınabildi; eski yayın korunması için durduruluyor.", file=sys.stderr)
        sys.exit(1)

    if not args.sample and not args.no_fundamentals:
        rank = {label: i for i, (_, label) in enumerate(TIERS)}
        by_priority = sorted(ok, key=lambda t: rank.get(tier.get(t), 9))  # BIST 30 → 50 → 100 → TÜM
        is_summ, is_fin = isyatirim.load(by_priority, cache_dir / "isyatirim.json", args.fund_max_age_days,
                                         args.fund_max_per_run, log=lambda s: print(s, flush=True))

    # Temettü geçmişi: temettuhisseleri.com hisse sayfaları (ana kaynak) ile Yahoo karşılaştırılıp düzeltilir
    site_div = {}
    if not args.sample:
        try:
            recent = {k: [x["date"] for x in v if x["date"]] for k, v in upcoming.items()}
            site_div = temettu.load(ok, cache_dir / "temettuhisseleri.json", recent, max_per_run=args.div_max_per_run,
                                    log=lambda s: print(s, flush=True))
        except Exception as e:  # noqa: BLE001 — kaynak çökerse Yahoo ile devam
            print(f"  temettuhisseleri alınamadı ({e}); temettüler yalnızca Yahoo'dan.", flush=True)
    div_notes, div_fix = [], {"fixed": 0, "added": 0, "site": 0}

    idx = prices.get(INDEX)
    # Piyasa temettü verimi (günlük, ödeyenlerin medyanı): verim bandını piyasa genelindeki seviye değişiminden arındırmak için
    mkt_yield = scores.market_yield({t: prices[t] for t in ok})
    mk = None
    if not args.sample:
        try:
            mk = dcf.market_inputs()
            print(f"DCF: ABD 10Y %{mk['rf'] * 100:.2f}, USD/TRY {float(mk['fx'].iloc[-1]):.2f}." if mk else "DCF: piyasa verisi alınamadı.", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"  DCF piyasa verisi alınamadı ({e}).", flush=True)
    stocks, div_events = [], {}
    for t in ok:
        df = prices[t]
        name = (is_summ.get(t) or {}).get("name") or bist_names.get(t) or ""
        gyo = t.endswith(("GY", "GYO")) or "GAYRİMENKUL YATIRIM" in name.upper() or "YATIRIM ORTAKLI" in name.upper()
        if site_div.get(t):
            new, st = temettu.merge(df, site_div[t], exempt_hint=gyo)
            df = df.assign(Dividends=new)
            div_fix["site"] += 1
            div_fix["fixed"] += st["fixed"]
            div_fix["added"] += st["added"]
            div_notes += [f"{t} {n}" for n in st["notes"]]
        dv = df["Dividends"] if "Dividends" in df.columns else pd.Series(dtype=float)
        div_events[t] = [(d.tz_localize(None) if d.tzinfo else d, float(x)) for d, x in dv[dv > 0].items()]
        m = metrics(df, idx)
        m.update(div_metrics(df))
        m["divTax"] = 0.0 if gyo else 0.15  # portföyde net temettü tahmini için stopaj (GYO/YO muaf)
        m.update(sr_metrics(df))
        # Destek/direnç bölgeleri yalnızca hisse sayfasında kullanılır: özet yerine hissenin fiyat dosyasına yazılır
        # (açılıştaki summary.json'u küçültmek için); özette yalnızca bölge sayısı kalır (sekmenin görünürlüğü için)
        sr = {"sup": m.pop("srSup"), "res": m.pop("srRes")}
        m["srN"] = len(sr["sup"]) + len(sr["res"])
        write_hist(hist_dir / f"{t}.json", df, sr)
        up = upcoming.get(t)
        if up:
            first = up[0]
            m.update({"divUpcoming": up, "nextDivDate": first["date"], "nextDivNet": first["net"],
                      "nextDivYield": first["net"] / m["last"] if first["net"] and m["last"] else None})
        if args.sample:
            f = sample_funds[t]
        else:
            s = is_summ.get(t) or {}
            f = {"name": s.get("name") or bist_names.get(t), "sector": s.get("sector"),
                 "freeFloat": s.get("freeFloat"), **isyatirim.ratios(m["last"], s, is_fin.get(t))}
        m.update(quality_scores(t, df, m, f, None if args.sample else is_fin.get(t), fin_dir, mkt_yield, mk))
        stocks.append({"t": t, "idx": tier.get(t), "mkt": markets.get(t), "tedbir": measures.get(t), **f, **m})
    print(f"Temettü: {div_fix['site']} hissede temettuhisseleri ile karşılaştırıldı; {div_fix['fixed']} kayıt düzeltildi, "
          f"{div_fix['added']} eksik kayıt eklendi.", flush=True)
    for n in div_notes[:40]:
        print("  " + n, flush=True)
    # Değerleme: finansal şirketlerde gerekçeli PD/DD ve değerleme skoru (sektör içi karşılaştırma gerektirdiği için en sonda)
    try:
        valuation.justified_pb(stocks)
        valuation.val_scores(stocks)
    except Exception as e:  # noqa: BLE001
        print(f"  Değerleme skoru hesaplanamadı ({e}).", flush=True)
    index_summary = None
    if idx is not None:
        write_hist(hist_dir / f"{INDEX}.json", idx)
        index_summary = {"t": INDEX, "name": "BIST 100", **metrics(idx, None)}

    # Sinyaller: kurulumlar, geriye dönük test ve aktif sinyaller (data/signals.json); aktif sinyal hisse özetine de eklenir
    sig_info = None
    try:
        sig_info = write_signals(out, {t: prices[t] for t in ok}, stocks, prices.get(INDEX), intraday_on=not args.sample and not args.no_intraday,
                                 div_events=div_events, cache_dir=None if args.sample else cache_dir,
                                 raw_dir=raw_dir)
    except Exception as e:  # noqa: BLE001 — sinyal hatası yayını durdurmasın
        print(f"  Sinyaller üretilemedi ({e}).", flush=True)

    try:
        brd = breadth.compute({t: prices[t] for t in ok}, tier, idx)
        if brd:
            print(f"Piyasa genişliği: SMA50 üstü %{brd['a50'] * 100:.0f}, SMA200 üstü %{brd['a200'] * 100:.0f} · {brd['head']}", flush=True)
    except Exception as e:  # noqa: BLE001
        brd = None
        print(f"  Piyasa genişliği hesaplanamadı ({e}).", flush=True)
    assets = {"TRY": {"last": 1.0, "chg1d": 0.0}} if args.sample else fetch_assets()
    health = data_health(len(ok), len(tickers), index_date, measures_at, upcoming_at, len(site_div), is_summ, is_fin, ok,
                         sig_info, brd, assets, args.sample, corp)
    summary = {
        "updated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "lastDate": max(s["date"] for s in stocks),
        "indexDate": index_date,
        "divYear": int(max(s["date"] for s in stocks)[:4]),
        "tedbirAt": measures_at,
        "divUpAt": upcoming_at,
        # Piyasa son 12 ay temettü verimi (medyan) ve son 4 yıldaki yüzdelik dilimi
        "mktYield": round(float(mkt_yield.iloc[-1]), 5) if mkt_yield is not None else None,
        "mktYieldPct": round(float((mkt_yield < mkt_yield.iloc[-1]).mean()), 4) if mkt_yield is not None else None,
        "assets": assets,
        "health": health,
        "sample": bool(args.sample),
        "source": "ÖRNEK VERİ" if args.sample else "Fiyat: Yahoo Finance (gecikmeli) · Mali tablolar: İş Yatırım",
        "index": index_summary,
        "breadth": brd,
        "failed": failed,
        "stocks": stocks,
    }
    if not args.sample:
        write_stable_history(out)
    (out / "data" / "summary.json").write_text(
        json.dumps(slim_summary(clean(summary)), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Tamam: {out / 'data'} ({time.time() - t0:.0f} sn)", flush=True)


if __name__ == "__main__":
    main()
