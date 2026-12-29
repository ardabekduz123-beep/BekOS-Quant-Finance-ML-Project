"""Download NASDAQ100 (E-mini NQ) 5m bars 2009-11-01 -> 2016-11-30 from London Strategic Edge (free plan)
for the pre-registered 2010-2016 out-of-sample test (docs/STATUS.md, 2026-12-03). Reads LSE_API_KEY from .env
and never prints it. Writes the parquet, a replay-ready CSV and a manifest with SHA-256.
Personal-use licence: do not share downloaded data.
"""
import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lse_daily_fetch import api_key, get  # noqa: E402

OUT = Path('data/raw/lse_oos_nq_2009_2016')
RAW = OUT / 'NASDAQ100_5m_2009-11-01_2016-11-30.parquet'
CSV = Path('data/derived/lse_nq_m5_2009-11_2016-11.csv')


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if not RAW.exists():
        st, hdr, body = get(api_key(), 'export', market='futures', symbol='NASDAQ100', timeframe='5m',
                            format='parquet', **{'from': '2009-11-01', 'to': '2016-11-30'})
        if st != 200:
            raise SystemExit(f'HTTP {st}: {body[:200]!r}')
        if hdr.get('x-checksum-sha256') not in (None, hashlib.sha256(body).hexdigest()):
            raise SystemExit('checksum mismatch')
        RAW.write_bytes(body)
    df = pd.read_parquet(RAW)
    t = pd.to_datetime(df['time'], utc=True)
    out = pd.DataFrame({'ts_utc': t.dt.strftime('%Y-%m-%dT%H:%M:%SZ'), 'open': df['open'], 'high': df['high'],
                        'low': df['low'], 'close': df['close']}).drop_duplicates('ts_utc').sort_values('ts_utc')
    CSV.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(CSV, index=False)
    man = dict(symbol='NASDAQ100', market='futures', timeframe='5m', rows=len(out), first=out.ts_utc.iloc[0],
               last=out.ts_utc.iloc[-1], raw_sha256=hashlib.sha256(RAW.read_bytes()).hexdigest(),
               csv_sha256=hashlib.sha256(CSV.read_bytes()).hexdigest())
    (OUT / 'manifest.json').write_text(json.dumps(man, indent=2))
    print(man)


if __name__ == '__main__':
    main()
