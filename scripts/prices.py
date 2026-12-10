"""Fiyat indirme (Yahoo Finance), eksik son gün koruması ve internetsiz deneme için örnek veri. fetch_data.py'nin bir adımı."""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd

from sources import INDEX


SAMPLE_SECTORS = ["Bankacılık", "Elektrik Üretim", "Holding", "Perakende - Ticaret", "Demir, Çelik", "Savunma",
                  "Gıda", "Otomotiv", "Gayrimenkul Y.O.", "Havayolları ve Hizm."]


def save_raw(d: Path | None, name: str, data: dict | None) -> None:
    """İndirilen ham fiyatlar (kalıcı arşiv için, scripts/archive.py okur); d yoksa hiçbir şey yapılmaz."""
    if not d or not data:
        return
    try:
        d.mkdir(parents=True, exist_ok=True)
        pd.to_pickle(data, d / f"{name}.pkl")
    except Exception as e:  # noqa: BLE001 — arşiv yan iştir, yayını durdurmaz
        print(f"  ham fiyatlar kaydedilemedi ({e}).", flush=True)


def download_prices(symbols: list[str]) -> dict[str, pd.DataFrame]:
    import yfinance as yf

    out: dict[str, pd.DataFrame] = {}
    todo = list(symbols)
    for attempt in range(3):
        if not todo:
            break
        data = yf.download(
            [s + ".IS" for s in todo], period="5y", interval="1d", auto_adjust=False, actions=True,  # fiyatlar yalnızca bölünmelere göre düzeltilmiş (TradingView gibi)
            group_by="ticker", progress=False, threads=True,
        )
        have = set(data.columns.get_level_values(0)) if isinstance(data.columns, pd.MultiIndex) else set()
        for s in todo:
            if s + ".IS" not in have:
                continue
            sub = data[s + ".IS"]
            cols = [c for c in ["Open", "High", "Low", "Close", "Volume", "Dividends", "Stock Splits"] if c in sub.columns]
            df = sub[cols].dropna(subset=["Close"])
            if "Dividends" not in df.columns:
                df = df.assign(Dividends=0.0)
            df = df[~df.index.duplicated(keep="last")].sort_index()
            if len(df) >= 30:
                out[s] = df
        todo = [s for s in todo if s not in out]
        if todo and attempt < 2:
            print(f"  {len(todo)} sembol alınamadı, {20 * (attempt + 1)} sn sonra tekrar denenecek…", flush=True)
            time.sleep(20 * (attempt + 1))
    return refresh_lagging(out, _download_once)


def _download_once(symbols: list[str]) -> dict[str, pd.DataFrame]:
    """Tek deneme (geride kalan semboller için): download_prices ile aynı biçim."""
    import yfinance as yf
    data = yf.download([s + ".IS" for s in symbols], period="5y", interval="1d", auto_adjust=False, actions=True,
                       group_by="ticker", progress=False, threads=True)
    have = set(data.columns.get_level_values(0)) if isinstance(data.columns, pd.MultiIndex) else set()
    out = {}
    for s in symbols:
        if s + ".IS" not in have:
            continue
        sub = data[s + ".IS"]
        cols = [c for c in ["Open", "High", "Low", "Close", "Volume", "Dividends", "Stock Splits"] if c in sub.columns]
        df = sub[cols].dropna(subset=["Close"])
        if "Dividends" not in df.columns:
            df = df.assign(Dividends=0.0)
        df = df[~df.index.duplicated(keep="last")].sort_index()
        if len(df) >= 30:
            out[s] = df
    return out


LAG_MAX = 0.3   # hisselerin bu orandan fazlası endeksin son gününden geride kalırsa veri eksik sayılır


class StaleData(RuntimeError):
    """Yahoo hisselerin son gününü (endeks gelmişken) vermedi: yayınlanırsa site bir gün geriye gider."""


def lagging(prices: dict[str, pd.DataFrame], ref: str = INDEX) -> list[str]:
    """Son günü endeksin (yoksa en yeni) son gününden eski olan hisseler."""
    last = {s: df.index[-1].normalize() for s, df in prices.items() if len(df)}
    if not last:
        return []
    top = last.get(ref, max(last.values()))
    return [s for s, d in last.items() if s != ref and d < top]


