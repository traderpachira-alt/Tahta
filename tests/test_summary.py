"""Özet dosyası küçültme: boş değerler ve kullanılmayan alanlar hisse kayıtlarından atılır."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import archive  # noqa: E402
import fetch_data as fd  # noqa: E402


class SlimSummary(unittest.TestCase):
    def test_drops_nulls_and_unused(self):
        s = fd.slim_summary({"lastDate": "2026-12-10", "breadth": None,
                             "stocks": [{"t": "A", "pe": None, "netDebt": 5, "stochD": 1.0, "rsi": 40.0, "tedbir": None}]})
        self.assertEqual(s["stocks"], [{"t": "A", "rsi": 40.0}])
        self.assertIsNone(s["breadth"])  # yalnızca hisse kayıtları küçültülür

    def test_unused_fields_not_read_by_site_or_archive(self):
        web = " ".join(p.read_text(encoding="utf-8") for p in (ROOT / "web" / "js").glob("*.js"))
        for k in fd.SUMMARY_UNUSED:
            self.assertNotIn(k, archive.OZET_COLS)
            self.assertNotIn(k, web)


if __name__ == "__main__":
    unittest.main()
