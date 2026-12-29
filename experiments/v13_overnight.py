"""v13 overnight drift 02:00-03:00 ET after down RTH days, one locked run (docs/STRATEGY_SEARCH_V13.md)."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'experiments')]
SRC = (('data/derived/lse_nq_m5_2016-11_2019-05.csv', None, '2019-05-03'), ('data/derived/lse_mnq_m5_lab_input_2019-05_2026-11.csv', '2019-05-04', None))

def bars():
    out = []
    for p, a, z in SRC:
        d = pd.read_csv(ROOT / p, usecols=['ts_utc', 'open', 'high', 'low', 'close'])
        d.index = pd.to_datetime(d.ts_utc, utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None)
        out.append(d.sort_index().loc[a:z])
    return pd.concat(out)

def run(b, cond, mult=1.0):
    hm = b.index.strftime('%H:%M'); cost = mult * (0.75 / 2 + 0.5)
    rth = b[(hm >= '09:30') & (hm < '16:00')]; g = rth.groupby(rth.index.normalize())
    day = pd.DataFrame(dict(n=g.size(), o=g.open.first(), c=g.close.last())); day = day[day.n == 78]
    ret = day.c / day.o - 1
    win = b[(hm >= '02:00') & (hm < '03:00')]; rows = []
    for d, w in win.groupby(win.index.normalize()):
        if len(w) != 12: continue
        prev = ret[ret.index < d]
        if prev.empty or (d - prev.index[-1]).days > 4: continue
        if cond and prev.iat[-1] >= 0: continue
        e, x = w.open.iat[0], w.close.iat[-1]; p = x - e
        rows.append((d, (p - 2 * cost) * 2, min((w.low.min() - e) - cost, p - 2 * cost) * 2, (p - 2 * cost) / e))
    return pd.DataFrame(rows, columns=['day', 'real1', 'worst1', 'ret']).set_index('day').loc['2016-12-01':]

def st(x):
    u = x.real1; eq = u.cumsum()
    return dict(n=len(u), usd=round(u.sum()), mean=round(u.mean(), 2), t=round(u.mean() / u.std() * len(u) ** .5, 2), hit=round((u > 0).mean(), 3),
                dd=round((eq - eq.cummax().clip(lower=0)).min()), yearly={int(y): round(g.real1.sum()) for y, g in x.groupby(x.index.year)})

def main():
    with open(ROOT / 'experiments/results/v13.lock', 'x') as f: f.write('run')
    b = bars(); out = {}
    for name, cond in (('A_after_down', True), ('B_every_day', False)):
        x, x2 = run(b, cond), run(b, cond, 2.0)
        out[name] = dict(all=st(x), early=st(x[:'2020-12-31']), late=st(x['2021-01-01':]), cost_x2=st(x2))
        out[name]['gross_mean_usd'] = round(x.real1.mean() + 2 * (0.75 / 2 + 0.5) * 2, 2)
        if cond: A = x
    a = out['A_after_down']
    out['passed'] = bool(a['early']['usd'] > 0 and a['late']['usd'] > 0 and a['all']['t'] >= 2 and a['cost_x2']['usd'] > 0)
    (ROOT / 'experiments/results/v13_overnight.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
main()
