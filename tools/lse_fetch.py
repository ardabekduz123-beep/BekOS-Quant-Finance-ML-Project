"""London Strategic Edge v3 export helper (MICRONASDAQ100 futures). Reads LSE_API_KEY from .env; never prints it.
Usage: python tools/lse_fetch.py usage | estimate TF FROM TO | export TF FROM TO OUT.parquet
Personal-use licence: do not share downloaded data (see londonstrategicedge.com/licence)."""
import json, sys, urllib.request, urllib.parse, hashlib
from pathlib import Path
key = next(l.split('=',1)[1].strip() for l in Path('.env').read_text().splitlines() if l.startswith('LSE_API_KEY='))
BASE = 'https://download.londonstrategicedge.com/v3/'
def get(call, **q):
    req = urllib.request.Request(BASE + call + ('?' + urllib.parse.urlencode(q) if q else ''), headers={'X-API-Key': key, 'User-Agent': 'research-client'})
    try:
        with urllib.request.urlopen(req, timeout=300) as r: return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e: return e.code, dict(e.headers), e.read()
mode = sys.argv[1]
if mode == 'usage':
    s, h, b = get('usage'); d = json.loads(b); d.pop('key', None); print(s, json.dumps(d)[:600])
elif mode == 'estimate':
    s, h, b = get('estimate', market='futures', symbol='MICRONASDAQ100', timeframe=sys.argv[2], **{'from': sys.argv[3], 'to': sys.argv[4]}); print(s, b[:800].decode())
elif mode == 'export':
    tf, a, z, out = sys.argv[2:6]
    s, h, b = get('export', market='futures', symbol='MICRONASDAQ100', timeframe=tf, format='parquet', **{'from': a, 'to': z})
    if s != 200: print(s, b[:500].decode()); sys.exit(1)
    Path(out).parent.mkdir(parents=True, exist_ok=True); Path(out).write_bytes(b)
    print(s, 'rows', h.get('x-export-rows') or h.get('X-Export-Rows'), 'sha_ok', hashlib.sha256(b).hexdigest() == (h.get('x-checksum-sha256') or h.get('X-Checksum-Sha256')), len(b), 'bytes')
