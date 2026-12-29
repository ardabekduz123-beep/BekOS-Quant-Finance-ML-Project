"""v7 gotobi engine on SYNTHETIC prices (no market meaning) and real calendar rules."""
from datetime import date
from pathlib import Path
import sys
import unittest

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bekos import gotobi as G  # noqa: E402


class TestCalendar(unittest.TestCase):
    def test_shift_over_weekend_and_holidays(self):
        g = G.gotobi_days(date(2024, 5, 1), date(2024, 5, 31))
        self.assertIn(date(2024, 5, 2), g)            # 5 May Sun + 3-6 May holidays -> Thu 2 May
        self.assertIn(date(2024, 5, 10), g)
        self.assertIn(date(2024, 5, 31), g)           # month end, Friday
        self.assertNotIn(date(2024, 5, 5), g)
        self.assertEqual(len(g), 6)

    def test_month_end_saturday_and_february(self):
        self.assertIn(date(2024, 11, 29), G.gotobi_days(date(2024, 11, 1), date(2024, 11, 30)))
        self.assertIn(date(2023, 2, 28), G.gotobi_days(date(2023, 2, 1), date(2023, 2, 28)))

    def test_control_excludes_gotobi(self):
        a, z = date(2024, 1, 1), date(2024, 12, 31)
        g = G.gotobi_days(a, z)
        b = set(G.business_days(a, z))
        self.assertTrue(g <= b)


class TestTrades(unittest.TestCase):
    def setUp(self):
        idx = pd.date_range('2024-05-09 17:00', '2024-05-10 04:00', freq='1min')
        self.px = pd.Series(150.0, index=idx)

    def test_long_return_and_cost(self):
        px = self.px.copy()
        px[pd.Timestamp('2024-05-10 00:55')] = 150.15          # 09:55 JST
        t = G.trades(px, 'G_B', [date(2024, 5, 10)])
        self.assertAlmostEqual(t.gross.iat[0], 0.001)
        self.assertAlmostEqual(t.net.iat[0], 0.001 - 0.008 / 150.0)
        self.assertAlmostEqual(t.pips.iat[0], 15.0)

    def test_short_sign(self):
        px = self.px.copy()
        px[pd.Timestamp('2024-05-10 03:00')] = 149.85           # 12:00 JST
        t = G.trades(px, 'G_C', [date(2024, 5, 10)])
        self.assertAlmostEqual(t.gross.iat[0], 0.001)

    def test_missing_bar_late_fill_and_skip(self):
        px = self.px.drop(pd.date_range('2024-05-10 00:55', '2024-05-10 00:57', freq='1min'))
        px[pd.Timestamp('2024-05-10 00:58')] = 151.5
        self.assertAlmostEqual(G.trades(px, 'G_B', [date(2024, 5, 10)]).gross.iat[0], 0.01)
        px = self.px.drop(pd.date_range('2024-05-10 00:55', '2024-05-10 01:05', freq='1min'))
        self.assertEqual(len(G.trades(px, 'G_B', [date(2024, 5, 10)])), 0)

    def test_entry_uses_previous_utc_day(self):
        px = self.px.copy()
        px[pd.Timestamp('2024-05-09 18:00')] = 140.0            # 03:00 JST on D
        t = G.trades(px, 'G_A', [date(2024, 5, 10)])
        self.assertAlmostEqual(t.gross.iat[0], 150.0 / 140.0 - 1)


if __name__ == '__main__':
    unittest.main()
