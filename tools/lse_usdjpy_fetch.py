"""Download USD/JPY 1m bars 2016-12-02 -> 2026-12-01 from London Strategic Edge (free plan, personal use) for
Strategy Search v7 (docs/STRATEGY_SEARCH_V7.md). Two exports (plan caps one export at 2.5M rows). Reads LSE_API_KEY
from .env and never prints it."""
import hashlib
import io
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lse_daily_fetch import api_key, get  # noqa: E402

OUT = Path('data/raw/lse_v7_usdjpy')
PATH = OUT / 'USD_JPY_1m_2016-12-02_2026-12-01.parquet'
RANGES = [('2016-12-02', '2021-11-30'), ('2021-11-30', '2026-12-01')]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if not PATH.exists():
        key, parts = api_key(), []
        for a, z in RANGES:
            st, hdr, body = get(key, 'export', market='forex', symbol='USD_JPY', timeframe='1m', format='parquet',
                                **{'from': a, 'to': z})
            if st != 200:
                raise SystemExit(f'{a}: HTTP {st} {body[:200]!r}')
            if hdr.get('x-checksum-sha256') not in (None, hashlib.sha256(body).hexdigest()):
                raise SystemExit('checksum mismatch')
            parts.append(pd.read_parquet(io.BytesIO(body)))
            print(a, z, len(parts[-1]), flush=True)
        df = pd.concat(parts).drop_duplicates('time').sort_values('time').reset_index(drop=True)
        df.to_parquet(PATH, index=False)
    df = pd.read_parquet(PATH)
    man = dict(symbol='USD_JPY', market='forex', timeframe='1m', file=str(PATH), rows=len(df),
               first=str(df.time.iloc[0]), last=str(df.time.iloc[-1]), columns=list(df.columns),
               sha256=hashlib.sha256(PATH.read_bytes()).hexdigest())
    (OUT / 'manifest.json').write_text(json.dumps(man, indent=2))
    print(man)


if __name__ == '__main__':
    main()
