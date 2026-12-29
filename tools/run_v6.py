"""Strategy Search v6 runner (docs/STRATEGY_SEARCH_V6.md).

    .venv/Scripts/python tools/run_v6.py --period train
    .venv/Scripts/python tools/run_v6.py --period validation
    .venv/Scripts/python tools/run_v6.py --period test --unlock --candidates ID [ID]
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bekos import intramom as IM, openfade as OF  # noqa: E402
from bekos.macro import report as R  # noqa: E402

PERIODS = dict(train=('2019-05-06', '2022-12-31'), validation=('2023-01-01', '2024-12-31'),
               test=('2025-01-01', '2100-01-01'), trainval=('2019-05-06', '2024-12-31'))
RES = Path('experiments/results')
LOCK = RES / 'v6_test.lock'
CODE = ['bekos/intramom.py', 'bekos/openfade.py', 'tools/run_v6.py', 'bekos/macro/report.py']
CONFIGS = list(OF.CONFIGS)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]


def evaluate(D, period, cfgs, verbose=True):
    a, z = (pd.Timestamp(x) for x in PERIODS[period])
    days = D['days']
    sel = (days >= a) & (days <= z) & D['full']
    sig = OF.move_sigma(D)
    n2 = pd.Series(np.nan_to_num(IM.run(D, 'N2', 1.0, {})[sel]), index=days[sel])
    res = {}
    for cfg in cfgs:
        r = OF.run(D, cfg, 1.0, sig)
        r2 = OF.run(D, cfg, 2.0, sig)
        s = pd.Series(np.nan_to_num(r[sel]), index=days[sel])
        s2 = pd.Series(np.nan_to_num(r2[sel]), index=days[sel])
        m = R.metrics(s)
        m2 = R.metrics(s2)
        m['cost_x2'] = dict(ann_return=m2['ann_return'], sharpe=m2['sharpe'])
        m['active_days'] = int((s != 0).sum())
        m['hit_rate'] = round(float((s[s != 0] > 0).mean()), 3) if (s != 0).any() else None
        m['corr_n2'] = round(float(np.corrcoef(s, n2)[0, 1]), 3)
        m['daily'] = {str(k.date()): float(v) for k, v in s.items()}
        res[cfg] = m
        if verbose:
            print(f"{cfg}: SR {m['sharpe']} ret {m['ann_return']} vol {m['ann_vol']} DD {m['max_dd']} "
                  f"active {m['active_days']} hit {m['hit_rate']} corrN2 {m['corr_n2']} x2 {m['cost_x2']} yearly {m['yearly']}", flush=True)
    return res


def strip(res):
    return {k: {x: y for x, y in v.items() if x != 'daily'} for k, v in res.items()}


def write(rec, period, stamp):
    RES.mkdir(parents=True, exist_ok=True)
    out = RES / f'v6_{period}_{stamp}.json'
    out.write_text(json.dumps(rec, indent=1, default=str), encoding='utf-8')
    print('wrote', out)


def latest(period):
    f = sorted(RES.glob(f'v6_{period}_*.json'))
    if not f:
        raise SystemExit(f'run {period} first')
    return f[-1], json.loads(f[-1].read_text(encoding='utf-8'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--period', choices=['train', 'validation', 'test'], required=True)
    ap.add_argument('--unlock', action='store_true')
    ap.add_argument('--candidates', nargs='*')
    a = ap.parse_args()
    if a.period == 'test' and not a.unlock:
        raise SystemExit('test period is locked; pass --unlock (one run only)')
    D = IM.load_days()
    meta = dict(data=str(IM.DATA), data_sha=sha(IM.DATA), code={f: sha(f) for f in CODE}, rolls=D['rolls'])
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    rec = dict(period=a.period, utc=stamp, **meta)
    if a.period == 'train':
        res = evaluate(D, 'train', CONFIGS)
        sel = {}
        for c, m in res.items():
            neg = sum(1 for y in (2020, 2021, 2022) if m['yearly'].get(y, 0) < 0)
            g = dict(sharpe=(m['sharpe_raw'] or -9) >= 0.40, net=m['ann_return_raw'] > 0,
                     max_dd=m['max_dd_raw'] <= 0.25, neg_years=neg <= 1, corr_n2=m['corr_n2'] <= 0.30)
            sel[c] = dict(gates=g, passed=all(g.values()))
            print(c, sel[c])
        rec.update(results=strip(res), selection=sel)
        write(rec, 'train', stamp)
        return
    if a.period == 'validation':
        tf, tr = latest('train')
        if tr['data_sha'] != meta['data_sha'] or tr['code'] != meta['code']:
            raise SystemExit(f'{tf}: data/code changed since train run')
        keep = [c for c, v in tr['selection'].items() if v['passed']]
        print('train survivors:', keep)
        res = evaluate(D, 'validation', keep) if keep else {}
        passed = {c: (m['sharpe_raw'] or -9) >= 0.30 and m['ann_return_raw'] > 0 for c, m in res.items()}
        ok = sorted([c for c, v in passed.items() if v], key=lambda c: -res[c]['sharpe_raw'])
        chosen = []
        for c in ok:
            if len(chosen) < 2 and all(c[0] != x[0] for x in chosen):
                chosen.append(c)
        for c in ok:
            if len(chosen) < 2 and c not in chosen:
                chosen.append(c)
        tv = evaluate(D, 'trainval', CONFIGS, verbose=False)
        srs = [tv[c]['sr_per_period'] for c in CONFIGS]
        dsr = {c: R.deflated_sharpe(tv[c]['sr_per_period'], srs, tv[c]['n'], tv[c]['skew'], tv[c]['kurt'])
               for c in CONFIGS}
        rec.update(train_file=str(tf), results=strip(res), passed=passed, selected=chosen, dsr_trainval=dsr)
        print('passed', passed, 'selected', chosen, 'DSR', {c: d['dsr'] for c, d in dsr.items()})
        write(rec, 'validation', stamp)
        return
    vf, va = latest('validation')
    if va['data_sha'] != meta['data_sha'] or va['code'] != meta['code']:
        raise SystemExit(f'{vf}: data/code changed since validation run')
    cands = a.candidates or []
    if not cands or len(cands) > 2 or any(c not in va['selected'] for c in cands):
        raise SystemExit(f'candidates must be 1-2 of the validation selection {va["selected"]}')
    try:
        with open(LOCK, 'x', encoding='utf-8') as f:
            f.write(json.dumps(dict(utc=stamp, candidates=cands, validation_file=str(vf))))
    except FileExistsError:
        raise SystemExit(f'test already run once ({LOCK})')
    res = evaluate(D, 'test', cands, verbose=False)
    acc = {c: res[c]['ann_return_raw'] > 0 and (res[c]['sharpe_raw'] or -9) >= 0.20 for c in cands}
    rec.update(validation_file=str(vf), results=strip(res), daily={c: res[c]['daily'] for c in cands},
               accepted=acc, verdict='accepted: ' + ','.join(c for c in cands if acc[c]) if any(acc.values())
               else 'not found')
    write(rec, 'test', stamp)
    for c in cands:
        m = res[c]
        print(f"{c}: SR {m['sharpe']} ret {m['ann_return']} DD {m['max_dd']} yearly {m['yearly']} accepted={acc[c]}")
    print('verdict:', rec['verdict'])


if __name__ == '__main__':
    main()
