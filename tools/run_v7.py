"""Strategy Search v7 runner (docs/STRATEGY_SEARCH_V7.md).

    .venv/Scripts/python tools/run_v7.py --period train
    .venv/Scripts/python tools/run_v7.py --period validation
    .venv/Scripts/python tools/run_v7.py --period test --unlock --candidates ID [ID]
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
from bekos import gotobi as G  # noqa: E402

PERIODS = dict(train=('2016-12-02', '2020-12-31'), validation=('2021-01-01', '2023-06-30'),
               test=('2023-07-01', '2026-11-30'))
RES = Path('experiments/results')
LOCK = RES / 'v7_test.lock'
CODE = ['bekos/gotobi.py', 'tools/run_v7.py']
OCEB = RES / 'omr_review_full_20261130.json'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]


def stats(t, years):
    n = len(t)
    if n < 2:
        return dict(n=n)
    mu, sd = t.net.mean(), t.net.std(ddof=1)
    sr = mu / sd if sd > 0 else float('nan')
    return dict(n=n, mean_net=mu, t=sr * np.sqrt(n), mean_gross=t.gross.mean(), mean_pips=t.pips.mean(),
                hit=float((t.net > 0).mean()), sr_trade=sr, sr_ann=sr * np.sqrt(n / years),
                sum_net=t.net.sum(), yearly={int(y): float(g.net.sum()) for y, g in t.groupby(t.day.dt.year)})


def oceb_daily():
    d = json.loads(OCEB.read_text())
    return pd.Series({pd.Timestamp(k): (0.0 if v is None else v['side'] * (v['exit'] - v['entry']) * 2 - 3.5)
                      for k, v in d.items()})


def evaluate(px, period, cfgs):
    a, z = (pd.Timestamp(x).date() for x in PERIODS[period])
    years = (pd.Timestamp(z) - pd.Timestamp(a)).days / 365.25
    got = sorted(G.gotobi_days(a, z))
    ctrl = sorted(set(G.business_days(a, z)) - set(got))
    oc = oceb_daily()
    res = {}
    for c in cfgs:
        t, t2, tc = G.trades(px, c, got), G.trades(px, c, got, 2.0), G.trades(px, c, ctrl)
        m = stats(t, years)
        m['cost_x2'] = {k: v for k, v in stats(t2, years).items() if k in ('mean_net', 't', 'sr_ann')}
        m['control'] = {k: v for k, v in stats(tc, years).items() if k in ('n', 'mean_gross', 'mean_pips', 't')}
        s = t.set_index('day').net
        j = pd.concat([s, oc], axis=1).fillna(0.0)
        j = j[(j.index >= pd.Timestamp(max(a, date_min(oc)))) & (j.index <= pd.Timestamp(z))]
        m['corr_oceb'] = float(j.corr().iat[0, 1]) if len(j) > 30 else None
        m['daily'] = {str(k.date()): float(v) for k, v in s.items()}
        res[c] = m
        print(c, {k: (round(v, 6) if isinstance(v, float) else v) for k, v in m.items() if k != 'daily'}, flush=True)
    return res


def date_min(s):
    return s.index.min().date()


def strip(res):
    return {k: {x: y for x, y in v.items() if x != 'daily'} for k, v in res.items()}


def write(rec, period, stamp):
    out = RES / f'v7_{period}_{stamp}.json'
    out.write_text(json.dumps(rec, indent=1, default=str), encoding='utf-8')
    print('wrote', out)


def latest(period):
    f = sorted(RES.glob(f'v7_{period}_*.json'))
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
    px = G.load()
    meta = dict(data=str(G.DATA), data_sha=sha(G.DATA), code={f: sha(f) for f in CODE})
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    rec = dict(period=a.period, utc=stamp, **meta)
    if a.period == 'train':
        res = evaluate(px, 'train', list(G.CONFIGS))
        sel = {}
        for c, m in res.items():
            neg = sum(1 for y in (2017, 2018, 2019, 2020) if m['yearly'].get(y, 0) < 0)
            g = dict(net=m['mean_net'] > 0, t=m['t'] >= 2.0, vs_control=m['mean_gross'] > m['control']['mean_gross'],
                     neg_years=neg <= 1)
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
        res = evaluate(px, 'validation', keep) if keep else {}
        passed = {c: m['mean_net'] > 0 and m['t'] >= 1.0 for c, m in res.items()}
        chosen = sorted([c for c, v in passed.items() if v], key=lambda c: -res[c]['t'])[:2]
        rec.update(train_file=str(tf), results=strip(res), passed=passed, selected=chosen)
        print('passed', passed, 'selected', chosen)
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
    res = evaluate(px, 'test', cands)
    acc = {c: res[c]['mean_net'] > 0 and res[c]['t'] >= 1.0 for c in cands}
    rec.update(validation_file=str(vf), results=strip(res), daily={c: res[c]['daily'] for c in cands},
               accepted=acc, verdict='accepted: ' + ','.join(c for c in cands if acc[c]) if any(acc.values())
               else 'not found')
    write(rec, 'test', stamp)
    print('verdict:', rec['verdict'])


if __name__ == '__main__':
    main()
