"""Backtester execution/causality tests on SYNTHETIC bars (no market meaning)."""
from pathlib import Path
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bekos import backtest as bt, risk  # noqa: E402

NY = 'America/New_York'


def frame(rows, day='2025-07-15'):
    """rows: (HH:MM NY, open, high, low, close). spread 0.30."""
    ts = [pd.Timestamp(f'{day} {r[0]}', tz=NY).tz_convert('UTC') for r in rows]
    df = pd.DataFrame({'ts_utc': ts, 'open': [r[1] for r in rows], 'high': [r[2] for r in rows],
                       'low': [r[3] for r in rows], 'close': [r[4] for r in rows]})
    df['known_at_utc'] = df['ts_utc'] + pd.Timedelta(minutes=5)
    df['spread_price'] = 0.30
    return bt.prepare(df)


class BacktestTests(unittest.TestCase):
    def test_fvg_detection(self):
        h = np.array([10, 12, 15.0]); l = np.array([8, 9, 11.5]); o = np.array([9, 9.5, 12]); c = np.array([9.5, 11.8, 14])
        self.assertTrue(bt.fvg_at(h, l, o, c, 2, 'buy', 1.0))      # gap 11.5-10 = 1.5
        self.assertFalse(bt.fvg_at(h, l, o, c, 2, 'buy', 2.0))
        self.assertFalse(bt.fvg_at(h, l, o, c, 2, 'sell', 0.1))

    def test_same_bar_stop_and_target_counts_as_stop(self):
        df = frame([('10:00', 100, 100, 100, 100), ('10:05', 100, 110, 90, 100), ('10:10', 100, 100, 100, 100)])
        t = bt.execute(df, bt.Signal(0, 'buy', 95.0, None, 2.0), 'X')
        self.assertEqual((t.exit_reason, t.exit), ('stop', 95.0))
        self.assertAlmostEqual(t.entry, 100.30)   # buy at ask

    def test_gap_through_stop_fills_at_open(self):
        df = frame([('10:00', 100, 100, 100, 100), ('10:05', 100, 101, 99.5, 100), ('10:10', 93, 94, 92, 93)])
        t = bt.execute(df, bt.Signal(0, 'buy', 95.0, None, 2.0), 'X')
        self.assertEqual((t.exit_reason, t.exit), ('stop', 93.0))

    def test_sell_uses_ask_for_stop(self):
        # bid high 104.8 + spread 0.30 = 105.1 >= stop 105 -> stopped although bid never touched 105
        df = frame([('10:00', 100, 100, 100, 100), ('10:05', 100, 104.8, 99.5, 100)])
        t = bt.execute(df, bt.Signal(0, 'sell', 105.0, None, 2.0), 'X')
        self.assertEqual(t.exit_reason, 'stop')

    def test_session_end_exit(self):
        rows = [('15:45', 100, 100, 100, 100), ('15:50', 100, 101, 99.5, 100.5), ('15:55', 100.7, 101, 100, 100.8)]
        t = bt.execute(frame(rows), bt.Signal(0, 'buy', 97.0, None, 3.0), 'X')
        self.assertEqual((t.exit_reason, t.exit), ('session_end', 100.7))

    def test_signal_ignores_future_bars(self):
        rows = [('08:00', 100, 101, 99, 100), ('08:05', 100, 101, 99, 100), ('08:10', 100, 101, 99, 100),
                ('08:15', 100, 101, 99, 100), ('08:20', 100, 101, 99, 100), ('08:25', 100, 101, 99, 100),
                ('08:30', 100, 102, 100, 101.5), ('08:35', 101.5, 103, 101, 102)]
        a = frame(rows)
        b = frame(rows[:-1] + [('08:35', 50, 200, 10, 60)])   # wildly different future bar
        sa = bt.sig_orb(a, np.arange(len(a)), 2.0)
        sb = bt.sig_orb(b, np.arange(len(b)), 2.0)
        self.assertEqual((sa.i, sa.side, sa.stop), (sb.i, sb.side, sb.stop))
        self.assertEqual(sa.i, 6)

    def test_account_sim_hand_computed(self):
        R = risk.load_rules()
        ts = pd.Timestamp('2025-07-15 14:00', tz='UTC')
        # 0.09 lots (see test_risk); win: exit 4010 -> +0.09*100*10 = 90 - commission 2*0.09*100*4000*1.6e-5=1.152
        t1 = bt.Trade('X', 'buy', ts, ts + pd.Timedelta(minutes=10), 4000.0, 4010.0, 3995.0, 4010.0, 'target', [ts], [3998.0])
        # loss: stop at 3995 next day -> -45 - 1.152
        t2 = bt.Trade('X', 'buy', ts + pd.Timedelta(days=1), ts + pd.Timedelta(days=1, minutes=5), 4000.0, 3995.0, 3995.0, 4010.0, 'stop',
                      [ts + pd.Timedelta(days=1)], [3995.0])
        r = bt.simulate_account([t1, t2], R)
        self.assertEqual(r['trades_taken'], 2)
        self.assertAlmostEqual(r['final_balance'], 10000 + 90 - 1.152 - 45 - 1.152, places=2)
        self.assertEqual(len(r['curve']), 2)
        self.assertGreater(r['max_dd_pct'], 0)

    def test_htf_uses_only_completed_hours(self):
        # 3 hours of M5 bars; close = hour index. At 10:55 bar (known 11:00) the 10:00 hour is complete.
        rows, day = [], '2025-07-15'
        for hh in (9, 10, 11):
            for mm in range(0, 60, 5):
                rows.append((f'{hh:02d}:{mm:02d}', hh, hh, hh, hh))
        df = bt.add_htf(frame(rows, day), span=2)
        k = {t.tz_convert(NY).strftime('%H:%M'): i for i, t in enumerate(df['ts_utc'])}
        self.assertEqual(df['htf_close'][k['10:50']], 9)     # 10:00 hour not finished yet
        self.assertEqual(df['htf_close'][k['10:55']], 10)    # finished at 11:00 = known_at of 10:55
        self.assertTrue(np.isnan(df['htf_n'][k['09:50']]))   # no completed hour yet
        # changing a future bar does not change earlier HTF values
        rows2 = rows[:-1] + [('11:55', 999, 999, 999, 999)]
        df2 = bt.add_htf(frame(rows2, day), span=2)
        self.assertEqual(df['htf_ema'][k['11:50']], df2['htf_ema'][k['11:50']])

    def test_dev_cutoff(self):
        df = frame([('10:00', 1, 1, 1, 1)], day='2026-06-02')
        df = df[df['ts_utc'] < bt.DEV_END_UTC]
        self.assertEqual(len(df), 0)


if __name__ == '__main__':
    unittest.main()
