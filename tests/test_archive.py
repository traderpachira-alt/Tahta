"""Kalıcı arşiv: sinyal sicili değişmez, mali tablolar birikir, günlük görüntü kapanıştan sonra yazılır."""
import datetime as dt
import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import archive as AR  # noqa: E402
import pandas as pd  # noqa: E402

UTC = dt.timezone.utc


def site(tmp: Path, active, recent, last="2026-12-01"):
    d = tmp / "site" / "data"
    d.mkdir(parents=True, exist_ok=True)
    (d / "signals.json").write_text(json.dumps({"updated": "2026-12-01T10:30:00+00:00", "active": active, "recent": recent, "candidates": [],
                                                "regime": {"now": {"lvl": 1}}}), encoding="utf-8")
    (d / "summary.json").write_text(json.dumps({"updated": "x", "lastDate": last, "stocks": [{"t": "AAA", "last": 10.0, "valScore": 60}],
                                                "breadth": {"a50": 0.1, "a200": 0.05, "pulse": {"score": 25}}}), encoding="utf-8")
    c = tmp / "cache"
    c.mkdir(exist_ok=True)
    return tmp / "site", c


class ArchiveTest(unittest.TestCase):
    def test_signal_log_first_seen_is_frozen(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            a = {"k": "donchian", "tf": "1D", "t": "AAA", "d": "2026-12-01", "e": 10.0, "s0": 9.0, "bars": [1, 2]}
            s, c = site(t, [a], [])
            AR.run(s, c, t / "out", dt.datetime(2026, 12, 1, 8, 0, tzinfo=UTC))
            # sonraki çalışmada giriş değerleri değişse bile kayıt ilk hâliyle kalır; sonuçlanınca çıkış eklenir
            a2 = {**a, "e": 11.0, "xd": "2026-12-05", "x": 12.0, "r": 2.0, "st": "chan"}
            s, c = site(t, [], [a2])
            AR.run(s, c, t / "out", dt.datetime(2026, 12, 5, 8, 0, tzinfo=UTC))
            log = json.loads((t / "out" / "sinyal" / "kayit.json").read_text(encoding="utf-8"))
            r = log["sinyaller"]["donchian|1D|AAA|2026-12-01"]
            self.assertEqual(r["e"], 10.0)
            self.assertEqual(r["cikis"]["r"], 2.0)
            self.assertNotIn("sonradan", r)
            self.assertNotIn("bars", r)

    def test_fin_periods_accumulate(self):
        old = {"AAA": {"group": "XI_29", "periods": {"2023/12": {"rev": 1}}}}
        cache = {"fin": {"AAA": {"group": "XI_29", "periods": {"2026/9": {"rev": 5}}}, "BBB": {"periods": {}}}}
        m = AR.merge_fin(old, cache)
        self.assertEqual(sorted(m["AAA"]["periods"]), ["2023/12", "2026/9"])
        self.assertNotIn("BBB", m)

    def test_snapshot_only_after_close_and_stable(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            s, c = site(t, [], [])
            done = AR.run(s, c, t / "out", dt.datetime(2026, 12, 1, 12, 0, tzinfo=UTC))      # 15:00 TSİ: seans sürüyor
            self.assertFalse(any(x.startswith("özet") for x in done))
            done = AR.run(s, c, t / "out", dt.datetime(2026, 12, 1, 15, 30, tzinfo=UTC))     # 18:30 TSİ
            self.assertIn("özet 2026-12-01", done)
            p = t / "out" / "ozet" / "2026" / "2026-12-01.json.gz"
            b1 = p.read_bytes()
            AR.run(s, c, t / "out", dt.datetime(2026, 12, 1, 16, 0, tzinfo=UTC))
            self.assertEqual(b1, p.read_bytes())                                              # aynı içerik → aynı bayt
            z = json.loads(gzip.decompress(b1))
            self.assertEqual(z["rows"][0][0], "AAA")
            self.assertEqual(z["nabiz"], 25)


def bars(days, close=10.0, tz=None):
    idx = pd.DatetimeIndex(pd.to_datetime(days))
    if tz:
        idx = idx.tz_localize(tz)
    n = len(idx)
    return pd.DataFrame({"Open": [close] * n, "High": [close + 1] * n, "Low": [close - 1] * n, "Close": [close] * n,
                         "Volume": [1000.0] * n, "Dividends": [0.0] * n, "Stock Splits": [0.0] * n}, index=idx)


class PriceArchiveTest(unittest.TestCase):
    def test_months_frozen_days_merged_and_consolidated(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            days = ["2026-10-30", "2026-11-02", "2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03"]
            rows = AR.daily_rows({"AAA": bars(days), "BBB": bars(days, 20.0)})
            r = AR.write_prices("gunluk", rows, out, cutoff="2026-12-02", month_now="2026-12")
            base = out / "fiyat" / "gunluk" / "2026"
            self.assertFalse((base / "2026-10.csv.gz").exists())          # pencerenin ilk ayı yarım: yazılmaz
            self.assertTrue((base / "2026-11.csv.gz").exists())
            self.assertEqual(sorted(p.name for p in (base / "2026-12").iterdir()), ["2026-12-01.csv.gz", "2026-12-02.csv.gz"])  # 03 kesinleşmedi
            self.assertEqual(r, {"months": 1, "days": 2})
            nov = (base / "2026-11.csv.gz").read_bytes()
            # sonraki çalışma: Yahoo eski fiyatları değiştirdi, BBB'nin son günü eksik → biten ay ve eski gün değişmez, son gün birleşir
            rows2 = AR.daily_rows({"AAA": bars(days, 11.0), "BBB": bars(days[:-2], 21.0)})
            AR.write_prices("gunluk", rows2, out, cutoff="2026-12-02", month_now="2026-12")
            self.assertEqual(nov, (base / "2026-11.csv.gz").read_bytes())
            d1 = AR._read_csv(base / "2026-12" / "2026-12-01.csv.gz", AR.DAILY_COLS)
            self.assertEqual(sorted(d1["c"]), [10.0, 20.0])
            d2 = AR._read_csv(base / "2026-12" / "2026-12-02.csv.gz", AR.DAILY_COLS).set_index("t")
            self.assertEqual(d2.loc["AAA", "c"], 11.0)                    # yeni veri geçerli
            self.assertEqual(d2.loc["BBB", "c"], 20.0)                    # yenide olmayan satır korunur
            # ay bitti (ocak): aralık aylık dosyada birleşir, gün dosyaları silinir; ocak verisi yok, gün dosyaları yeterli
            AR.write_prices("gunluk", AR.daily_rows({"AAA": bars(["2027-01-04"], 12.0)}), out, cutoff="2027-01-04", month_now="2027-01",
                            skip_first_month=False)
            self.assertFalse((base / "2026-12").exists())
            dec = AR._read_csv(base / "2026-12.csv.gz", AR.DAILY_COLS)
            self.assertEqual(len(dec), 4)
            P = AR.load_prices(out)
            self.assertEqual(list(P["AAA"].index.strftime("%Y-%m-%d")), ["2026-11-02", "2026-11-30", "2026-12-01", "2026-12-02", "2027-01-04"])
            self.assertEqual(float(P["AAA"]["Close"].iloc[-1]), 12.0)
            self.assertIn("Stock Splits", P["AAA"].columns)

    def test_hourly_local_time_and_cutoff(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            h = bars(["2026-11-30 06:30", "2026-12-01 06:30", "2026-12-01 14:30", "2026-12-02 06:30"], tz="UTC")
            AR.write_prices("saatlik", AR.hourly_rows({"AAA": h}), out, cutoff="2026-12-01", month_now="2026-12", skip_first_month=False)
            d = AR._read_csv(out / "fiyat" / "saatlik" / "2026" / "2026-12" / "2026-12-01.csv.gz", AR.HOURLY_COLS)
            self.assertEqual(list(d["z"]), ["2026-12-01 09:30", "2026-12-01 17:30"])     # TSİ
            self.assertTrue((out / "fiyat" / "saatlik" / "2026" / "2026-11.csv.gz").exists())
            self.assertFalse((out / "fiyat" / "saatlik" / "2026" / "2026-12" / "2026-12-02.csv.gz").exists())

    def test_cutoff_day(self):
        self.assertEqual(AR.cutoff_day(dt.datetime(2026, 12, 4, 14, 0, tzinfo=UTC)), "2026-12-03")   # 17:00 TSİ
        self.assertEqual(AR.cutoff_day(dt.datetime(2026, 12, 4, 15, 20, tzinfo=UTC)), "2026-12-04")  # 18:20 TSİ

    def test_seed_once_and_retry_on_failure(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            raw = {"AAA": bars(["2021-12-08", "2021-12-09", "2022-01-03"]), "BBB": bars(["2021-12-08"])}
            self.assertIsNone(AR.seed_daily(out, raw, lambda s, a, b: {}))                       # indirme başarısız
            self.assertFalse((out / "fiyat" / "gunluk" / AR.SEED_MARK).exists())
            calls = []

            def dl(syms, start, end):
                calls.append((syms, start, end))
                return {s: bars(["2021-11-30", "2021-12-01", "2021-12-31"]) for s in syms}
            r = AR.seed_daily(out, raw, dl)
            self.assertEqual(calls[0], (["AAA", "BBB"], AR.SEED_FROM, "2022-01-01"))             # pencerenin yarım ilk ayı dahil
            self.assertEqual(r["months"], 2)
            self.assertTrue((out / "fiyat" / "gunluk" / "2021" / "2021-12.csv.gz").exists())
            self.assertIsNone(AR.seed_daily(out, raw, dl))
            self.assertEqual(len(calls), 1)

    def test_restore_cache_when_missing(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            arsiv, cache = t / "arsiv", t / "cache"
            AR._write(arsiv / "mali" / "donemler.json.gz", {"AAA": {"group": "XI_29", "periods": {"2026/9": {"rev": 5}, "2019/3": {"rev": 1}}}}, gz=True)
            AR._write(arsiv / "onbellek" / "temettuhisseleri.json.gz", {"AAA": [["2026-05-02", 1.5]]}, gz=True)
            got = AR.restore_cache(arsiv, cache, now=1000.0)
            self.assertEqual(len(got), 2)
            c = json.loads((cache / "isyatirim.json").read_text(encoding="utf-8"))
            self.assertEqual(list(c["fin"]["AAA"]["periods"]), ["2026/9"])                    # yalnızca kaynağın tuttuğu son 12 çeyrek
            self.assertEqual(c["fin"]["AAA"]["_full"], 0)
            tm = json.loads((cache / "temettuhisseleri.json").read_text(encoding="utf-8"))
            self.assertEqual(tm["AAA"], {"_ts": 0, "rows": [["2026-05-02", 1.5]]})
            self.assertEqual(AR.restore_cache(arsiv, cache), [])                               # önbellek varsa dokunulmaz


if __name__ == "__main__":
    unittest.main()
