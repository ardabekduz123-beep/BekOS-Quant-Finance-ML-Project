"""v10 turn-of-the-month, one locked run (docs/STRATEGY_SEARCH_V10.md)."""
import json, sys, warnings
from pathlib import Path
import numpy as np, pandas as pd
warnings.filterwarnings('ignore')
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'experiments')]
SRC = {'NQ': ('data/derived/lse_nq_m5_2016-11_2019-05.csv', None, '2019-05-03'), 'MNQ': ('data/derived/lse_mnq_m5_lab_input_2019-05_2026-11.csv', '2019-05-06', None)}

def bars():
    out = []
    for p, a, z in SRC.values():
        d = pd.read_csv(ROOT / p, usecols=['ts_utc', 'open', 'high', 'low', 'close'])
        d['et'] = pd.to_datetime(d.ts_utc, utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None)
        d = d.set_index('et').sort_index()
        out.append(d.loc[a:z] if (a or z) else d)
    return pd.concat(out)

def trades(b, mult=1.0):
    hm = b.index.strftime('%H:%M'); rth = b[(hm >= '09:30') & (hm < '16:00')]
    cnt = rth.groupby(rth.index.date).size(); full = pd.to_datetime(cnt[cnt == 78].index)
    cost = mult * (0.75 / 2 + 0.5); rows = []
    months = pd.Series(full, index=full).groupby(full.to_period('M'))
    per = list(months.groups)
    for i in range(len(per) - 1):
        d0 = months.get_group(per[i]).iloc[-1]; nxt = months.get_group(per[i + 1])
        if len(nxt) < 3: continue
        d3 = nxt.iloc[2]
        t0, t1 = d0 + pd.Timedelta('15:55:00'), d3 + pd.Timedelta('15:55:00')
        if t0 not in b.index or t1 not in b.index: continue
        w = b.loc[t0:t1]; e, x = w.open.iat[0], w.close.iat[-1]
        jump = (w.open / w.close.shift()).iloc[1:].sub(1).abs().max()
        if jump > 0.006 and w.index[(w.open / w.close.shift()).sub(1).abs().argmax()].strftime('%H:%M') == '18:00' and w.index[0].month in (3, 6, 9, 12):
            continue
        pts = x - e
        days = {}
        for day, g in w.groupby(((w.index + pd.Timedelta('2h')) + pd.Timedelta('4h')).date):
            days[pd.Timestamp(day)] = (g.low.min() - e) * 2 - cost * 2
        rows.append(dict(entry=d0, exit=d3, usd=(pts - 2 * cost) * 2, ret=(pts - 2 * cost) / e, mae=(w.low.min() - e) * 2, days=days))
    return rows

def stats(t):
    r = pd.Series([x['ret'] for x in t]); u = pd.Series([x['usd'] for x in t]); eq = u.cumsum()
    return dict(n=len(t), usd=round(u.sum()), mean_usd=round(u.mean(), 1), t=round(r.mean() / r.std() * len(r) ** .5, 2), hit=round((u > 0).mean(), 3),
                pf=round(u[u > 0].sum() / -u[u < 0].sum(), 2), dd_usd=round((eq - eq.cummax().clip(lower=0)).min()), worst_mae=round(min(x['mae'] for x in t)))

def main():
    with open(ROOT / 'experiments/results/v10.lock', 'x') as f: f.write('run')
    b = bars(); out = {}
    for m in (1.0, 2.0):
        t = [x for x in trades(b, m) if x['entry'] >= pd.Timestamp('2016-12-01')]
        A = [x for x in t if x['exit'] <= pd.Timestamp('2021-06-30')]; B = [x for x in t if x['entry'] >= pd.Timestamp('2021-06-28')]
        out[f'x{m:.0f}'] = dict(all=stats(t), A=stats(A), B=stats(B), yearly={int(y): round(sum(x['usd'] for x in t if x['exit'].year == y)) for y in range(2016, 2027)})
        if m == 1.0: base = t
    o = out['x1']; out['passed'] = bool(o['A']['usd'] > 0 and o['B']['usd'] > 0 and o['all']['t'] >= 1.5 and out['x2']['all']['usd'] > 0)
    if out['passed']:
        import n2_bem_sizing as Z
        ns = {'__file__': str(ROOT / 'experiments/one_only_vs_classic.py')}
        exec((ROOT / 'experiments/one_only_vs_classic.py').read_text().split('\nEND =')[0], ns)
        tom = []
        for x in base:
            ks = sorted(x['days'])
            for k in ks: tom.append((k, 0.0 if k != ks[-1] else x['usd'], min(x['days'][k], 0.0) if k != ks[-1] else min(x['days'][k], x['usd'])))
        tom = pd.DataFrame(tom, columns=['day', 'real1', 'worst1']).groupby('day').agg(real1=('real1', 'sum'), worst1=('worst1', 'min'))
        mid = ns['mid']; out['corr_mid'] = round(pd.concat([tom.real1, mid.real1], axis=1).fillna(0).corr().iat[0, 1], 3)
        out['bem'] = {}
        for lab, parts in (('tom1', [tom]), ('tom2', [tom * 2]), ('mid1_tom1', [mid, tom]), ('mid1_tom2', [mid, tom * 2])):
            dv = pd.concat(parts).groupby(level=0).sum().sort_index().loc['2019-06-01':].rename_axis('day').reset_index()
            for prog, f in (('Classic', lambda i: Z.simulate(dv, i, Z.fixed(1))), ('OneOnly', lambda i: ns['one_only'](dv, i))):
                r = pd.DataFrame([(dv.day[i], *f(i)) for i in range(len(dv))], columns=['s', 'st', 'why', 'd'])
                for per, a, z in (('2019-06..2021-10', '2019', '2021-10-31'), ('2021-11+', '2021-11-01', '2100')):
                    q = r[(r.s >= a) & (r.s <= z) & (r.s <= pd.Timestamp('2025-11-20'))]; ok = q[q.st == 'passed']
                    out['bem'][f'{lab}_{prog}_{per}'] = dict(n=len(q), pass_1y=round(float((ok.d <= 365).sum() / len(q)), 3), breach=round(float((q.st == 'breached').mean()), 3), median=float(ok.d.median()) if len(ok) else None)
    (ROOT / 'experiments/results/v10_tom.json').write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps(out, indent=1, default=str))
main()
