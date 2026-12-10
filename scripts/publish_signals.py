"""Sinyallerin yayını: stratejileri çalıştırır, geriye dönük test önbelleği, işlem arşivi ve yılın karnesiyle
data/signals.json ve data/trades.json dosyalarını yazar. fetch_data.py'nin bir adımı."""
from __future__ import annotations

import datetime as dt
import json
import time
from pathlib import Path

import pandas as pd

import breadth
import intraday
import robust
import signals
import yearcard
from output import clean
from prices import save_raw


ARCHIVE_COLS = ["k", "tf", "t", "idx", "d0", "d1", "e", "x", "pct", "r", "st", "re", "s0"]


def archive_rows(k: int, tf: str, R: dict) -> list[list]:
    """İşlem arşivi satırları: yalnızca sonuçlanan işlemler (history; açık işlemler sonuçlanınca arşive geçer). Sütunlar
    ARCHIVE_COLS sırasıyla; k strateji sırası, st çıkış nedeni, re yeniden giriş, s0 başlangıç stopu (kurulum çizimi için)."""
    fmt_ = signals.TIMEFRAMES[tf]["fmt"]
    return [[k, tf, x["sym"], x["tier"], x["d0"].strftime(fmt_), x["d1"].strftime(fmt_), round(float(x["e"]), 4), round(float(x["x"]), 4),
             round(float(x["pct"]), 4), round(float(x["r"]), 3), x["st"], 1 if x.get("re") else 0, round(float(x["s0"]), 4)]
            for x in R.get("history", [])]


TEST_CACHE = "sigtest.json"


def signal_code_hash() -> str:
    """Sinyal motoru ve strateji dosyalarının özeti: kod değişince önbellekteki test sonuçları geçersiz olur."""
    import hashlib
    h = hashlib.sha256()
    base = Path(__file__).resolve().parent
    for p in [base / "signals.py", *sorted((base / "strategies").glob("*.py"))]:
        h.update(p.name.encode()); h.update(p.read_bytes())
    return h.hexdigest()[:16]


def full_test_due(cache: dict | None, code: str, now: dt.datetime | None = None) -> bool:
    """Tam geriye dönük test gerekli mi: önbellek yok, kod değişti, bugün henüz yapılmadı ya da kapanıştan (TSİ 18:10)
    sonra henüz yapılmadı. Gün içindeki diğer güncellemelerde test istatistikleri önbellekten alınır."""
    now = (now or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone(dt.timedelta(hours=3)))
    if not cache or cache.get("code") != code or cache.get("day") != now.strftime("%Y-%m-%d"):
        return True
    after_close = now.hour > 18 or (now.hour == 18 and now.minute >= 10)
    return after_close and not cache.get("afterClose")


def _year_card(items, idx, pf, prices):
    """Bu yılın sinyal karnesi (anasayfa); hata sinyal dosyasını engellemesin."""
    try:
        last = idx.index[-1] if idx is not None and len(idx) else max(df.index[-1] for df in prices.values())
        return yearcard.card(items, idx, pf, pd.Timestamp(last).tz_localize(None) if pd.Timestamp(last).tzinfo else pd.Timestamp(last), prices)
    except Exception as e:  # noqa: BLE001
        print(f"  yıl karnesi hesaplanamadı ({e}).", flush=True)
        return None


