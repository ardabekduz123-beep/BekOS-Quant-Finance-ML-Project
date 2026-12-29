"""DIAGNOSTIC ONLY (does not change the v2 verdict): decompose the v2 TRAIN-period results into gross
signal P&L, trading cost and financing, per config and per asset class. Uses train data only
(2017-12-01 .. 2021-12-31); validation and test stay untouched.

    .venv/Scripts/python experiments/v2_train_diagnostics.py
"""
import json
import math
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))
from bekos.macro import data as D, signals as S  # noqa: E402
import run_v2 as RV  # noqa: E402

a, z = RV.PERIODS['train']
series, classes_all, meta = D.load_raw()
kept, _ = D.gates(series, classes_all, asof=z)
classes = {s: classes_all[s] for s in kept}
cal = pd.DatetimeIndex([d for d in sorted(set().union(*[df.index for df in kept.values()]))
                        if pd.Timestamp(a) <= d <= pd.Timestamp(z)])


def sr(x):
    x = x.reindex(cal).fillna(0.0)
    ppy = len(x) / ((x.index[-1] - x.index[0]).days / 365.25)
    return round(float(x.mean() / x.std() * math.sqrt(ppy)), 3) if x.std() > 0 else None, round(float(x.sum() / (len(x) / ppy)), 4)


out = {}
for cfg in S.configs():
    net, legs = RV.run_config(cfg, kept, classes)
    g = pd.DataFrame({s: l['gross'] for s, l in legs.items()}).sum(axis=1)
    c = pd.DataFrame({s: l['cost'] for s, l in legs.items()}).sum(axis=1)
    f = pd.DataFrame({s: l['fin'] for s, l in legs.items()}).sum(axis=1)
    by_cls = {}
    for s, l in legs.items():
        w = l.reindex(cal).fillna(0.0)
        k = classes[s]
        d = by_cls.setdefault(k, dict(gross=0.0, cost=0.0, fin=0.0))
        yrs = len(cal) / (len(cal) / ((cal[-1] - cal[0]).days / 365.25))
        d['gross'] += float(w.gross.sum()) / yrs
        d['cost'] += float(w.cost.sum()) / yrs
        d['fin'] += float(w.fin.sum()) / yrs
    out[cfg['id']] = dict(sharpe_gross=sr(g)[0], ann_gross=sr(g)[1], sharpe_after_cost=sr(g - c)[0],
                          sharpe_net=sr(g - c - f)[0], ann_cost=sr(c)[1], ann_financing=sr(f)[1],
                          by_class_ann={k: {x: round(v, 4) for x, v in d.items()} for k, d in by_cls.items()})
    o = out[cfg['id']]
    print(f"{cfg['id']:10} SR gross {o['sharpe_gross']:6} | after cost {o['sharpe_after_cost']:6} | net {o['sharpe_net']:6} "
          f"| ann gross {o['ann_gross']:7} cost {o['ann_cost']:6} fin {o['ann_financing']:6}")
print('\nper class, annualised gross / financing (T4_blend):')
for k, d in out['T4_blend']['by_class_ann'].items():
    print(f'  {k:7} gross {d["gross"]:7} cost {d["cost"]:7} fin {d["fin"]:7}')
Path('experiments/results/v2_train_diagnostics.json').write_text(json.dumps(out, indent=1))
