"""A1 data pipeline: MT5 M1 CSV -> UTC-normalized Parquet + quality report + SHA-256 manifest.

Time semantics
- Input `time_server` = bar OPEN time on the MT5 server clock, encoded as epoch seconds.
- `ts_utc` = time_server - server_offset_hours. Fixed offset; evidence for XAUUSD on
  MT5 demo sunucusu: daily break sits at NY 17:00-18:00 both before and after the
  2026-11-01 US DST change only if the server is a fixed UTC+3 (see docs/STATUS.md).
- A bar's OHLC is known only at bar close: `known_at_utc = ts_utc + bar_minutes`.
  Signals from a bar may act no earlier than known_at_utc.

Prices: MT5 bars are BID. `spread_points` is the bar's spread field (MT5 does not state
whether it is min/last/avg within the bar -> treat as approximate).

Nothing is silently repaired: unsorted or duplicated timestamps abort; other issues are counted.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
NY = ZoneInfo('America/New_York')
REQUIRED = ('time_server', 'open', 'high', 'low', 'close', 'tick_volume', 'spread')
SCHEMA = pa.schema([
    ('ts_utc', pa.timestamp('ns', tz='UTC')),
    ('known_at_utc', pa.timestamp('ns', tz='UTC')),
    ('open', pa.float64()), ('high', pa.float64()), ('low', pa.float64()), ('close', pa.float64()),
    ('spread_points', pa.int64()), ('spread_price', pa.float64()), ('tick_volume', pa.int64()),
])


class DataError(ValueError):
    pass


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_mt5_csv(path, offset_hours, point, bar_minutes=1):
    raw = pd.read_csv(path)
    missing_cols = [c for c in REQUIRED if c not in raw.columns]
    if missing_cols:
        raise DataError(f'missing columns: {missing_cols}')
    ts = pd.to_datetime(raw['time_server'], unit='s', utc=True) - pd.Timedelta(hours=offset_hours)
    df = pd.DataFrame({
        'ts_utc': ts,
        'known_at_utc': ts + pd.Timedelta(minutes=bar_minutes),
        'open': raw['open'].astype('float64'), 'high': raw['high'].astype('float64'),
        'low': raw['low'].astype('float64'), 'close': raw['close'].astype('float64'),
        'spread_points': raw['spread'].astype('Int64'),
        'tick_volume': raw['tick_volume'].astype('Int64'),
    })
    df['spread_price'] = (df['spread_points'].astype('float64') * point).round(10)
    return df[[f.name for f in SCHEMA]]


def classify_gap(prev_utc, next_utc, bar_minutes=1):
    """Expected XAUUSD closures in NY time: daily 17:00-18:00, weekend Fri 17:00 -> Sun 18:00."""
    p, n = prev_utc.tz_convert(NY), next_utc.tz_convert(NY)
    prev_end = p + pd.Timedelta(minutes=bar_minutes)  # gap starts when the last bar closes
    if prev_end.hour == 17 and prev_end.minute == 0 and n.hour == 18 and n.minute == 0:
        if n - prev_end == pd.Timedelta(hours=1):
            return 'daily_break'
        if prev_end.weekday() == 4 and n.weekday() == 6:
            return 'weekend'
        return 'session_close_other'  # e.g. holiday closure
    return 'unexpected'


def quality_report(df, bar_minutes=1):
    ts = df['ts_utc']
    rep = {'rows': int(len(df))}
    rep['first_ts_utc'] = ts.iloc[0].isoformat() if len(df) else None
    rep['last_ts_utc'] = ts.iloc[-1].isoformat() if len(df) else None
    rep['sorted_strictly'] = bool(ts.is_monotonic_increasing and ts.is_unique)
    rep['duplicate_timestamps'] = int(ts.duplicated().sum())
    rep['missing_values'] = {c: int(v) for c, v in df.isna().sum().items() if v}
    o, h, l, c = df['open'], df['high'], df['low'], df['close']
    bad = (h < l) | (h < o) | (h < c) | (l > o) | (l > c) | (df[['open', 'high', 'low', 'close']] <= 0).any(axis=1)
    rep['invalid_ohlc_rows'] = int(bad.sum())
    rep['invalid_ohlc_first'] = [t.isoformat() for t in ts[bad].head(5)]
    rep['negative_spread_rows'] = int((df['spread_points'] < 0).sum())
    rep['zero_tick_volume_rows'] = int((df['tick_volume'] == 0).sum())
    sp = df['spread_points'].astype('float64')
    rep['spread_points'] = {'min': float(sp.min()), 'median': float(sp.median()),
                            'p95': float(sp.quantile(0.95)), 'max': float(sp.max())} if len(df) else {}
    d = ts.diff()
    bar = pd.Timedelta(minutes=bar_minutes)
    idx = d[d > bar].index
    gaps = {'daily_break': 0, 'weekend': 0, 'session_close_other': 0, 'unexpected': 0}
    unexpected = []
    for i in idx:
        kind = classify_gap(ts[i - 1], ts[i], bar_minutes)
        gaps[kind] += 1
        if kind != 'daily_break' and kind != 'weekend':
            unexpected.append({'kind': kind, 'from_utc': ts[i - 1].isoformat(), 'to_utc': ts[i].isoformat(),
                               'missing_bars': int(d[i] / bar) - 1})
    rep['gaps'] = gaps
    rep['gaps_needing_review'] = unexpected
    rep['ok'] = bool(rep['sorted_strictly'] and not rep['missing_values'] and rep['invalid_ohlc_rows'] == 0
                     and rep['negative_spread_rows'] == 0)
    return rep


def write_parquet(df, path):
    table = pa.Table.from_pandas(df, schema=SCHEMA, preserve_index=False).replace_schema_metadata(None)
    pq.write_table(table, path, compression='zstd', use_dictionary=False, write_statistics=True)


def run(input_csv, offset_hours, point, out_dir, bar_minutes=1):
    input_csv, out_dir = Path(input_csv), Path(out_dir)
    df = load_mt5_csv(input_csv, offset_hours, point, bar_minutes)
    rep = quality_report(df, bar_minutes)
    if not rep['sorted_strictly']:
        raise DataError(f'timestamps not strictly increasing (duplicates={rep["duplicate_timestamps"]}); refusing to guess order')
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f'{input_csv.stem}.parquet'
    write_parquet(df, out)
    manifest = {
        'stage': 'A1',
        'input': {'path': input_csv.as_posix(), 'sha256': sha256_file(input_csv)},
        'output': {'path': out.as_posix(), 'sha256': sha256_file(out), 'schema': str(SCHEMA)},
        'params': {'server_offset_hours': offset_hours, 'point': point, 'bar_minutes': bar_minutes,
                   'timestamp': 'ts_utc = bar open (UTC); known_at_utc = bar close (ts_utc + bar_minutes)', 'price_side': 'BID'},
        'code': {'module': 'bekos/a1_data.py', 'sha256': sha256_file(Path(__file__))},
        'versions': {'pandas': pd.__version__, 'pyarrow': pa.__version__},
        'quality': rep,
    }
    # manifest is the run record; created_utc is the only non-deterministic field and is excluded from hashes
    manifest['created_utc'] = datetime.now(timezone.utc).isoformat()
    (out_dir / f'{input_csv.stem}.manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return manifest


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('input_csv')
    ap.add_argument('--offset-hours', type=float, help='server - UTC; default: value in the input .json sidecar')
    ap.add_argument('--point', type=float, help='default: value in the input .json sidecar')
    ap.add_argument('--out-dir', default=str(ROOT / 'data' / 'processed'))
    a = ap.parse_args()
    side = Path(a.input_csv).with_suffix('.json')
    meta = json.loads(side.read_text(encoding='utf-8')) if side.is_file() else {}
    offset = a.offset_hours if a.offset_hours is not None else meta.get('server_offset_hours_measured')
    point = a.point if a.point is not None else meta.get('point')
    if offset is None or point is None:
        raise SystemExit('offset-hours and point required (no sidecar values)')
    m = run(a.input_csv, offset, point, a.out_dir, int(meta.get('bar_minutes', 1)))
    q = m['quality']
    print(json.dumps({'ok': q['ok'], 'rows': q['rows'], 'first': q['first_ts_utc'], 'last': q['last_ts_utc'],
                      'gaps': q['gaps'], 'invalid_ohlc': q['invalid_ohlc_rows'], 'spread_points': q['spread_points'],
                      'output_sha256': m['output']['sha256']}, indent=1))
    for g in q['gaps_needing_review']:
        print('REVIEW gap:', g)


if __name__ == '__main__':
    main()
