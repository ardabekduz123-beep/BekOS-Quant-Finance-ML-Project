"""Read-only MT5 data pull: bars (M1/M5/M15/H1) for one symbol -> data/raw/ CSV + JSON sidecar.

Never sends orders. Uses the terminal's existing login; no credentials are read or stored.
Bar 'time' is MT5 server time encoded as epoch; it is saved unchanged (column time_server)
together with the measured server offset. UTC normalization belongs to the A1 loader.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time

import MetaTrader5 as mt5

ROOT = Path(__file__).resolve().parents[1]
TIMEFRAMES = {'M1': (mt5.TIMEFRAME_M1, 1), 'M5': (mt5.TIMEFRAME_M5, 5), 'M15': (mt5.TIMEFRAME_M15, 15), 'H1': (mt5.TIMEFRAME_H1, 60)}


def measure_offset_hours(symbol):
    """Server offset = last tick time (server clock as epoch) - real UTC now, rounded to 0.5 h."""
    tick = mt5.symbol_info_tick(symbol)
    if tick is None or tick.time == 0:
        return None
    return round((tick.time - time.time()) / 1800) / 2


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--symbol', default='XAUUSD')
    p.add_argument('--timeframe', default='M1', choices=sorted(TIMEFRAMES))
    p.add_argument('--bars', type=int, default=50000, help='Most recent bars (terminal max bars - 1 at most)')
    args = p.parse_args()

    if not mt5.initialize():
        raise SystemExit(f'MT5 initialize failed: {mt5.last_error()}')
    try:
        account = mt5.account_info()
        if account is None:
            raise SystemExit('MT5 terminal is not logged in')
        if account.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
            raise SystemExit('Refusing: account is not DEMO (user authorized demo read-only only)')
        if not mt5.symbol_select(args.symbol, True):
            raise SystemExit(f'symbol_select failed: {mt5.last_error()}')
        time.sleep(2)  # let the first quote arrive after selecting
        offset = measure_offset_hours(args.symbol)
        info = mt5.symbol_info(args.symbol)
        rates = mt5.copy_rates_from_pos(args.symbol, TIMEFRAMES[args.timeframe][0], 0, args.bars)
        if rates is None or len(rates) == 0:
            raise SystemExit(f'copy_rates_from_pos failed: {mt5.last_error()}')
        pulled_at = datetime.now(timezone.utc)
        server = account.server
    finally:
        mt5.shutdown()

    out_dir = ROOT / 'data' / 'raw'
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f'mt5_{args.symbol}_{args.timeframe}_{pulled_at:%Y%m%dT%H%M%SZ}'
    csv_path = out_dir / f'{stem}.csv'
    cols = rates.dtype.names  # time, open, high, low, close, tick_volume, spread, real_volume
    with csv_path.open('w', encoding='utf-8', newline='') as f:
        f.write(','.join(('time_server' if c == 'time' else c) for c in cols) + '\n')
        for row in rates:
            f.write(','.join(str(row[c].item()) for c in cols) + '\n')
    sha = hashlib.sha256(csv_path.read_bytes()).hexdigest()
    meta = {
        'source': 'MetaTrader5 copy_rates_from_pos (read-only)',
        'server': server,
        'account_mode': 'demo',
        'symbol': args.symbol,
        'timeframe': args.timeframe,
        'bar_minutes': TIMEFRAMES[args.timeframe][1],
        'bars': int(len(rates)),
        'first_time_server': int(rates[0]['time']),
        'last_time_server': int(rates[-1]['time']),
        'server_offset_hours_measured': offset,
        'server_offset_note': 'measured once at pull time; DST behaviour unverified',
        'bar_price_side': 'MT5 bars are built from BID; spread column is in points',
        'contract_size': info.trade_contract_size,
        'point': info.point,
        'digits': info.digits,
        'pulled_at_utc': pulled_at.isoformat(),
        'mt5_package': mt5.__version__,
        'sha256': sha,
    }
    csv_path.with_suffix('.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')
    print(json.dumps({k: meta[k] for k in ('bars', 'server_offset_hours_measured', 'sha256')}))
    print(csv_path)


if __name__ == '__main__':
    main()
