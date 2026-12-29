"""A1 pipeline tests on a tiny SYNTHETIC fixture (infrastructure only; no market meaning)."""
from pathlib import Path
import sys
import tempfile
import unittest

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bekos import a1_data  # noqa: E402

# Server clock UTC+3. 2026-11-05 is a Thursday (EST, UTC-5): NY 16:58 = 21:58 UTC = 00:58 server.
BASE = int(pd.Timestamp('2026-11-06 00:57', tz='UTC').timestamp())  # server-clock epoch
HEADER = 'time_server,open,high,low,close,tick_volume,spread,real_volume\n'


def row(t, o=100.0, h=101.0, l=99.0, c=100.5, v=10, s=30):
    return f'{t},{o},{h},{l},{c},{v},{s},0\n'


def write(tmp, rows, name='x.csv'):
    p = Path(tmp) / name
    p.write_text(HEADER + ''.join(rows), encoding='utf-8')
    return p


class A1Tests(unittest.TestCase):
    def test_utc_conversion_and_known_at(self):
        with tempfile.TemporaryDirectory() as tmp:
            df = a1_data.load_mt5_csv(write(tmp, [row(BASE)]), 3, 0.01)
        self.assertEqual(df['ts_utc'][0], pd.Timestamp('2026-11-05 21:57', tz='UTC'))
        self.assertEqual(df['known_at_utc'][0], pd.Timestamp('2026-11-05 21:58', tz='UTC'))
        self.assertAlmostEqual(df['spread_price'][0], 0.30)

    def test_daily_break_is_expected_other_gap_flagged(self):
        # bars server 00:57, 00:58, 00:59 (NY 16:57-16:59), then 02:00 (NY 18:00), then 02:05 (4 missing min)
        ts = [BASE, BASE + 60, BASE + 120, BASE + 3780, BASE + 4080]
        with tempfile.TemporaryDirectory() as tmp:
            rep = a1_data.quality_report(a1_data.load_mt5_csv(write(tmp, [row(t) for t in ts]), 3, 0.01))
        self.assertEqual(rep['gaps']['daily_break'], 1)
        self.assertEqual(rep['gaps']['unexpected'], 1)
        self.assertEqual(rep['gaps_needing_review'][0]['missing_bars'], 4)

    def test_invalid_ohlc_and_missing_detected(self):
        rows = [row(BASE), row(BASE + 60, h=98.0), f'{BASE + 120},100,101,99,,10,30,0\n']
        with tempfile.TemporaryDirectory() as tmp:
            rep = a1_data.quality_report(a1_data.load_mt5_csv(write(tmp, rows), 3, 0.01))
        self.assertEqual(rep['invalid_ohlc_rows'], 1)
        self.assertEqual(rep['missing_values'], {'close': 1})
        self.assertFalse(rep['ok'])

    def test_duplicate_or_unsorted_aborts(self):
        with tempfile.TemporaryDirectory() as tmp:
            for rows in ([row(BASE), row(BASE)], [row(BASE + 60), row(BASE)]):
                with self.assertRaises(a1_data.DataError):
                    a1_data.run(write(tmp, rows), 3, 0.01, Path(tmp) / 'out')

    def test_m5_bar_known_at_and_gap(self):
        # M5: bars at server 00:45, 00:50, 00:55 (NY 16:45-16:55), then 02:00 (NY 18:00) = daily break
        b = BASE - 12 * 60
        ts = [b, b + 300, b + 600, b + 600 + 3900]
        with tempfile.TemporaryDirectory() as tmp:
            df = a1_data.load_mt5_csv(write(tmp, [row(t) for t in ts]), 3, 0.01, bar_minutes=5)
        self.assertEqual(df['known_at_utc'][0] - df['ts_utc'][0], pd.Timedelta(minutes=5))
        rep = a1_data.quality_report(df, bar_minutes=5)
        self.assertEqual(rep['gaps'], {'daily_break': 1, 'weekend': 0, 'session_close_other': 0, 'unexpected': 0})

    def test_missing_column_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'bad.csv'
            p.write_text('time_server,open\n1,2\n', encoding='utf-8')
            with self.assertRaises(a1_data.DataError):
                a1_data.load_mt5_csv(p, 3, 0.01)

    def test_same_input_same_output_bytes(self):
        rows = [row(BASE + 60 * i, c=100 + i / 10) for i in range(50)]
        with tempfile.TemporaryDirectory() as tmp:
            src = write(tmp, rows)
            m1 = a1_data.run(src, 3, 0.01, Path(tmp) / 'a')
            m2 = a1_data.run(src, 3, 0.01, Path(tmp) / 'b')
            self.assertEqual(m1['output']['sha256'], m2['output']['sha256'])
            back = pd.read_parquet(Path(tmp) / 'a' / 'x.parquet')
        self.assertEqual(len(back), 50)
        self.assertEqual(str(back['ts_utc'].dt.tz), 'UTC')


if __name__ == '__main__':
    unittest.main()
