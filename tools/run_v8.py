"""v8 runner (docs/STRATEGY_SEARCH_V8.md): --period train | validation | test --unlock"""
import argparse, hashlib, json, sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bekos import session_orb as SO
RES = ROOT / 'experiments/results'
P = dict(train=('2019-06-01', '2022-12-31'), validation=('2023-01-01', '2024-12-31'), test=('2025-01-01', '2100-01-01'))
sha = lambda p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest()[:16]

def stats(r):
    t = r[r != 0]; eq = r.cumsum()
    return dict(sessions=len(r), trades=len(t), net_R=float(r.sum()), sharpe=float(r.mean() / r.std() * np.sqrt(252)) if r.std() else -9.0,
                hit=float((t > 0).mean()), pf=float(t[t > 0].sum() / -t[t < 0].sum()), max_dd_R=float((eq - eq.cummax()).min()),
                yearly={int(y): float(g.sum()) for y, g in r.groupby(r.index.year)})

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--period', choices=list(P), required=True); ap.add_argument('--unlock', action='store_true')
    a = ap.parse_args()
    meta = dict(data={k: sha(l.path) for k, l in SO.LEGS.items()}, code={f: sha(f) for f in ('bekos/session_orb.py', 'tools/run_v8.py')})
    prev = {'validation': 'train', 'test': 'validation'}.get(a.period)
    cfgs = [f'{l}_{v}' for l in SO.LEGS for v in ('T', 'R2')]
    if prev:
        pr = json.loads((RES / f'v8_{prev}.json').read_text())
        if pr['meta'] != meta: raise SystemExit('data/code changed')
        cfgs = pr['passed']
        if a.period == 'test':
            best = {}
            for c in cfgs:
                l = c.split('_')[0]
                if l not in best or pr['results'][c]['sharpe'] > pr['results'][best[l]]['sharpe']: best[l] = c
            cfgs = list(best.values())
    if not cfgs: raise SystemExit(f'{a.period}: no candidates; not found')
    if a.period == 'test':
        if not a.unlock: raise SystemExit('locked')
        with open(RES / 'v8_test.lock', 'x') as f: f.write(json.dumps(cfgs))
    lo, hi = P[a.period]; res, passed, daily = {}, [], {}
    for c in cfgs:
        l, v = c.split('_'); leg = SO.LEGS[l]; A = SO.load(leg)
        x = SO.run(A, leg, v).loc[lo:hi]; m = stats(x.r); m['valid_share'] = float(A['full'].mean())
        m['cost_x2_sharpe'] = stats(SO.run(A, leg, v, 2.0).loc[lo:hi].r)['sharpe']
        need = dict(train=.5, validation=.3, test=.2)[a.period]
        ok = m['sharpe'] >= need and m['net_R'] > 0
        if a.period == 'train': ok = ok and sum(m['yearly'].get(y, 0) < 0 for y in (2020, 2021, 2022)) <= 1
        if ok: passed.append(c)
        res[c] = m; daily[c] = {str(k.date()): [float(p), float(w)] for k, p, w in zip(x.index, x.r, x.worst)}
        print(c, 'PASS' if ok else 'fail', json.dumps({k: (round(z, 2) if isinstance(z, float) else z) for k, z in m.items() if k != 'yearly'}), {y: round(z, 1) for y, z in m['yearly'].items()})
    (RES / f'v8_{a.period}.json').write_text(json.dumps(dict(meta=meta, results=res, passed=passed, daily=daily if a.period == 'test' else None), indent=1))
    print('passed:', passed)

if __name__ == '__main__':
    main()