def write_signals(out: Path, prices: dict[str, pd.DataFrame], stocks: list[dict], idx: pd.DataFrame | None = None, intraday_on: bool = True,
                  div_events: dict | None = None, cache_dir: Path | None = None, raw_dir: Path | None = None):
    """Tüm stratejiler (scripts/strategies/), desteklediği periyotlarda (günlük, 4 saatlik): açık sinyaller, hazırlanan
    kurulumlar, son sonuçlar ve geriye dönük test (data/signals.json)."""
    t0 = time.time()
    by = {s["t"]: s for s in stocks}
    tiers = {t: s.get("idx") for t, s in by.items()}
    strats = list(signals.REGISTRY.values())
    info = {"h4": None, "h4Req": None}
    # Temettü takvimi (temettü öncesi koşu stratejisi): geçmiş hak kullanımları + açıklanmış yaklaşan temettüler (net → brüt)
    from strategies import divrun
    ev = {t: list(v) for t, v in (div_events or {}).items()}
    for s in stocks:
        for u in s.get("divUpcoming") or []:
            if u.get("date") and u.get("net"):
                ev.setdefault(s["t"], []).append((pd.Timestamp(u["date"]), u["net"] / (1 - (s.get("divTax") or 0.0))))
    divrun.EVENTS = ev
    data = {"1D": prices}
    if intraday_on and any("4H" in st.TIMEFRAMES for st in strats):
        # 4 saatlik: yalnızca evrendeki ve son gün likidite filtresini geçen hisseler (diğerlerinde sinyal oluşmaz)
        liquid = [t for t, df in prices.items() if tiers.get(t) in ("30", "50", "100", "TÜM")
                  and float((df["Close"] * df["Volume"]).tail(20).mean()) >= signals.MIN_TURNOVER]
        info["h4Req"] = len(liquid)
        try:
            th = time.time()
            sink = {} if raw_dir else None
            h4 = intraday.load_h4(liquid, prices, log=lambda m: print(m, flush=True), raw=sink)
            save_raw(raw_dir, "saatlik", sink)
            print(f"  4 saatlik veri {time.time() - th:.0f} sn.", flush=True)
            info["h4"] = len(h4)
            if h4:
                data["4H"] = h4
        except Exception as e:  # noqa: BLE001 — 4 saatlik hata günlük sinyalleri engellemesin
            print(f"  4 saatlik veri alınamadı ({e}).", flush=True)
    # Tam test günde iki kez (günün ilk güncellemesi ve kapanış sonrası); diğer güncellemelerde hafif mod: açık sinyaller,
    # son sonuçlar, kurulumlar ve arşiv yine tam hesaplanır, yalnızca test istatistikleri ve hesap sonuçları önbellekten gelir.
    code = signal_code_hash()
    cpath = cache_dir / TEST_CACHE if cache_dir else None
    cache = None
    if cpath and cpath.exists():
        try:
            cache = json.loads(cpath.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            cache = None
    full = full_test_due(cache, code)
    cached = (cache or {}).get("tests", {}) if not full else {}
    # Piyasa kademesi (uzun vadeli genişlik) ve sağlamlık ölçüleri: sonuçlanan işlemlerden, her güncellemede (hafif modda da)
    try:
        brd_s = breadth.series(prices, tiers)
        lvl_of = robust.level_lookup(brd_s["a200"])
    except Exception as e:  # noqa: BLE001
        print(f"  piyasa kademesi hesaplanamadı ({e}).", flush=True)
        brd_s, lvl_of = None, (lambda d: None)
    all_hist, year_items, year_pf = [], [], None
    new_tests = {}
    info["fullTest"] = full
    metas, active, recent, cands = [], [], [], []
    arc_rows, arc_ids = [], []          # trade arşivi: her stratejinin varsayılan çıkışla bütün işlemleri (data/trades.json)
    for st in strats:
        runs = {}
        for tf in st.TIMEFRAMES:
            if tf not in data:
                continue
            try:
                key = f"{st.ID}:{tf}"
                if key in cached:
                    R = signals.run(data[tf], tiers, st, tf=tf, light=True)
                    R["stats"], R["accounts"] = cached[key]["stats"], cached[key]["accounts"]
                else:
                    R = signals.run(data[tf], tiers, st, tf=tf)
                runs[tf] = R
                new_tests[key] = {"stats": clean(R["stats"]), "accounts": clean(R["accounts"])}
            except Exception as e:  # noqa: BLE001 — bir stratejinin hatası diğerlerini engellemesin
                print(f"  {st.ID} ({tf}) çalıştırılamadı: {e}", flush=True)
        if not runs:
            continue
        m = signals.meta(st)
        m.update(tfs=list(runs), stats={k: R["stats"] for k, R in runs.items()}, accounts={k: R["accounts"] for k, R in runs.items()},
                 robust={k: robust.robustness([x["r"] for x in R["history"]], [x["y"] for x in R["history"]]) for k, R in runs.items()},
                 regime={k: robust.by_level(R["history"], lvl_of) for k, R in runs.items()})
        for tf, R in runs.items():
            all_hist += R["history"]
            year_items.append({"id": st.ID, "name": st.META["name"], "tf": tf, "risk": getattr(st, "ACCOUNT_RISK", signals.ACCOUNT["risk"]),
                               "history": R["history"], "active": R["active"]})
        metas.append(m)
        for R in runs.values():
            active += R["active"]; recent += R["recent"]; cands += R["candidates"]
        arc_ids.append({"id": st.ID, "name": st.META["name"], "v": st.DEFAULT_V, "tr": st.TRAIL[0]})
        for tf, R in runs.items():
            arc_rows += archive_rows(len(arc_ids) - 1, tf, R)
    # Portföy stratejileri (ör. göreli güç rotasyonu): kendi aylık simülasyonları
    for pid, ps in signals.PORTFOLIOS.items():
        try:
            pr = ps.run(prices, tiers, idx)
        except Exception as e:  # noqa: BLE001
            print(f"  {pid} çalıştırılamadı: {e}", flush=True)
            continue
        metas.append({"id": pid, "kind": "portfolio", **ps.META, "groupName": signals.GROUPS.get(ps.META["group"], ps.META["group"]),
                      "tfs": list(ps.TIMEFRAMES), "pf": pr})
        year_pf = year_pf or {"id": pid, "name": ps.META["name"], **pr}
        for h in pr["holdings"]:
            if h["t"] in by:
                by[h["t"]]["rot"] = {"k": pid, "n": ps.META["name"], "rank": h["rank"], "since": h["since"]}
    if cpath:
        now3 = dt.datetime.now(dt.timezone.utc).astimezone(dt.timezone(dt.timedelta(hours=3)))
        made = (cache or {}).get("made") if not full else now3.isoformat(timespec="minutes")
        after = (cache or {}).get("afterClose") if not full else (now3.hour > 18 or (now3.hour == 18 and now3.minute >= 10))
        try:
            cpath.parent.mkdir(parents=True, exist_ok=True)
            cpath.write_text(json.dumps({"code": code, "day": now3.strftime("%Y-%m-%d"), "afterClose": bool(after), "made": made,
                                         "tests": new_tests}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        except Exception as e:  # noqa: BLE001
            print(f"  test önbelleği yazılamadı ({e}).", flush=True)
        info["testMade"] = made
    names = {m["id"]: m["name"] for m in metas}
    active.sort(key=lambda a: (a["d"], a["t"]), reverse=True)
    recent.sort(key=lambda a: (a.get("xd") or a["d"], a["t"]), reverse=True)
    cands.sort(key=lambda a: (a["dist"], a["t"]))
    for a in active:
        s = by.get(a["t"])
        if s is None:
            continue
        a.update(tedbir=bool(s.get("tedbir")), fScore=s.get("fScore"), dsScore=s.get("dsScore"))
        s.setdefault("sig", []).append({"k": a["k"], "n": names.get(a["k"], a["k"]), "tf": a["tf"], "d": a["d"], "e": a["e"], "s": a["s"],
                                        "s0": a["s0"], "a": a["a"], "xl": a.get("xl"), "info": a.get("info"), "armed": a["armed"], "st": a["st"]})
    payload = {
        "version": 2,
        "updated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "groups": signals.GROUPS, "strategies": metas,
        "timeframes": {k: {"name": v["name"], "hold": v["hold"]} for k, v in signals.TIMEFRAMES.items() if k in data},
        "tierSets": list(signals.TIER_SETS), "defaultSet": signals.DEFAULT_SET,
        "account": signals.ACCOUNT, "bench": signals.bench(idx),
        "params": {"hold": signals.HOLD_MAX, "cost": signals.COST, "minTurnover": signals.MIN_TURNOVER},
        "active": active, "recent": recent, "candidates": cands,
        "testMade": info.get("testMade"),
        "year": _year_card(year_items, idx, year_pf, prices),
        "regime": {"now": robust.regime_now(brd_s), "levels": robust.levels_meta(), "stats": robust.by_level(all_hist, lvl_of)},
    }
    (out / "data" / "signals.json").write_text(json.dumps(clean(payload), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    arc_rows.sort(key=lambda r: (r[4], r[2]), reverse=True)
    archive = {"updated": payload["updated"], "strategies": arc_ids,
               "cols": ARCHIVE_COLS, "rows": arc_rows}
    (out / "data" / "trades.json").write_text(json.dumps(clean(archive), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    info["archive"] = len(arc_rows)
    desc = ", ".join(m["name"] + " " + "/".join(m["tfs"]) for m in metas)
    info.update(strategies=len(metas), active=len(active))
    print(f"Sinyaller ({desc}): {len(active)} açık, {len(cands)} hazırlanan, "
          f"son 60 günde {len(recent)} sonuçlanmış ({time.time() - t0:.0f} sn; "
          f"{'tam test' if full else 'hafif mod, test sonuçları ' + str(info.get('testMade')) + ' tarihli tam testten'}).", flush=True)
    return info
