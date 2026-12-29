"""v9 Midday Continuation, one locked run (docs/STRATEGY_SEARCH_V9.md)."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'experiments')]
from bekos import session_orb as SO
MN = 'data/derived/lse_mnq_m5_lab_input_2019-05_2026-11.csv'
NQ = 'data/derived/lse_nq_m5_2016-11_2019-05.csv'

def run(path, mult=1.0):
    A = SO.load(SO.Leg(path, 570, 6, 30, 78, 0.25, 2.0))
    cost = mult * (0.75 / 2 + 0.5)
    idx = np.flatnonzero(A['full']); rng = (A['high'].max(1) - A['low'].min(1)); rows = []
    for k in range(20, len(idx)):
        d = idx[k]; adr = rng[idx[k - 20:k]].mean()
        O, H, L, C = (A[x][d] for x in ('open', 'high', 'low', 'close'))
        mv = C[11] - O[0]
        if abs(mv) < .2 * adr:
            rows.append((A['days'][d], 0., 0., 0.)); continue
        s = 1 if mv > 0 else -1; e = O[12]; stop = e - s * adr; x = None; mae = 0.
        for b in range(12, 77):
            adv = L[b] if s == 1 else H[b]
            if s * (adv - stop) <= 0:
                x = stop if s * (O[b] - stop) > 0 else O[b]; break
            mae = min(mae, s * (adv - e))
        if x is None: x = C[76]
        p = s * (x - e); net = p - 2 * cost
        rows.append((A['days'][d], net / e, net * 2, min(net, min(mae, p) - cost) * 2))
    return pd.DataFrame(rows, columns=['day', 'ret', 'usd', 'worst']).set_index('day')

def st(x):
    r = x.ret; t = r[r != 0]; eq = x.usd.cumsum()
    return dict(days=len(r), trades=len(t), sharpe=round(r.mean() / r.std() * 252 ** .5, 2), sum_ret=round(r.sum(), 3), hit=round((t > 0).mean(), 3),
                pf=round(t[t > 0].sum() / -t[t < 0].sum(), 2), usd=round(x.usd.sum()), dd_usd=round((eq - eq.cummax()).min()),
                yearly={int(y): round(g.sum() * 100, 1) for y, g in r.groupby(r.index.year)})

def main():
    with open(ROOT / 'experiments/results/v9.lock', 'x') as f: f.write('run')
    out = {}
    for m in (1., 2.):
        x = pd.concat([run(NQ, m).loc['2016-12-05':'2019-05-03'], run(MN, m).loc['2019-05-04':]])
        out[f'x{m:.0f}'] = dict(primary=st(x[:'2021-10-31']), vendor_period=st(x['2021-11-01':]))
        if m == 1.: base = x
    p = out['x1']['primary']
    out['passed'] = bool(p['sharpe'] >= .5 and p['sum_ret'] > 0 and sum(p['yearly'].get(y, 0) < 0 for y in range(2017, 2022)) <= 1)
    if out['passed']:
        import n2_bem_sizing as Z
        dv = base[base.usd != 0].rename(columns={'worst': 'worst1', 'usd': 'real1'}).reset_index()
        out['bem'] = {}
        for lab, q in (('primary', dv[dv.day <= '2021-10-31']), ('vendor_period', dv[dv.day > '2021-10-31'])):
            for n in (1, 2, 3, 4):
                r = Z.run_all(q.reset_index(drop=True), Z.fixed(n), start='2016-12-05')
                ok = r[r.status == 'passed']
                out['bem'][f'{lab}_{n}'] = dict(starts=len(r), pass_rate=round(len(ok) / len(r), 3), breach=round((r.status == 'breached').mean(), 3), median=float(ok.days.median()) if len(ok) else None)
    (ROOT / 'experiments/results/v9_midday.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
main()
