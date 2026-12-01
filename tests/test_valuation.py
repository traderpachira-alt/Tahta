"""Değerleme: geçmişe göre bant (yayın gecikmesi), dolar bazlı büyüme, gerekçeli PD/DD, değerleme skoru."""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import valuation as V  # noqa: E402


def fin(net_q=10.0, rev_q=100.0, eq=1000.0):
    """12 çeyrek; gelir kalemleri kümülatif (yıl içinde birikir), bilanço dönem sonu."""
    P = {}
    for y in (2024, 2025, 2026):
        for i, m in enumerate((3, 6, 9, 12), 1):
            if (y, m) > (2026, 9):
                continue
            P[f"{y}/{m}"] = {"net": net_q * i, "rev": rev_q * i, "op": 15.0 * i, "dep": -5.0 * i, "eq": eq, "debtS": 100.0, "debtL": 100.0,
                             "cash": 50.0, "fininv": 0.0}
    return {"group": "XI_29", "periods": P}


class BandTest(unittest.TestCase):
    def test_point_in_time_lag(self):
        pts = V.point_in_time(fin())
        last = pts[-1]
        self.assertEqual(last["p"], "2026/9")
        self.assertEqual(last["known"], pd.Timestamp("2026-09-30") + pd.Timedelta(days=60))
        self.assertEqual(last["net"], 40.0)          # son 12 ay: 4 çeyrek × 10
        self.assertEqual(last["ebitda"], 80.0)       # (15 + 5) × 4
        self.assertEqual(last["nd"], 150.0)

    def test_history_uses_known_period_and_today_latest(self):
        idx = pd.bdate_range("2025-01-01", "2026-11-20")
        close = pd.Series(10.0, index=idx)
        h = V.ratio_history(close, fin(), shares=100.0)   # piyasa değeri 1000
        self.assertAlmostEqual(h["pb"].iloc[-1], 1.0)
        self.assertAlmostEqual(h["pe"].iloc[-1], 1000 / 40)
        # 2026/9 dönemi 29.11'den önce bilinmez; 20.11 yine de bugün olduğu için son dönemi kullanır
        self.assertAlmostEqual(h["evEbitda"].iloc[-1], (1000 + 150) / 80)
        b = V.bands(h)
        self.assertIn("pb", b)
        self.assertEqual(b["pb"]["p"], 1.0)

    def test_usd_growth_removes_currency_effect(self):
        # TL'de satış %50 artmış, kur da %50 artmış → dolar bazında büyüme ≈ 0
        P = {}
        for y in (2024, 2025, 2026):
            for i, m in enumerate((3, 6, 9, 12), 1):
                if (y, m) > (2026, 9):
                    continue
                q = 100.0 if (y, m) <= (2025, 9) else 150.0
                prev = P.get(f"{y}/{m - 3}", {}).get("rev", 0.0) if m > 3 else 0.0
                P[f"{y}/{m}"] = {"rev": prev + q, "net": (prev + q) / 10}
        fx = pd.Series([30.0] * 7 + [45.0] * 5, index=pd.to_datetime([f"{y}-{m:02d}-28" for y in (2024, 2025, 2026) for m in (3, 6, 9, 12)])[:12])
        g = V.usd_growth({"group": "XI_29", "periods": P}, fx)
        self.assertAlmostEqual(g["revGrowthUsd"], 0.0, places=6)
        self.assertAlmostEqual(g["epsGrowthUsd"], 0.0, places=6)


class ScoreTest(unittest.TestCase):
    def test_justified_pb(self):
        st = [{"t": f"B{i}", "finGroup": "UFRS", "sector": "Bankacılık", "roe": 0.1 + 0.05 * i, "pb": np.exp(0.5 + 2 * (0.1 + 0.05 * i))} for i in range(6)]
        st[0]["pb"] *= 0.5     # kârlılığına göre ucuz
        st.append({"t": "ISATR", "finGroup": "UFRS", "sector": "Bankacılık", "roe": 0.14, "pb": 270713.7})   # imtiyazlı pay: doğruya katılmaz
        V.justified_pb(st)
        self.assertNotIn("pbFair", st[-1])
        self.assertAlmostEqual(st[3]["pbFairRatio"], 1.0, places=6)
        self.assertLess(st[0]["pbFairRatio"], 0.8)
        self.assertTrue(all("pbFair" in s for s in st[:-1]))

    def test_val_score(self):
        st = [{"t": f"S{i}", "sector": "X", "pe": 5.0 + i, "pb": 1.0 + i / 10, "evEbitda": None, "peP": 0.1, "pbP": 0.2, "dcfImpliedG": 0.0} for i in range(6)]
        V.val_scores(st)
        self.assertGreater(st[0]["valSec"], st[-1]["valSec"])
        self.assertEqual(st[0]["valHist"], 85)
        self.assertEqual(st[0]["valCf"], 50)                 # hepsinde ima edilen büyüme aynı → ortada
        self.assertIsNotNone(st[0]["valScore"])
        lone = [{"t": "Z", "sector": "Y", "pe": 5.0}]
        V.val_scores(lone)
        self.assertIsNone(lone[0]["valScore"])          # tek bileşen yok → skor yok


if __name__ == "__main__":
    unittest.main()
