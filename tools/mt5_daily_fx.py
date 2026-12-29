"""Read-only MT5 pull of D1 bars for the 3 FX pairs LSE could not deliver on 2026-11-27 (daily row
quota). User authorised this read-only DEMO pull on 2026-11-27. Never sends orders; uses the
terminal's existing login, reads no credentials. Writes data/raw/lse_v2_daily/forex__<SYM>.parquet in
the LSE layout (time UTC, OHLC, date = trading day) and tags the manifest entry source=mt5.

MT5 D1 bar time is server midnight; the demo server runs at a fixed UTC+3 (docs/STATUS.md,
2026-11-20 check), so the bar spans 21:00 UTC (previous day) -> 21:00 UTC and its trading date is
the server date, matching LSE's `date` convention for FX (bar opening ~21-22:00 UTC the day before).
Winter stub Saturday bars are merged into Friday (merge_saturday).
"""
import hashlib
import json
from pathlib import Path

import MetaTrader5 as mt5
import pandas as pd

OUT = Path('data/raw/lse_v2_daily')
PAIRS = {'USD_JPY': 'USDJPY', 'AUD_USD': 'AUDUSD', 'USD_CAD': 'USDCAD'}
START = pd.Timestamp('2016-11-29')
SERVER_OFFSET_H = 3


def merge_saturday(df):
    """In winter the Friday close (22:00 UTC) falls on server Saturday 01:00, leaving a stub
    Saturday bar; fold it into the preceding Friday bar (close, high, low, volume)."""
    df = df.copy()
    dow = pd.to_datetime(df['date']).dt.dayofweek
    for i in df.index[dow == 5]:
        if i == 0:
            continue
        j = i - 1
        df.loc[j, 'close'] = df.loc[i, 'close']
        df.loc[j, 'high'] = max(df.loc[j, 'high'], df.loc[i, 'high'])
        df.loc[j, 'low'] = min(df.loc[j, 'low'], df.loc[i, 'low'])
        df.loc[j, 'volume'] += df.loc[i, 'volume']
    return df[dow != 5].reset_index(drop=True)


def main():
    if not mt5.initialize():
        raise SystemExit(f'MT5 initialize failed: {mt5.last_error()}')
    got = {}
    try:
        acc = mt5.account_info()
        if acc is None:
            raise SystemExit('MT5 terminal is not logged in')
        if acc.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
            raise SystemExit('Refusing: account is not DEMO')
        for lse, sym in PAIRS.items():
            if not mt5.symbol_select(sym, True):
                raise SystemExit(f'{sym}: symbol_select failed {mt5.last_error()}')
            rates = mt5.copy_rates_from_pos(sym, mt5.TIMEFRAME_D1, 0, 4000)
            if rates is None or len(rates) == 0:
                raise SystemExit(f'{sym}: copy_rates failed {mt5.last_error()}')
            got[lse] = (sym, rates)
    finally:
        mt5.shutdown()
    manifest = json.loads((OUT / 'manifest.json').read_text())
    for lse, (sym, rates) in got.items():
        df = pd.DataFrame(rates)
        server = pd.to_datetime(df['time'], unit='s')
        df = pd.DataFrame(dict(time=(server - pd.Timedelta(hours=SERVER_OFFSET_H)).dt.tz_localize('UTC'),
                               open=df.open, high=df.high, low=df.low, close=df.close,
                               volume=df.tick_volume.astype(float), trades=0, date=server.dt.date))
        df = merge_saturday(df)
        df = df[pd.to_datetime(df.date) >= START].reset_index(drop=True)
        path = OUT / f'forex__{lse}.parquet'
        df.to_parquet(path, index=False)
        row = dict(cls='fx', market='forex', symbol=lse, name=f'{sym} (MT5 demo D1)', file=str(path),
                   source='mt5', sha256=hashlib.sha256(path.read_bytes()).hexdigest(), rows=len(df),
                   first=str(df.time.min()), last=str(df.time.max()))
        manifest = [m for m in manifest if m['symbol'] != lse] + [row]
        print(f"{lse:8} {sym} rows {len(df)} {row['first'][:10]} -> {row['last'][:10]}")
    (OUT / 'manifest.json').write_text(json.dumps(manifest, indent=1))


if __name__ == '__main__':
    main()