def refresh_lagging(out: dict[str, pd.DataFrame], fetch, waits=(30, 60), sleep=time.sleep) -> dict[str, pd.DataFrame]:
    """Hisselerin çoğu endeksten geride kaldıysa (Yahoo son günü henüz vermediyse) geride kalanları tekrar indir; düzelmezse
    StaleData: güncelleme yayınlanmaz, sitede önceki (eksiksiz) veri kalır ve bir sonraki çalışma yeniden dener."""
    n = max(1, len([s for s in out if s != INDEX]))
    for w in waits:
        lag = lagging(out)
        if len(lag) <= LAG_MAX * n:
            return out
        print(f"  {len(lag)}/{n} hissede son gün eksik (endeks {out[INDEX].index[-1]:%Y-%m-%d} itibarıyla); {w} sn sonra tekrar indirilecek…" if INDEX in out
              else f"  {len(lag)}/{n} hissede son gün eksik; {w} sn sonra tekrar indirilecek…", flush=True)
        sleep(w)
        new = fetch(lag)
        for s, df in new.items():
            if df.index[-1] > out[s].index[-1]:
                out[s] = df
    lag = lagging(out)
    if len(lag) > LAG_MAX * n:
        raise StaleData(f"{len(lag)}/{n} hissede son gün yok (Yahoo henüz vermedi); eski veriyle yayın yapılmadı.")
    return out


def make_sample(symbols: list[str]):
    """İnternet olmadan arayüzü denemek için rastgele ÖRNEK veri (gerçek değildir)."""
    rng = np.random.default_rng(7)
    dates = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=1260)
    prices, funds = {}, {}
    for s in symbols:
        drift, vol = rng.normal(0.0008, 0.0008), rng.uniform(0.015, 0.035)
        c = rng.uniform(5, 400) * np.exp(np.cumsum(rng.normal(drift, vol, len(dates))))
        o = np.r_[c[0], c[:-1]] * (1 + rng.normal(0, vol / 3, len(dates)))
        h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, vol / 2, len(dates))))
        lo = np.minimum(o, c) * (1 - np.abs(rng.normal(0, vol / 2, len(dates))))
        v = rng.lognormal(16, 0.5, len(dates)) * (1 + 3 * (rng.random(len(dates)) > 0.97))
        dv = np.zeros(len(dates))
        if rng.random() < 0.6:  # örnek: yılda bir temettü
            for j in range(len(dates) - 1, 0, -252):
                dv[j] = c[j] * rng.uniform(0.01, 0.08)
        prices[s] = pd.DataFrame({"Open": o, "High": h, "Low": lo, "Close": c, "Volume": v, "Dividends": dv}, index=dates)
        maybe = lambda x: None if rng.random() < 0.1 else x  # noqa: E731
        funds[s] = {
            "name": f"{s} (örnek)", "sector": SAMPLE_SECTORS[rng.integers(len(SAMPLE_SECTORS))],
            "freeFloat": float(rng.uniform(0.1, 0.8)), "mcap": float(rng.lognormal(23.5, 1.2)),
            "pe": maybe(float(rng.uniform(2, 40))), "pb": maybe(float(rng.uniform(0.4, 8))),
            "evEbitda": maybe(float(rng.uniform(2, 25))), "netMargin": maybe(float(rng.uniform(-0.1, 0.35))),
            "opMargin": maybe(float(rng.uniform(-0.05, 0.4))), "roe": maybe(float(rng.uniform(-0.1, 0.6))),
            "de": maybe(float(rng.uniform(0, 2.5))), "revGrowth": maybe(float(rng.uniform(-0.3, 1.2))),
            "epsGrowth": maybe(float(rng.uniform(-0.8, 2))), "payout": maybe(float(rng.uniform(0, 0.9))),
            "netDebt": None, "period": "2026/9", "finGroup": "XI_29",
        }
    return prices, funds
