"""Download the Strategy Search v2 universe (docs/STRATEGY_SEARCH_V2.md section 2.1) as daily bars
from London Strategic Edge v3 (free plan, personal use). Reads LSE_API_KEY from .env and never
prints it. Writes data/raw/lse_v2_daily/<market>__<symbol>.parquet and a manifest with SHA-256,
row counts, first/last timestamps and the catalogue name of every series.

    .venv/Scripts/python tools/lse_daily_fetch.py [--from 2016-11-01] [--to 2026-11-27]
"""
import argparse
import hashlib
import io
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

BASE = 'https://download.londonstrategicedge.com/v3/'
OUT = Path('data/raw/lse_v2_daily')

# (asset class, LSE market, LSE symbol) -- locked by the v2 pre-registration
UNIVERSE = [
    ('equity', 'indices', 'SPX'), ('equity', 'indices', 'NDX'), ('equity', 'indices', 'RUT'),
    ('equity', 'indices', 'BUK100P'), ('equity', 'indices', 'BDE40P'), ('equity', 'indices', 'BEZ50P'),
    ('bond', 'futures', 'US2Y'), ('bond', 'futures', 'US5Y'), ('bond', 'futures', 'US10Y'), ('bond', 'futures', 'US30Y'),
    ('fx', 'forex', 'EUR_USD'), ('fx', 'forex', 'GBP_USD'), ('fx', 'forex', 'USD_JPY'),
    ('fx', 'forex', 'AUD_USD'), ('fx', 'forex', 'USD_CAD'),
    ('metal', 'commodities', 'XAU/USD'), ('metal', 'commodities', 'XAG/USD'),
    ('metal', 'commodities', 'XCU/USD'), ('metal', 'commodities', 'XPT/USD'),
    ('energy', 'commodities', 'BCO/USD'), ('energy', 'commodities', 'WTICO/USD'), ('energy', 'commodities', 'NATGAS/USD'),
    ('ag', 'commodities', 'CORN/USD'), ('ag', 'commodities', 'WHEAT/USD'),
    ('ag', 'commodities', 'SOYBN/USD'), ('ag', 'commodities', 'SUGAR/USD'),
    ('crypto', 'crypto', 'BTCUSDT'), ('crypto', 'crypto', 'ETHUSDT'),
]


def api_key():
    for line in Path('.env').read_text().splitlines():
        if line.startswith('LSE_API_KEY='):
            return line.split('=', 1)[1].strip()
    raise SystemExit('LSE_API_KEY missing in .env')


def get(key, call, **q):
    req = urllib.request.Request(BASE + call + '?' + urllib.parse.urlencode(q),
                                 headers={'X-API-Key': key, 'User-Agent': 'research-client'})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read()
    except urllib.error.HTTPError as e:
        return e.code, {}, e.read()


def fname(market, symbol):
    return f"{market}__{symbol.replace('/', '-')}.parquet"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--from', dest='a', default='2016-11-01')
    ap.add_argument('--to', dest='z', default='2026-11-27')
    args = ap.parse_args()
    key = api_key()
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = []
    for cls, market, sym in UNIVERSE:
        path = OUT / fname(market, sym)
        st, _, body = get(key, 'pairs', market=market, q=sym, limit=20)
        name = None
        if st == 200:
            for p in json.loads(body)['pairs']:
                if p['symbol'] == sym:
                    name = p['name']
        if not path.exists():
            st, hdr, body = get(key, 'export', market=market, symbol=sym, timeframe='1d', format='parquet',
                                **{'from': args.a, 'to': args.z})
            if st == 413:  # plan row cap counts the 1m rows behind the daily bars: split in two halves
                mid = '2021-11-29'
                parts = []
                for a, z in ((args.a, mid), (mid, args.z)):
                    st, hdr, b = get(key, 'export', market=market, symbol=sym, timeframe='1d', format='parquet',
                                     **{'from': a, 'to': z})
                    if st != 200:
                        break
                    if hdr.get('x-checksum-sha256') not in (None, hashlib.sha256(b).hexdigest()):
                        raise SystemExit(f'{sym}: checksum mismatch')
                    parts.append(pd.read_parquet(io.BytesIO(b)))
                    time.sleep(1.2)
                if st == 200:
                    df = pd.concat(parts).drop_duplicates('time').sort_values('time').reset_index(drop=True)
                    buf = io.BytesIO(); df.to_parquet(buf, index=False); body = buf.getvalue()
                    hdr = {}
            if st != 200:
                print(f'{sym:12} HTTP {st} {body[:200]!r}')
                manifest.append(dict(cls=cls, market=market, symbol=sym, name=name, error=f'HTTP {st}'))
                continue
            ok = hdr.get('x-checksum-sha256') in (None, hashlib.sha256(body).hexdigest())
            if not ok:
                raise SystemExit(f'{sym}: checksum mismatch')
            path.write_bytes(body)
            time.sleep(1.2)
        raw = path.read_bytes()
        df = pd.read_parquet(io.BytesIO(raw))
        row = dict(cls=cls, market=market, symbol=sym, name=name, file=str(path),
                   sha256=hashlib.sha256(raw).hexdigest(), rows=len(df),
                   first=str(df['time'].min()), last=str(df['time'].max()))
        manifest.append(row)
        print(f"{sym:12} {cls:7} rows {len(df):5} {row['first'][:10]} -> {row['last'][:10]}  {name}")
    (OUT / 'manifest.json').write_text(json.dumps(manifest, indent=1))


if __name__ == '__main__':
    main()
