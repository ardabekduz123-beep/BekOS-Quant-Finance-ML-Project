"""v8 engine on SYNTHETIC bars (no market meaning)."""
import sys, unittest
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bekos import session_orb as SO

LEG = SO.Leg('', 570, 2, 6, 10, 0.25, 2.0)
COST = 0.75 / 2 + 0.5

def day():
    A = {k: np.full((1, 10), 100.0) for k in ('open', 'high', 'low', 'close')}
    A['high'][0, :2], A['low'][0, :2] = 101.0, 99.0
    A['days'], A['full'] = pd.to_datetime(['2024-01-02']), np.array([True])
    A['close'][0, 2] = A['high'][0, 2] = 102.0
    for k in ('open', 'high', 'low', 'close'):
        A[k][0, 3:] = 102.0
    return A

class T(unittest.TestCase):
    def r(self, A, v='T'):
        return SO.run(A, LEG, v).r.iat[0]
    def test_time_exit_next_open(self):
        A = day(); A['open'][0, 3] = 103.0; A['high'][0, 3] = 103.0
        self.assertAlmostEqual(self.r(A), (-1 - 2 * COST) / 4)
    def test_stop_first_over_target(self):
        A = day(); A['high'][0, 4] = 120; A['low'][0, 4] = 98
        self.assertAlmostEqual(self.r(A, 'R2'), (-3 - 2 * COST) / 3)
    def test_gap_stop_fills_at_open(self):
        A = day(); A['open'][0, 5] = A['low'][0, 5] = 95
        self.assertAlmostEqual(self.r(A), (-7 - 2 * COST) / 3)
    def test_target_needs_tick(self):
        A = day(); A['high'][0, 5] = 108.0
        self.assertAlmostEqual(self.r(A, 'R2'), -2 * COST / 3)
        A['high'][0, 5] = 108.25
        self.assertAlmostEqual(self.r(A, 'R2'), (6 - 2 * COST) / 3)
    def test_no_entry_after_window(self):
        A = day(); A['close'][0, 2:] = 100; A['close'][0, 7] = 105
        self.assertEqual(self.r(A), 0.0)

if __name__ == '__main__':
    unittest.main()
