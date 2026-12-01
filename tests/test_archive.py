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


if __name__ == "__main__":
    unittest.main()
