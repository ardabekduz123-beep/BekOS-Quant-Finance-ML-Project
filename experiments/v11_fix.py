"""v11 London fix reversal, one locked run (docs/STRATEGY_SEARCH_V11.md)."""
import json
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[1]; D = ROOT / 'data/raw/lse_v11_fx'

def trades(sym):
    d = pd.read_parquet(D / f'{sym}_1m_2016-12-03_2026-12-02.parquet', columns=['time', 'open'])
    t = pd.to_datetime(d.time, utc=True).dt.tz_convert('Europe/London').dt.tz_localize(None)
    o = pd.Series(d.open.to_numpy(), index=t)
    days = sorted(set(o.index[o.index.strftime('%H:%M') == '16:00'].normalize()))
    rows = []
    for day in days:
        try: a, f, x = (o.at[day + pd.Timedelta(minutes=m)] for m in (955, 960, 965))
        except KeyError: continue
        pre = f - a
        if pre == 0: continue
        side = 1 if pre < 0 else -1
        rows.append((day, side * (x - f) / 1e-4))
    r = pd.DataFrame(rows, columns=['day', 'pips']).set_index('day')
    me = r.groupby(r.index.to_period('M')).tail(1).index
    r['eom'] = r.index.isin(me); r['sym'] = sym
    return r

def st(p):
    return dict(n=len(p), mean=round(p.mean(), 3), t=round(p.mean() / p.std() * len(p) ** .5, 2), hit=round((p > 0).mean(), 3))

def main():
    with open(ROOT / 'experiments/results/v11.lock', 'x') as f: f.write('run')
    R = pd.concat([trades(s) for s in ('AUD_USD', 'USD_CAD', 'EUR_GBP')])
    out = {}
    for name, sel in (('eom', R.eom), ('intra', ~R.eom)):
        g = R[sel]; res = {}
        for c in (1.1, 2.2):
            net = g.pips - c
            res[f'cost{c}'] = dict(all=st(net), early=st(net[net.index < '2022-01-01']), late=st(net[net.index >= '2022-01-01']),
                                   by_pair={s: st(net[g.sym == s]) for s in g.sym.unique()})
        res['gross'] = st(g.pips)
        a = res['cost1.1']
        res['passed'] = bool(a['all']['mean'] > 0 and a['all']['t'] >= 2 and res['cost2.2']['all']['mean'] > 0 and a['early']['mean'] > 0 and a['late']['mean'] > 0)
        out[name] = res
    (ROOT / 'experiments/results/v11_fix.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
main()
