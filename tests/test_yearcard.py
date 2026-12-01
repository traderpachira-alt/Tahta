"""Bu yılın sinyal karnesi: yıl içi işlemler, açık pozisyon, aylık kırılım, endeks."""
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import yearcard as YC  # noqa: E402

T = pd.Timestamp


class YearCardTest(unittest.TestCase):
    def setUp(self):
        self.hist = [
            {"sym": "A", "d0": T("2025-12-20"), "d1": T("2026-01-05"), "pct": 0.10, "rp": 0.05, "r": 2.0},   # geçen yıl: sayılmaz
            {"sym": "B", "d0": T("2026-01-10"), "d1": T("2026-01-20"), "pct": 0.10, "rp": 0.05, "r": 2.0},   # ocak: +2R
            {"sym": "C", "d0": T("2026-02-03"), "d1": T("2026-02-10"), "pct": -0.05, "rp": 0.05, "r": -1.0},  # şubat: −1R
        ]
        self.active = [{"t": "D", "d": "2026-03-02", "e": 10.0, "c": 11.0, "s0": 9.5, "r": 2.0}]
        idx = pd.DataFrame({"Close": [100.0, 110.0, 99.0, 120.0]}, index=pd.to_datetime(["2025-12-31", "2026-01-30", "2026-02-27", "2026-03-04"]))
        pf = {"id": "rsrot", "name": "Rot", "history": [{"d": "2026-03-02", "r": 0.05, "on": True}, {"d": "2026-02-02", "r": -0.1, "on": True},
                                                        {"d": "2026-01-02", "r": 0.2, "on": False}]}
        self.C = YC.card([{"id": "x", "name": "X", "tf": "1D", "risk": 0.01, "history": self.hist, "active": self.active}], idx, pf, T("2026-03-04"))

    def test_counts(self):
        r = self.C["rows"][0]
        self.assertEqual(self.C["months"], ["2026-01", "2026-02", "2026-03"])
        self.assertEqual((r["n"], r["open"], r["closed"], r["win"]), (3, 1, 2, 1))
        self.assertEqual([m["n"] for m in r["mon"]], [1, 1, 1])
        self.assertEqual([m["sumR"] for m in r["mon"]], [2.0, -1.0, 2.0])

    def test_account(self):
        lim = self.C["rows"][0]["lim"]
        # 1R = bakiyenin %1'i, pozisyon = 1R / %5 stop = bakiyenin %20'si
        b1 = 100000 * (1 + 0.2 * 0.10)
        b2 = b1 * (1 - 0.2 * 0.05)
        final = b2 + b2 * 0.2 * (11 / 10 - 1 - YC.COST)
        self.assertEqual(lim["final"], round(final))
        self.assertAlmostEqual(lim["mon"][0], b1 / 100000 - 1, places=4)
        self.assertAlmostEqual(lim["mon"][1], b2 / b1 - 1, places=4)
        self.assertAlmostEqual(lim["mon"][2], final / b2 - 1, places=4)

    def test_open_position_valued_at_month_end(self):
        # şubatta açılıp martta hâlâ açık pozisyon: şubat sonu bakiyesi şubatın son kapanışıyla değerlenir
        hist = [{"sym": "E", "d0": T("2026-02-02"), "d1": T("2026-03-10"), "pct": 0.20, "rp": 0.10, "r": 2.0, "e": 10.0}]
        px = {"E": pd.DataFrame({"Close": [10.0, 11.0, 12.0]}, index=pd.to_datetime(["2026-02-02", "2026-02-27", "2026-03-10"]))}
        C = YC.card([{"id": "x", "name": "X", "tf": "1D", "risk": 0.01, "history": hist, "active": []}], None, None, T("2026-03-20"), px)
        lim = C["rows"][0]["lim"]
        pos = 100000 * 0.01 / 0.10                     # 10.000 ₺
        feb = 100000 + pos * (11 / 10 - 1)            # şubat sonu: kapanış 11
        self.assertAlmostEqual(lim["mon"][1], feb / 100000 - 1, places=4)
        self.assertEqual(lim["final"], round(100000 + pos * 0.20))
        self.assertAlmostEqual(lim["mon"][2], (100000 + pos * 0.20) / feb - 1, places=4)

    def test_bench_and_portfolio(self):
        self.assertEqual(self.C["bench"]["mon"], [0.1, -0.1, round(120 / 99 - 1, 4)])
        self.assertEqual(self.C["bench"]["final"], 120000)
        self.assertEqual(self.C["pf"]["mon"], [0.0, -0.1, 0.05])   # ocak nakitte
        self.assertEqual(self.C["pf"]["final"], round(100000 * 0.9 * 1.05))


if __name__ == "__main__":
    unittest.main()
