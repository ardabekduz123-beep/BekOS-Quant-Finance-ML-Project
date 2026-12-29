"""v6 opening-fade engine on SYNTHETIC data (no market meaning)."""
from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tests'))

from bekos import openfade as OF  # noqa: E402
from test_intramom import synth_days  # noqa: E402


def flat_day(D, d, px=100.0, prev=100.0):
    for k in ('open', 'high', 'low', 'close'):
        D[k][d, :] = px
    D['prev_adj'][d] = prev


class TestOpenFade(unittest.TestCase):
    def setUp(self):
        self.D = synth_days(n=80)
        self.sig = np.full(80, 0.001)          # force a known sigma

    def test_sigma_uses_only_previous_days(self):
        s1 = OF.move_sigma(self.D)
        D2 = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in self.D.items()}
        D2['close'][60, OF.J_SIG] *= 1.2
        s2 = OF.move_sigma(D2)
        np.testing.assert_array_equal(s1[:61], s2[:61])

    def test_stop_first_when_both_hit(self):
        D, d = self.D, 70
        flat_day(D, d, px=99.0, prev=100.0)                 # m = -1% -> long fade, stop 1% below entry
        D['high'][d, OF.J_ENTRY] = 101.0                     # target hit in the same bar...
        D['low'][d, OF.J_ENTRY] = 97.0                       # ...and stop hit
        r = OF.run(D, 'F_k10_A', 1.0, self.sig)
        entry, stop = 99.0, 99.0 * (1 - 0.01)
        self.assertAlmostEqual(r[d], stop / entry - 1 - OF._cost(entry, 1) - OF._cost(stop, 1))

    def test_target_needs_one_tick_through(self):
        D, d = self.D, 70
        flat_day(D, d, px=99.0, prev=100.0)
        D['high'][d, 10] = 100.0 + OF.TICK                   # touches target + 1 tick: not enough
        r = OF.run(D, 'F_k10_A', 1.0, self.sig)
        self.assertAlmostEqual(r[d], -OF._cost(99.0, 1) - OF._cost(99.0, 1))   # exits flat at 15:55
        D['high'][d, 11] = 100.6
        r = OF.run(D, 'F_k10_A', 1.0, self.sig)
        self.assertAlmostEqual(r[d], 100.0 / 99.0 - 1 - OF._cost(99.0, 1) - OF._cost(100.0, 1))

    def test_gap_through_stop_fills_at_open(self):
        D, d = self.D, 70
        flat_day(D, d, px=99.0, prev=100.0)
        D['open'][d, 5] = D['low'][d, 5] = D['close'][d, 5] = 95.0
        r = OF.run(D, 'F_k10_B', 1.0, self.sig)
        self.assertAlmostEqual(r[d], 95.0 / 99.0 - 1 - OF._cost(99.0, 1) - OF._cost(95.0, 1))

    def test_small_move_no_trade(self):
        D, d = self.D, 70
        flat_day(D, d, px=99.95, prev=100.0)                  # |m| = 0.05% < 1 sigma (0.1%)
        self.assertEqual(OF.run(D, 'F_k10_B', 1.0, self.sig)[d], 0.0)

    def test_test_requires_validated_candidate_and_lock(self):
        import run_v6 as rv
        with tempfile.TemporaryDirectory() as tmp:
            res = Path(tmp)
            vfile = res / 'v6_validation_20260101T000000Z.json'
            vfile.write_text(json.dumps(dict(data_sha='x', code={f: rv.sha(f) for f in rv.CODE},
                                             selected=['F_k10_A'])))
            fake = mock.Mock(return_value={'F_k10_A': dict(ann_return_raw=0.1, sharpe_raw=0.5, sharpe=0.5,
                                                           ann_return=0.1, max_dd=0.1, yearly={}, daily={})})
            real_sha = rv.sha
            with mock.patch.object(rv, 'RES', res), mock.patch.object(rv, 'LOCK', res / 'v6_test.lock'), \
                    mock.patch.object(rv, 'sha', side_effect=lambda f: 'x' if f == rv.IM.DATA else real_sha(f)), \
                    mock.patch.object(rv.IM, 'load_days', return_value=dict(rolls=[])), \
                    mock.patch.object(rv, 'evaluate', fake):
                with mock.patch.object(sys, 'argv', ['r', '--period', 'test']):
                    with self.assertRaisesRegex(SystemExit, 'locked'):
                        rv.main()
                with mock.patch.object(sys, 'argv', ['r', '--period', 'test', '--unlock', '--candidates', 'F_k15_B']):
                    with self.assertRaisesRegex(SystemExit, 'validation selection'):
                        rv.main()
                argv = ['r', '--period', 'test', '--unlock', '--candidates', 'F_k10_A']
                with mock.patch.object(sys, 'argv', argv):
                    rv.main()
                with mock.patch.object(sys, 'argv', argv):
                    with self.assertRaisesRegex(SystemExit, 'already run once'):
                        rv.main()
                self.assertEqual(fake.call_count, 1)


if __name__ == '__main__':
    unittest.main()
