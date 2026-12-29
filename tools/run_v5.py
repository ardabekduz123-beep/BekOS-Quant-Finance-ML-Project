"""Strategy Search v5 runner (docs/STRATEGY_SEARCH_V5.md). No parameter choice exists, so there is no
lock: every available instrument is evaluated once with the unchanged N2 rule; the verdict needs all six.

    .venv/Scripts/python tools/run_v5.py
"""
import hashlib
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bekos import noise_multi as NM  # noqa: E402
from bekos.macro import report as R  # noqa: E402

NEW = ['ES', 'RTY', 'YM', 'GC', 'CL', 'TY']
SPLITS = dict(full=('2019-05-01', '2026-12-31'), train=('2019-05-01', '2022-12-31'),
              validation=('2023-01-01', '2024-12-31'), test=('2025-01-01', '2026-12-31'))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]


def series(D, r):
    s = pd.Series(r, index=D['days'])
    return s[D['full']].fillna(0.0)


def main():
    out, daily, vols = {}, {}, {}
    avail = [c for c in NEW + ['MNQ'] if Path(NM.SPECS[c].path).exists()]
    for c in avail:
        D = NM.load(NM.SPECS[c])
        sig = NM.noise_sigma(D)
        r, tr = NM.run_n2(D, 1.0, sig)
        r2, _ = NM.run_n2(D, 2.0, sig)
        s, s2 = series(D, r), series(D, r2)
        daily[c] = s
        vols[c] = pd.Series(NM.daily_vol(D), index=D['days'])
        res = {}
        for k, (a, z) in SPLITS.items():
            x = s[(s.index >= a) & (s.index <= z)]
            x2 = s2[(s2.index >= a) & (s2.index <= z)]
            m = R.metrics(x)
            res[k] = dict(sharpe=m['sharpe'], ann_return=m['ann_return'], ann_vol=m['ann_vol'], max_dd=m['max_dd'],
                          yearly=m['yearly'], cost_x2_ann=R.metrics(x2)['ann_return'], days=len(x))
        res['rolls'] = len(D['rolls'])
        res['active_days'] = int((s != 0).sum())
        out[c] = res
        f = res['full']
        print(f"{c:4} full SR {f['sharpe']} ret {f['ann_return']} DD {f['max_dd']} x2 {f['cost_x2_ann']} | "
              f"train {res['train']['sharpe']} val {res['validation']['sharpe']} test {res['test']['sharpe']} | "
              f"rolls {res['rolls']} yearly {f['yearly']}", flush=True)
    new_av = [c for c in NEW if c in daily]
    cal = sorted(set().union(*[daily[c].index for c in new_av]))
    M = pd.DataFrame({c: daily[c].reindex(cal).fillna(0.0) for c in new_av})
    Vt = pd.DataFrame({c: vols[c].reindex(cal).ffill() for c in new_av})
    w = (0.01 / Vt).clip(upper=4.0)
    w = w.div(w.sum(axis=1), axis=0).fillna(0.0)
    port = {'risk_parity': (M * w).sum(axis=1), 'equal_weight': M.mean(axis=1)}
    if 'MNQ' in daily:
        cal7 = sorted(set(cal) | set(daily['MNQ'].index))
        M7 = M.reindex(cal7).fillna(0.0).assign(MNQ=daily['MNQ'].reindex(cal7).fillna(0.0))
        V7 = Vt.reindex(cal7).ffill().assign(MNQ=vols['MNQ'].reindex(cal7).ffill())
        w7 = (0.01 / V7).clip(upper=4.0)
        port['risk_parity_with_MNQ'] = (M7 * w7.div(w7.sum(axis=1), axis=0).fillna(0.0)).sum(axis=1)
    pres = {}
    for k, p in port.items():
        pres[k] = {sp: (lambda m: dict(sharpe=m['sharpe'], ann_return=m['ann_return'], max_dd=m['max_dd'],
                                       yearly=m['yearly']))(R.metrics(p[(p.index >= pd.Timestamp(a)) &
                                                                       (p.index <= pd.Timestamp(z))]))
                   for sp, (a, z) in SPLITS.items()}
        print(f"portfolio {k}: full {pres[k]['full']}")
    corr = M.assign(**({'MNQ': daily['MNQ'].reindex(cal).fillna(0.0)} if 'MNQ' in daily else {})).corr().round(2)
    print(corr.to_string())
    pos = sum(1 for c in new_av if out[c]['full']['ann_return'] > 0)
    rp = port['risk_parity']
    rp2 = None
    verdict_parts = dict(instruments_available=len(new_av), instruments_positive=pos,
                         rp_sharpe=pres['risk_parity']['full']['sharpe'])
    complete = len(new_av) == 6
    verdict = ('generalises' if complete and pos >= 4 and (pres['risk_parity']['full']['sharpe'] or 0) >= 0.5
               else ('does not generalise' if complete else 'INTERIM (not all 6 instruments available)'))
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    rec = dict(utc=stamp, code={f: sha(f) for f in ['bekos/noise_multi.py', 'tools/run_v5.py']},
               data={c: sha(NM.SPECS[c].path) for c in avail}, roll_k=NM.ROLL_K, instruments=out,
               portfolios=pres, corr=corr.to_dict(), verdict=verdict, verdict_parts=verdict_parts)
    p = Path('experiments/results') / f'v5_{stamp}.json'
    p.write_text(json.dumps(rec, indent=1, default=str), encoding='utf-8')
    print('verdict:', verdict, verdict_parts, '\nwrote', p)


if __name__ == '__main__':
    main()
