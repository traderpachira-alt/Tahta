"""Çıktı: özet dosyasının temizlenmesi/küçültülmesi, hisse fiyat dosyaları, veri sağlığı ve kararlı para geçmişi.
fetch_data.py'nin bir adımı."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

import isyatirim
from stock_metrics import avg_price_yields


def write_stable_history(out_dir: Path):
    """Portföyde USDT/USDC ile yapılan kripto işlemlerinin TL karşılığı için son 2 yılın günlük kuru (TL / 1 USDT, USDC)."""
    import yfinance as yf

    try:
        d = yf.download(["USDT-USD", "USDC-USD", "USDTRY=X"], period="2y", interval="1d", auto_adjust=False,
                        group_by="ticker", progress=False, threads=True)
        usd = d["USDTRY=X"]["Close"].dropna()
        out = {}
        for k in ("USDT", "USDC"):
            c = d[f"{k}-USD"]["Close"].dropna()
            t = (c * usd.reindex(c.index).ffill()).dropna()
            out[k] = {"d": [i.strftime("%Y-%m-%d") for i in t.index], "c": [round(float(x), 4) for x in t]}
        (out_dir / "data" / "fx.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
        print(f"Stablecoin TL kur geçmişi: {len(out['USDT']['d'])} gün.", flush=True)
    except Exception as e:
        print(f"  Stablecoin kur geçmişi alınamadı ({e}).", flush=True)


def data_health(n_ok, n_all, index_date, measures_at, upcoming_at, n_div, is_summ, is_fin, ok, sig_info, brd, assets, sample, corp=None) -> list[dict]:
    """Veri sağlığı: her kaynağın bu çalışmadaki durumu (sitede veri rozetinde ve iş akışı özetinde gösterilir).
    ok: True (sorunsuz), False (sorun var), None (bilgi)."""
    if sample:
        return []
    newest = "{}/{}".format(*isyatirim.recent_periods()[0])
    have_fin = sum(1 for t in ok if newest in ((is_fin.get(t) or {}).get("periods") or {}))
    h = [
        {"k": "prices", "n": "Fiyatlar (Yahoo)", "ok": n_ok >= 0.95 * n_all, "note": f"{n_ok}/{n_all} hisse"},
        {"k": "corp", "n": "Bedelsiz / bölünme düzeltmesi", "ok": None,
         "note": (f"{corp['n_events']} olay, {corp['n_stocks']} hissede fiyatlar geriye doğru düzeltildi"
                  + (f"; şüpheli veri (düzeltilmedi): {', '.join(sorted(corp['suspicious']))}" if corp["suspicious"] else "")) if corp else "uygulanmadı"},
        {"k": "h4", "n": "4 saatlik mumlar", "ok": bool(sig_info and sig_info.get("h4") and sig_info["h4"] >= 0.8 * (sig_info.get("h4Req") or 1)),
         "note": f"{sig_info.get('h4')}/{sig_info.get('h4Req')} hisse" if sig_info and sig_info.get("h4Req") else "alınamadı"},
        {"k": "signals", "n": "Sinyaller", "ok": bool(sig_info), "note": f"{sig_info['strategies']} strateji, {sig_info['active']} açık sinyal" if sig_info else "üretilemedi"},
        {"k": "index", "n": "Endeks üyelikleri (Borsa İstanbul)", "ok": None, "note": f"liste tarihi {index_date}" if index_date else "yedek liste"},
        {"k": "tedbir", "n": "Tedbirler", "ok": bool(measures_at), "note": measures_at or "alınamadı"},
        {"k": "divcal", "n": "Temettü takvimi (temettuhisseleri)", "ok": bool(upcoming_at), "note": upcoming_at or "alınamadı"},
        {"k": "divhist", "n": "Temettü geçmişi", "ok": n_div >= 0.8 * len(ok), "note": f"{n_div}/{len(ok)} hisse önbellekte"},
        {"k": "isy", "n": "Temel oranlar (İş Yatırım)", "ok": len(is_summ) >= 100, "note": f"{len(is_summ)} hisse"},
        {"k": "fin", "n": "Mali tablolar", "ok": None, "note": f"{newest} dönemi {have_fin}/{len(ok)} şirkette"},
        {"k": "breadth", "n": "Piyasa Nabzı", "ok": bool(brd), "note": f"{brd['pulse']['score']}/100" if brd and brd.get("pulse") else "hesaplanamadı"},
        {"k": "fx", "n": "Döviz, altın, kripto", "ok": len(assets) >= 8, "note": f"{len(assets)} varlık"},
    ]
    # GitHub iş akışı özetine de yaz (Actions sayfasında görünür)
    import os
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        mark = {True: "✅", False: "⚠️", None: "ℹ️"}
        with open(path, "a", encoding="utf-8") as f:
            f.write("### Veri sağlığı\n\n| | Kaynak | Durum |\n|---|---|---|\n")
            f.writelines(f"| {mark[x['ok']]} | {x['n']} | {x['note']} |\n" for x in h)
    bad = [x["n"] for x in h if x["ok"] is False]
    print("Veri sağlığı: " + ("sorun yok." if not bad else "sorunlu → " + ", ".join(bad)), flush=True)
    return h


# ----------------------------------------------------------------------------
# Çıktı
# ----------------------------------------------------------------------------
# Açılışta indirilen özeti küçültmek için hisse kayıtlarından boş (None) değerler ve sitede kullanılmayan alanlar atılır;
# site eksik alanı boş sayar (x == null). Arşivdeki günlük özet (archive.OZET_COLS) bu alanları kullanmaz.
SUMMARY_UNUSED = ("netDebt", "stochD")


def slim_summary(summary):
    summary["stocks"] = [{k: v for k, v in s.items() if v is not None and k not in SUMMARY_UNUSED} for s in summary["stocks"]]
    return summary


def clean(x):
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items() if not k.startswith("_")}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        x = float(x)
        if not math.isfinite(x):
            return None
        if abs(x) >= 1e6:
            return round(x)
        # ekranda gösterilenden fazla hassasiyet yok: < 1 → 4 ondalık (oranlar, %0,01), 1–100 → 3, üstü → 2 (fiyat kuruşu)
        return round(x, 4 if abs(x) < 1 else 3 if abs(x) < 100 else 2)
    return x



def write_hist(path: Path, df: pd.DataFrame, sr: dict | None = None):
    def r(a):
        return [round(float(x), 2 if abs(x) >= 1 else 4) for x in a]

    div = df["Dividends"] if "Dividends" in df.columns else pd.Series(dtype=float)
    div = div[div > 0]
    # O günkü verim: temettü düşülmeden önceki fiyata (bir önceki işlem gününün kapanışına) göre
    full_close = df["Close"].shift(1)
    avg_y = avg_price_yields(df)
    cut = df.index[-1] - pd.DateOffset(years=2)
    # İşlem arşivindeki kurulum çizimi için 2 yıldan eski mumlar ayrı dosyada (yalnızca arşivde eski bir işleme gelince yüklenir)
    old = df[(df.index < cut) & (df.index >= df.index[-1] - pd.DateOffset(years=4, months=4))]
    xdir = path.parent.parent / "histx"
    xdir.mkdir(parents=True, exist_ok=True)
    if len(old):
        (xdir / path.name).write_text(json.dumps({"d": [d.strftime("%Y-%m-%d") for d in old.index], "o": r(old["Open"]), "h": r(old["High"]),
                                                  "l": r(old["Low"]), "c": r(old["Close"])}, separators=(",", ":")), encoding="utf-8")
    df = df[df.index >= cut]  # grafik için son 2 yıl yeterli
    payload = {
        # [tarih, hisse başı TL, o günkü kapanışa göre verim, dönem ortalama fiyatına göre verim]
        "div": [[d.strftime("%Y-%m-%d"), round(float(x), 4), round(float(x) / float(full_close[d]), 5) if pd.notna(full_close.get(d)) else None,
                 round(float(avg_y[d]), 5) if pd.notna(avg_y.get(d)) else None]
                for d, x in div.items()],
        "d": [d.strftime("%Y-%m-%d") for d in df.index],
        "o": r(df["Open"]), "h": r(df["High"]), "l": r(df["Low"]), "c": r(df["Close"]),
        "v": [int(x) for x in df["Volume"].fillna(0)],
    }
    if sr and (sr["sup"] or sr["res"]):
        payload["sr"] = clean(sr)
    path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
