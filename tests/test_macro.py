"""Strategy Search v2 engine on SYNTHETIC data (no market meaning)."""
from pathlib import Path
import sys
import unittest
from unittest import mock

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))

from bekos.macro import data as D, portfolio as P, report as R, signals as S  # noqa: E402


def synth(n=700, seed=0, start='2017-01-02', freq='B'):
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start, periods=n, freq=freq)
    close = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, n)))
    op = close * np.exp(rng.normal(0, 0.002, n))
    df = pd.DataFrame(dict(open=op, high=np.maximum(op, close) * 1.003, low=np.minimum(op, close) * 0.997,
                           close=close), index=idx)
    df['ret_cc'] = df.close.pct_change()
    df['ret_on'] = df.open / df.close.shift() - 1
    return df


class TestMacro(unittest.TestCase):
    def test_signals_do_not_look_ahead(self):
        df = synth()
        k = 500
        shocked = df.copy()
        shocked.iloc[k + 1:, :4] *= 1.5
        shocked['ret_cc'] = shocked.close.pct_change()
        for cfg in [c for c in S.configs() if c['family'] != 'T5']:
            with self.subTest(cfg=cfg['id']):
                base = S.instrument_signal(cfg, df, 'equity')
                alt = S.instrument_signal(cfg, shocked, 'equity')
                pd.testing.assert_series_equal(base.iloc[:k + 1], alt.iloc[:k + 1])
                self.assertGreater(base.iloc[:k + 1].notna().sum(), 100)

    def test_cross_sectional_no_look_ahead(self):
        data = {f's{i}': synth(seed=i) for i in range(4)}
        classes = {s: 'fx' for s in data}
        cfg = dict(id='T5_L126', family='T5', L=126)
        base = S.cross_sectional(cfg, data, classes)
        k = 560
        data2 = {s: d.copy() for s, d in data.items()}
        data2['s0'].iloc[k + 1:, :4] *= 3
        data2['s0']['ret_cc'] = data2['s0'].close.pct_change()
        alt = S.cross_sectional(cfg, data2, classes)
        for s in data:
            pd.testing.assert_series_equal(base[s].iloc[:k + 1], alt[s].iloc[:k + 1])
        self.assertTrue(any((base[s] == 1).any() for s in data))

    def test_execution_next_bar_and_hand_pnl(self):
        idx = pd.date_range('2020-01-01', periods=4, freq='D')
        df = pd.DataFrame(dict(open=[100, 102, 101, 103.0], close=[101, 100, 102, 104.0]), index=idx)
        tgt = pd.Series([1.0, 1.0, 0.0, 0.0], index=idx)
        out = P.execute(tgt, df, 'fx')
        self.assertEqual(list(out.h), [0.0, 1.0, 1.0, 0.0])   # target of bar i held from open i+1
        self.assertAlmostEqual(out.gross.iloc[1], 100 / 102 - 1)
        self.assertAlmostEqual(out.cost.iloc[1], 1e-4)
        self.assertAlmostEqual(out.gross.iloc[2], (101 / 100) * (102 / 101) - 1)   # compounded
        self.assertAlmostEqual(out.gross.iloc[3], 103 / 102 - 1)  # overnight only, then flat
        self.assertAlmostEqual(out.fin.iloc[2], 0.02 / 365)

    def test_buffer_skips_small_changes(self):
        df = synth(10)
        tgt = pd.Series([1.0, 1.05, 0.95, 1.2, 1.2, 1.2, 1.2, 1.2, 1.2, 1.2], index=df.index)
        h = P.execute(tgt, df, 'fx').h.to_numpy()
        self.assertEqual(list(h[:5]), [0.0, 1.0, 1.0, 1.0, 1.2])

    def test_roll_day_detected(self):
        idx = pd.bdate_range('2019-12-02', '2020-03-10')    # >= 20 bars of history for the scale
        close = np.full(len(idx), 100.0)
        op = close.copy()
        d = list(idx).index(pd.Timestamp('2020-03-02'))
        op[d:] = 99.0
        close[d:] = 99.0
        df = pd.DataFrame(dict(open=op, high=np.maximum(op, close), low=np.minimum(op, close), close=close), index=idx)
        self.assertEqual(D.roll_days(df), [pd.Timestamp('2020-03-02')])

    def test_roll_is_causal(self):
        rng = np.random.default_rng(1)
        idx = pd.bdate_range('2019-11-01', '2020-03-10')
        close = 100 + np.cumsum(rng.normal(0, 0.05, len(idx)))
        op = np.r_[close[0], close[:-1]] + rng.normal(0, 0.01, len(idx))
        df = pd.DataFrame(dict(open=op, close=close), index=idx)
        d1, d2 = idx.get_loc(pd.Timestamp('2020-02-27')), idx.get_loc(pd.Timestamp('2020-03-03'))
        df.iloc[d1, 0] = df.iloc[d1 - 1, 1] - 0.6     # first big gap
        df.iloc[d2, 0] = df.iloc[d2 - 1, 1] - 0.9     # later, bigger gap in the same window
        full = D.roll_days(df)
        cut = D.roll_days(df.iloc[:d1 + 1])
        self.assertIn(pd.Timestamp('2020-02-27'), full)
        self.assertEqual([d for d in full if d <= idx[d1]], cut)

    def test_cross_sectional_invariant_to_truncation(self):
        data = {f's{i}': synth(seed=i) for i in range(4)}
        classes = {s: 'fx' for s in data}
        cfg = dict(id='T5_L126', family='T5', L=126)
        full = S.cross_sectional(cfg, data, classes)
        cut_date = pd.Timestamp('2019-06-19')               # mid-month cut
        part = S.cross_sectional(cfg, {s: d[d.index <= cut_date] for s, d in data.items()}, classes)
        for s in data:
            pd.testing.assert_series_equal(full[s][full[s].index <= cut_date], part[s])

    def test_cross_sectional_tie_gives_no_trade(self):
        idx = pd.bdate_range('2018-01-01', periods=400)
        flat = pd.DataFrame(dict(open=100.0, high=100.0, low=100.0, close=100.0, ret_cc=0.0), index=idx)
        data = {f's{i}': flat.copy() for i in range(4)}
        out = S.cross_sectional(dict(id='T5_L126', family='T5', L=126), data, {s: 'fx' for s in data})
        self.assertTrue(all(out[s].fillna(0).eq(0).all() for s in data))

    def test_drawdown_counts_start_equity(self):
        r = pd.Series([-0.26, 0.0, 0.0], index=pd.date_range('2020-01-01', periods=3))
        self.assertAlmostEqual(R.metrics(r)['max_dd_raw'], 0.26)

    @unittest.skipUnless(Path('data/raw/fred/DFF.csv').exists(), 'needs local FRED data')
    def test_v3_financing_signs_and_fx_carry(self):
        from bekos.macro.financing import CFDFinancing
        fin = CFDFinancing()
        idx = pd.DatetimeIndex(['2023-06-01'])
        b = float(fin.usd[fin.usd.index <= '2023-06-01'].iloc[-1])
        lo, sh, d = fin.rates('SPX', 'equity', idx)
        self.assertAlmostEqual(lo[0], b + 0.035)
        self.assertAlmostEqual(sh[0], 0.035 - b)       # 2023: USD ~5% -> short earns
        self.assertLess(sh[0], 0)
        self.assertEqual(d, 360.0)
        lo, sh, _ = fin.rates('USD_JPY', 'fx', idx)    # long JPY vs USD pays the rate gap
        self.assertGreater(lo[0], 0.03)
        self.assertLess(sh[0], 0)
        lo, sh, _ = fin.rates('US10Y', 'bond', idx)
        self.assertEqual((lo[0], sh[0]), (0.0, 0.0))
        lo, sh, _ = fin.rates('BTCUSDT', 'crypto', idx)
        self.assertAlmostEqual(sh[0], 0.10)

    @unittest.skipUnless(Path('data/raw/fred/DFF.csv').exists(), 'needs local FRED data')
    def test_v3_execute_financing_and_roll_cost(self):
        from bekos.macro.financing import CFDFinancing
        fin = CFDFinancing()
        idx = pd.to_datetime(['2023-06-01', '2023-06-02', '2023-06-05'])
        df = pd.DataFrame(dict(open=[100.0, 100, 100], close=[100.0, 100, 100], roll=[False, False, True]), index=idx)
        out = P.execute(pd.Series([-1.0, -1.0, -1.0], index=idx), df, 'equity', fin=fin, symbol='SPX')
        _, sh, d = fin.rates('SPX', 'equity', idx)
        self.assertAlmostEqual(out.fin.iloc[2], 1.0 * sh[1] * 3 / d)  # Fri->Mon: 3 days, short rate
        bond = P.execute(pd.Series([1.0, 1.0, 1.0], index=idx), df, 'bond', fin=fin, symbol='US10Y')
        self.assertAlmostEqual(bond.cost.iloc[2], 2 * 3.0e-4 * 1.0)   # roll: close + reopen
        self.assertEqual(float(bond.fin.sum()), 0.0)

    @unittest.skipUnless(Path('data/raw/fred/DFF.csv').exists(), 'needs local FRED data')
    def test_v3_test_locked_without_passed_validation(self):
        import json, tempfile
        import run_v3 as r3
        with tempfile.TemporaryDirectory() as tmp:
            res = Path(tmp)
            (res / 'v3_validation_20260101T000000Z.json').write_text(json.dumps(dict(
                data={}, code=r3.code_hashes(), passed=False)))
            with mock.patch.object(r3, 'RES', res), mock.patch.object(r3, 'LOCK', res / 'v3_test.lock'),                     mock.patch.object(r3.D, 'load_raw', return_value=({}, {}, {})),                     mock.patch.object(sys, 'argv', ['r', '--period', 'test', '--unlock']):
                with self.assertRaisesRegex(SystemExit, 'did not pass'):
                    r3.main()
            self.assertFalse((res / 'v3_test.lock').exists())

    def test_deflated_sharpe_monotone(self):
        trials = [0.01, 0.02, 0.03, 0.04]
        lo = R.deflated_sharpe(0.02, trials, 1000, 0.0, 3.0)['dsr']
        hi = R.deflated_sharpe(0.08, trials, 1000, 0.0, 3.0)['dsr']
        self.assertGreater(hi, lo)

    def test_test_period_is_locked(self):
        import run_v2 as rv
        with mock.patch.object(sys, 'argv', ['run_v2', '--period', 'test']), \
                mock.patch.object(rv.D, 'load_raw', return_value=({}, {}, {})), \
                mock.patch.object(rv.D, 'gates', return_value=({}, dict(summary=dict(passes=True)))):
            with self.assertRaisesRegex(SystemExit, 'locked'):
                rv.main()

    def test_test_requires_validated_candidate_and_one_shot(self):
        import json, tempfile
        import run_v2 as rv
        with tempfile.TemporaryDirectory() as tmp:
            res = Path(tmp)
            code = rv.code_hashes()
            (res / 'v2_validation_20260101T000000Z.json').write_text(json.dumps(dict(
                data={}, code=code, selected=['T4_blend'], dsr_trainval={'T4_blend': {'dsr': 0.5}})))
            fake_eval = mock.Mock(return_value=({'T4_blend': dict(ann_return_raw=0.1, sharpe_raw=0.5, sharpe=0.5,
                                                                  ann_return=0.1, max_dd=0.1)}, {}, []))
            with mock.patch.object(rv, 'RES', res), mock.patch.object(rv, 'LOCK', res / 'v2_test.lock'),                     mock.patch.object(rv.D, 'load_raw', return_value=({}, {}, {})),                     mock.patch.object(rv, 'evaluate', fake_eval):
                with mock.patch.object(sys, 'argv', ['r', '--period', 'test', '--unlock', '--candidates', 'T1_L63']):
                    with self.assertRaisesRegex(SystemExit, 'validation selection'):
                        rv.main()
                self.assertFalse((res / 'v2_test.lock').exists())
                argv = ['r', '--period', 'test', '--unlock', '--candidates', 'T4_blend']
                with mock.patch.object(sys, 'argv', argv):
                    rv.main()
                with mock.patch.object(sys, 'argv', argv):
                    with self.assertRaisesRegex(SystemExit, 'already run once'):
                        rv.main()
                self.assertEqual(fake_eval.call_count, 1)


if __name__ == '__main__':
    unittest.main()
