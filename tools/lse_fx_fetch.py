"""Download 1m forex bars (LSE free plan, personal use) for v11. Reads LSE_API_KEY from .env, never prints it."""
import hashlib, io, json, sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lse_daily_fetch import api_key, get
OUT = Path('data/raw/lse_v11_fx'); RANGES = [('2016-12-03', '2021-12-01'), ('2021-12-01', '2026-12-02')]

def main():
    OUT.mkdir(parents=True, exist_ok=True); key = api_key()
    man_p = OUT / 'manifest.json'; man = json.loads(man_p.read_text()) if man_p.exists() else {}
    for sym in sys.argv[1:]:
        p = OUT / f'{sym}_1m_2016-12-03_2026-12-02.parquet'
        if not p.exists():
            parts = []
            for a, z in RANGES:
                st, hdr, body = get(key, 'export', market='forex', symbol=sym, timeframe='1m', format='parquet', **{'from': a, 'to': z})
                if st != 200: raise SystemExit(f'{sym} {a}: HTTP {st} {body[:160]!r}')
                parts.append(pd.read_parquet(io.BytesIO(body)))
            pd.concat(parts).drop_duplicates('time').sort_values('time').to_parquet(p, index=False)
        d = pd.read_parquet(p)
        man[sym] = dict(file=str(p), rows=len(d), first=str(d.time.iloc[0]), last=str(d.time.iloc[-1]), sha256=hashlib.sha256(p.read_bytes()).hexdigest())
        print(sym, man[sym], flush=True)
    man_p.write_text(json.dumps(man, indent=2))
main()
