"""Download 5m futures bars for Strategy Search v5 from London Strategic Edge (free plan, personal use).
Each symbol is fetched in two date ranges (the plan caps one export at 2.5M underlying 1m rows) and
merged. Reads LSE_API_KEY from .env and never prints it. Skips symbols already on disk.

    .venv/Scripts/python tools/lse_intraday_fetch.py SP500 GOLD CRUDEOIL US10Y
"""
import hashlib
import io
import json
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lse_daily_fetch import api_key, get  # noqa: E402

OUT = Path('data/raw/lse_v5_5m')
RANGES = [('2019-05-01', '2023-01-01'), ('2023-01-01', '2026-11-28')]


def fetch(key, sym):
    path = OUT / f'{sym}_5m_2019-05_2026-11.parquet'
    if path.exists():
        return path, 'cached'
    parts = []
    for a, z in RANGES:
        for attempt in range(4):
            st, hdr, body = get(key, 'export', market='futures', symbol=sym, timeframe='5m', format='parquet',
                                **{'from': a, 'to': z})
            if st == 200:
                break
            print(f'{sym} {a}: HTTP {st} {body[:160]!r}', flush=True)
            if st in (403, 413) or b'rows-exhausted' in body:
                return None, f'HTTP {st}'
            time.sleep(20)
        if st != 200:
            return None, f'HTTP {st}'
        if hdr.get('x-checksum-sha256') not in (None, hashlib.sha256(body).hexdigest()):
            raise SystemExit(f'{sym}: checksum mismatch')
        parts.append(pd.read_parquet(io.BytesIO(body)))
        time.sleep(2)
    df = pd.concat(parts).drop_duplicates('time').sort_values('time').reset_index(drop=True)
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    return path, 'downloaded'


def main():
    key = api_key()
    man_path = OUT / 'manifest.json'
    manifest = json.loads(man_path.read_text()) if man_path.exists() else {}
    for sym in sys.argv[1:]:
        path, status = fetch(key, sym)
        if path is None:
            print(sym, 'FAILED', status)
            continue
        df = pd.read_parquet(path)
        manifest[sym] = dict(file=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest(), rows=len(df),
                             first=str(df['time'].min()), last=str(df['time'].max()))
        print(sym, status, manifest[sym]['rows'], manifest[sym]['first'][:16], '->', manifest[sym]['last'][:16],
              flush=True)
        man_path.write_text(json.dumps(manifest, indent=1))


if __name__ == '__main__':
    main()
