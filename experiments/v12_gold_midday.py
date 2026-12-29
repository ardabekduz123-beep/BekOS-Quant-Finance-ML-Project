"""v12 gold 11:00-14:00 ET long, one locked run (docs/STRATEGY_SEARCH_V12.md)."""
import json, sys, warnings
from pathlib import Path
import numpy as np, pandas as pd
warnings.filterwarnings('ignore')
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'experiments')]
PV, TICK = 10.0, 0.10

def run(mult=1.0):
    d = pd.read_parquet(ROOT / 'data/raw/lse_v5_5m/GOLD_5m_2019-05_2026-11.parquet', columns=['time', 'open', 'high', 'low', 'close'])
    d.index = pd.to_datetime(d.time, utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None)
    hm = d.index.strftime('%H:%M'); w = d[(hm >= '11:00') & (hm < '14:00')]
    cost = mult * (0.75 + 2 * TICK * PV); rows = []
    for day, g in w.groupby(w.index.normalize()):
        if len(g) != 36 or g.index[0].strftime('%H:%M') != '11:00': continue
        e, x = g.open.iat[0], g.close.iat[-1]
        usd = (x - e) * PV - 2 * cost
        rows.append((day, usd, min((g.low.min() - e) * PV - cost, usd), (x - e) / e - 2 * cost / (e * PV)))
    return pd.DataFrame(rows, columns=['day', 'real1', 'worst1', 'ret']).set_index('day').loc['2019-06-01':]

def st(x):
    u = x.real1; eq = u.cumsum()
    return dict(n=len(u), usd=round(u.sum()), mean=round(u.mean(), 2), t=round(u.mean() / u.std() * len(u) ** .5, 2), hit=round((u > 0).mean(), 3),
                dd=round((eq - eq.cummax().clip(lower=0)).min()), sharpe_ann=round(x.ret.mean() / x.ret.std() * 252 ** .5, 2),
                yearly={int(y): round(g.real1.sum()) for y, g in x.groupby(x.index.year)})

def main():
    with open(ROOT / 'experiments/results/v12.lock', 'x') as f: f.write('run')
    a, b = run(1.0), run(2.0)
    out = dict(all=st(a), early=st(a[:'2022-12-31']), late=st(a['2023-01-01':]), cost_x2=st(b))
    out['passed'] = bool(out['all']['mean'] > 0 and out['all']['t'] >= 2 and out['early']['usd'] > 0 and out['late']['usd'] > 0 and out['cost_x2']['usd'] > 0)
    if out['passed']:
        import n2_bem_sizing as Z
        ns = {'__file__': str(ROOT / 'experiments/one_only_vs_classic.py')}
        exec((ROOT / 'experiments/one_only_vs_classic.py').read_text().split('\nEND =')[0], ns)
        mid = ns['mid']; out['corr_mid'] = round(pd.concat([a.real1, mid.real1], axis=1).fillna(0).corr().iat[0, 1], 3)
        out['bem'] = {}
        for lab, parts in (('gold1', [a[['real1', 'worst1']]]), ('gold2', [a[['real1', 'worst1']] * 2]), ('mid1_gold1', [mid, a[['real1', 'worst1']]]), ('mid1_gold2', [mid, a[['real1', 'worst1']] * 2])):
            dv = pd.concat(parts).groupby(level=0).sum().sort_index().rename_axis('day').reset_index()
            for prog, f in (('Classic', lambda i: Z.simulate(dv, i, Z.fixed(1))), ('OneOnly', lambda i: ns['one_only'](dv, i))):
                r = pd.DataFrame([(dv.day[i], *f(i)) for i in range(len(dv))], columns=['s', 'st', 'why', 'd'])
                q = r[r.s <= pd.Timestamp('2025-11-20')]; ok = q[q.st == 'passed']
                out['bem'][f'{lab}_{prog}'] = dict(n=len(q), pass_1y=round(float((ok.d <= 365).sum() / len(q)), 3), breach=round(float((q.st == 'breached').mean()), 3), median=float(ok.d.median()) if len(ok) else None)
    (ROOT / 'experiments/results/v12_gold_midday.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
main()
