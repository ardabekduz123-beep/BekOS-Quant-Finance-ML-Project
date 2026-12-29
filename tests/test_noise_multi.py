"""v5 generalised Noise Area engine."""
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bekos import intramom as IM, noise_multi as NM  # noqa: E402


class TestNoiseMulti(unittest.TestCase):
    def test_session_geometry(self):
        self.assertEqual(NM.SPECS['MNQ'].nbars, 78)
        self.assertEqual(NM.SPECS['MNQ'].checks, IM.CHECKS)
        gc = NM.SPECS['GC']                                   # 08:20-13:30: checks close at 08:50 ... 13:00
        self.assertEqual(gc.nbars, 62)
        self.assertEqual(gc.checks[0], 5)
        self.assertEqual(gc.checks[-1], 53)                   # bar 53 closes at 08:20 + 54*5 = 12:50 + 5 = 13:00

    def test_mnq_cost_matches_v4(self):
        px = 15000.0
        self.assertAlmostEqual(NM.SPECS['MNQ'].cost_frac(px), IM._cost(1.0, 1, px))

    @unittest.skipUnless(Path(NM.SPECS['MNQ'].path).exists(), 'MNQ data not present')
    def test_reproduces_v4_n2_on_mnq(self):
        D = NM.load(NM.SPECS['MNQ'])
        r, _ = NM.run_n2(D)
        V = IM.load_days()
        r4, _ = IM.run_noise(V, 'N2', 1.0, IM.noise_sigma(V), IM.vol_daily(V))
        self.assertTrue((np.isnan(r) == np.isnan(r4)).all())
        m = ~np.isnan(r)
        self.assertLess(np.abs(r[m] - r4[m]).max(), 1e-12)


if __name__ == '__main__':
    unittest.main()
