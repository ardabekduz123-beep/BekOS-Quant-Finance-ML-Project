"""Strategy Search v4 engine on SYNTHETIC data (no market meaning)."""
from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))

from bekos import intramom as IM  # noqa: E402


def synth_days(n=40, seed=0):
    rng = np.random.default_rng(seed)
    o = np.zeros((n, IM.NBARS))
    c = np.zeros((n, IM.NBARS))
    p = 100.0
    for d in range(n):
        for j in range(IM.NBARS):
            o[d, j] = p
            p *= np.exp(rng.normal(0, 0.001))
            c[d, j] = p
    h, l = np.maximum(o, c) * 1.0005, np.minimum(o, c) * 0.9995
    last = c[:, -1]
    prev = np.r_[np.nan, last[:-1]]
    return dict(days=pd.bdate_range('2021-01-04', periods=n), full=np.ones(n, bool), prev_adj=prev,
                last_close=last, open=o, high=h, low=l, close=c, volume=np.ones((n, IM.NBARS)), rolls=[])


class TestIntramom(unittest.TestCase):
    def test_noise_sigma_uses_only_previous_days(self):
        D = synth_days()
        s1 = IM.noise_sigma(D)
        D2 = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in D.items()}
        D2['close'][20] *= 1.05
        s2 = IM.noise_sigma(D2)
        np.testing.assert_array_equal(s1[:21], s2[:21])      # day 20 itself and earlier unchanged
        self.assertFalse(np.allclose(s1[21], s2[21]))         # later days see it

    def test_noise_fill_next_open_and_eod(self):
        D = synth_days()
        d = 30
        D['prev_adj'][d] = D['open'][d, 0]
        D['close'][d, :] = D['open'][d, 0]
        D['open'][d, 1:] = D['open'][d, 0]
        D['close'][d, 5] = D['open'][d, 0] * 1.05            # far above UB at 10:00 check
        D['open'][d, 6] = D['open'][d, 0] * 1.05
        D['close'][d, 6:] = D['open'][d, 0] * 1.06
        D['open'][d, 7:] = D['open'][d, 0] * 1.06
        sig = IM.noise_sigma(D)
        r, tr = IM.run_noise(D, 'N1', 1.0, sig, IM.vol_daily(D))
        entry, exitp = D['open'][d, 6], D['close'][d, -1]
        exp = (exitp / entry - 1) - IM._cost(1, 1, entry) - IM._cost(1, 1, exitp)
        self.assertAlmostEqual(r[d], exp)
        self.assertEqual(tr[d], 1)

    def test_last30_direction_uses_data_to_1530_only(self):
        D = synth_days()
        d = 30
        D['prev_adj'][d] = 100.0
        D['close'][d, IM.J_1530] = 101.0                      # r_ROD > 0 -> long
        D['close'][d, IM.J_10] = 101.0
        D['open'][d, IM.J_1530 + 1] = 101.0
        D['close'][d, -1] = 100.0                             # price falls afterwards
        r = IM.run_last30(D, 'M1')
        self.assertLess(r[d], 0)                              # long and lost: direction not peeking

    def test_roll_adjusted_prev_close(self):
        rows = []
        for day, px in (('2025-03-10', 100.0), ('2025-03-11', 101.0)):
            for k in range(IM.NBARS):
                t = pd.Timestamp(f'{day} 09:30', tz='America/New_York') + pd.Timedelta(minutes=5 * k)
                rows.append((t, px))
            if day == '2025-03-10':
                for t in pd.date_range(f'{day} 16:00', f'{day} 16:55', freq='5min', tz='America/New_York'):
                    rows.append((t, 100.0))
                rows.append((pd.Timestamp(f'{day} 18:00', tz='America/New_York'), 101.0))   # roll gap +1%
        df = pd.DataFrame(rows, columns=['et', 'px'])
        df['ts_utc'] = df['et'].dt.tz_convert('UTC').dt.strftime('%Y-%m-%dT%H:%M:%SZ')
        for k in ('open', 'high', 'low', 'close'):
            df[k] = df['px']
        df['volume'] = 1.0
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'm.csv'
            df[['ts_utc', 'open', 'high', 'low', 'close', 'volume']].to_csv(p, index=False)
            D = IM.load_days(p)
        self.assertEqual(len(D['rolls']), 1)
        self.assertAlmostEqual(D['prev_adj'][1], 101.0)

    def test_test_requires_validated_candidate_and_lock(self):
        import run_v4 as rv
        with tempfile.TemporaryDirectory() as tmp:
            res = Path(tmp)
            meta_sha = 'x'
            (res / 'v4_validation_20260101T000000Z.json').write_text(json.dumps(dict(
                data_sha=meta_sha, code={f: rv.sha(f) for f in rv.CODE}, selected=['M1'])))
            fake = mock.Mock(return_value={'M1': dict(ann_return_raw=0.1, sharpe_raw=0.5, sharpe=0.5,
                                                      ann_return=0.1, max_dd=0.1, yearly={}, daily={})})
            with mock.patch.object(rv, 'RES', res), mock.patch.object(rv, 'LOCK', res / 'v4_test.lock'), \
                    mock.patch.object(rv, 'sha', side_effect=lambda f: meta_sha if f == rv.IM.DATA else
                                      json.loads((res / 'v4_validation_20260101T000000Z.json').read_text())['code'][f]), \
                    mock.patch.object(rv.IM, 'load_days', return_value=dict(rolls=[])), \
                    mock.patch.object(rv, 'evaluate', fake):
                with mock.patch.object(sys, 'argv', ['r', '--period', 'test']):
                    with self.assertRaisesRegex(SystemExit, 'locked'):
                        rv.main()
                with mock.patch.object(sys, 'argv', ['r', '--period', 'test', '--unlock', '--candidates', 'N1']):
                    with self.assertRaisesRegex(SystemExit, 'validation selection'):
                        rv.main()
                argv = ['r', '--period', 'test', '--unlock', '--candidates', 'M1']
                with mock.patch.object(sys, 'argv', argv):
                    rv.main()
                with mock.patch.object(sys, 'argv', argv):
                    with self.assertRaisesRegex(SystemExit, 'already run once'):
                        rv.main()
                self.assertEqual(fake.call_count, 1)


if __name__ == '__main__':
    unittest.main()
