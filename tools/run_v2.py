"""Strategy Search v2 runner (docs/STRATEGY_SEARCH_V2.md + V2_1 data amendment).

    .venv/Scripts/python tools/run_v2.py --period gates
    .venv/Scripts/python tools/run_v2.py --period train
    .venv/Scripts/python tools/run_v2.py --period validation      # train survivors + DSR (train+val)
    .venv/Scripts/python tools/run_v2.py --period test --unlock --candidates ID [ID]   # once only

Causality: gates and signals use data truncated at the period end. Every run writes
experiments/results/v2_<period>_<utc>.json with data hashes, code hashes and all metrics.
Review fixes (Codex, 2026-11-27): causal roll + as-of gates, common calendar for all configs,
raw (unrounded) gate checks, neighbours only for T1-T3, DSR with N = 11 on train+validation,
validated-candidate requirement and atomic one-shot lock for the test, realised gross reported.
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bekos.macro import data as D, signals as S, portfolio as P, report as R  # noqa: E402

PERIODS = dict(train=('2017-12-01', '2021-12-31'), validation=('2022-01-01', '2023-12-31'),
               test=('2024-01-01', '2100-01-01'), trainval=('2017-12-01', '2023-12-31'))
N_TRIALS = 11
RES = Path('experiments/results')
LOCK = RES / 'v2_test.lock'
CODE = ['bekos/macro/data.py', 'bekos/macro/signals.py', 'bekos/macro/portfolio.py',
        'bekos/macro/report.py', 'tools/run_v2.py']


def code_hashes():
    return {f: hashlib.sha256(Path(f).read_bytes()).hexdigest()[:16] for f in CODE}


def run_config(cfg, data, classes, cost_mult=1.0, fin=None):
    if cfg['family'] == 'T5':
        sig = S.cross_sectional(cfg, data, classes)
    else:
        sig = {s: S.instrument_signal(cfg, data[s], classes[s]) for s in data}
    if not sig:
        return None, None
    return P.run_portfolio(sig, data, classes, cost_mult, fin)


def window(series_or_frame, cal):
    return series_or_frame.reindex(cal).fillna(0.0)


def evaluate(period, cfgs, series, classes_all, verbose=True, fin=None, fin_alt=None):
    """fin: financing model (None = v2). fin_alt: optional sensitivity model reported as 'alt'."""
    a, z = PERIODS[period]
    kept, gate_rep = D.gates(series, classes_all, asof=z)
    if not gate_rep['summary']['passes']:
        raise SystemExit(f'{period}: universe below minimum {gate_rep["summary"]}')
    classes = {s: classes_all[s] for s in kept}
    allidx = sorted(set().union(*[df.index for df in kept.values()]))
    cal = pd.DatetimeIndex([d for d in allidx if pd.Timestamp(a) <= d <= pd.Timestamp(z)])
    bench_net, _ = P.run_portfolio({s: pd.Series(1.0, index=df.index) for s, df in kept.items()}, kept, classes,
                                   fin=fin)
    bench = window(bench_net.sum(axis=1), cal)
    res = {'long_only': R.metrics(bench)}
    for cfg in cfgs:
        net, legs = run_config(cfg, kept, classes, 1.0, fin)
        if net is None:
            res[cfg['id']] = dict(error='no eligible instruments')
            continue
        netw = window(net, cal)
        m = R.metrics(netw.sum(axis=1), netw, classes, bench)
        m['max_gross_held'] = round(float(window(P.held_gross(legs), cal).max()), 3)
        net2, _ = run_config(cfg, kept, classes, 2.0, fin)
        m2 = R.metrics(window(net2, cal).sum(axis=1))
        if fin_alt is not None:
            net3, _ = run_config(cfg, kept, classes, 1.0, fin_alt)
            m3 = R.metrics(window(net3, cal).sum(axis=1))
            m['alt_financing'] = dict(ann_return=m3['ann_return'], sharpe=m3['sharpe'])
        m['cost_x2'] = dict(ann_return=m2['ann_return'], sharpe=m2['sharpe'])
        m['daily'] = {str(k.date()): float(v) for k, v in netw.sum(axis=1).items()}
        m['fragile'] = m2['ann_return_raw'] < 0
        m['concentrated'] = m.get('top_class_share') is not None and m['top_class_share'] > 0.60
        res[cfg['id']] = m
        if verbose:
            print(f"{cfg['id']:10} SR {m['sharpe']} ret {m['ann_return']} vol {m['ann_vol']} DD {m['max_dd']} "
                  f"corrLO {m.get('corr_long_only')} gross {m['max_gross_held']} x2 {m['cost_x2']} "
                  f"yearly {m['yearly']} classes {m.get('class_pnl')}", flush=True)
    lo = res['long_only']
    if verbose:
        print(f"long_only  SR {lo['sharpe']} ret {lo['ann_return']} DD {lo['max_dd']} yearly {lo['yearly']}")
    return res, gate_rep, sorted(kept)


def train_select(res):
    sel = {}
    for cid, m in res.items():
        if cid == 'long_only' or 'sharpe_raw' not in m:
            continue
        neg = sum(1 for y, v in m['yearly'].items() if 2018 <= y <= 2021 and v < 0)
        g = dict(sharpe=m['sharpe_raw'] is not None and m['sharpe_raw'] >= 0.40,
                 max_dd=m['max_dd_raw'] <= 0.25, neg_years=neg <= 2,
                 corr=m.get('corr_long_only') is not None and m['corr_long_only'] <= 0.50)
        fam = cid.split('_')[0]
        nb = S.NEIGHBORS[cid] if fam in ('T1', 'T2', 'T3') else []
        g['neighbors'] = True if not nb else any((res[n].get('sharpe_raw') or -9) >= 0.25 for n in nb)
        g['concentration_ok'] = cid == 'T4_blend' or not m['concentrated']
        sel[cid] = dict(gates=g, passed=all(g.values()), neg_years=neg, concentrated=m['concentrated'])
    return sel


def write(rec, period, stamp):
    RES.mkdir(parents=True, exist_ok=True)
    out = RES / f'v2_{period}_{stamp}.json'
    out.write_text(json.dumps(rec, indent=1, default=str), encoding='utf-8')
    print('wrote', out)
    return out


def latest(period):
    files = sorted(RES.glob(f'v2_{period}_*.json'))
    if not files:
        raise SystemExit(f'run {period} first')
    return files[-1], json.loads(files[-1].read_text(encoding='utf-8'))


def same_inputs(prev, meta, code):
    return prev.get('data') == meta and prev.get('code') == code


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--period', choices=['gates', 'train', 'validation', 'test'], required=True)
    ap.add_argument('--unlock', action='store_true')
    ap.add_argument('--candidates', nargs='*')
    a = ap.parse_args()
    series, classes, meta = D.load_raw()
    code = code_hashes()
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    rec = dict(period=a.period, utc=stamp, data=meta, code=code)
    cfgs = S.configs()
    ids = {c['id'] for c in cfgs}
    if a.period == 'gates':
        kept, rep = D.gates(series, classes)
        rec['gates'] = rep
        print('gates:', rep['summary'])
        write(rec, 'gates', stamp)
        return
    if a.period == 'train':
        res, rep, uni = evaluate('train', cfgs, series, classes)
        rec.update(gates=rep, universe=uni, results=res, selection=train_select(res))
        for c, v in rec['selection'].items():
            print(f"{c:10} passed={v['passed']} {v['gates']}")
        write(rec, 'train', stamp)
        return
    if a.period == 'validation':
        tf, tr = latest('train')
        if not same_inputs(tr, meta, code):
            raise SystemExit(f'{tf}: data/code changed since train run; rerun train')
        keep = [c for c, v in tr['selection'].items() if v['passed']]
        print('train survivors:', keep)
        res, rep, uni = evaluate('validation', [c for c in cfgs if c['id'] in keep], series, classes) if keep else ({}, None, [])
        passed = {c: (m.get('sharpe_raw') or -9) >= 0.20 and m['ann_return_raw'] > 0 and m['max_dd_raw'] <= 0.25
                  for c, m in res.items() if c != 'long_only'}
        ok = [c for c, v in passed.items() if v]
        chosen = []
        if 'T4_blend' in ok:
            chosen.append('T4_blend')
        for c in sorted(ok, key=lambda c: -res[c]['sharpe_raw']):
            if len(chosen) < 2 and c not in chosen and all(c.split('_')[0] != x.split('_')[0] for x in chosen):
                chosen.append(c)
        tv, _, _ = evaluate('trainval', cfgs, series, classes, verbose=False)
        srs = [tv[c]['sr_per_period'] for c in ids if 'sr_per_period' in tv.get(c, {})]
        dsr = {c: R.deflated_sharpe(tv[c]['sr_per_period'], srs, tv[c]['n'], tv[c]['skew'], tv[c]['kurt'])
               for c in ids if 'sr_per_period' in tv.get(c, {})}
        for d in dsr.values():
            d['n_trials_preregistered'] = N_TRIALS
        rec.update(train_file=str(tf), gates=rep, universe=uni, results=res, passed=passed, selected=chosen,
                   dsr_trainval=dsr, trainval_sharpe={c: tv[c].get('sharpe') for c in ids if c in tv})
        print('validation passed:', passed, 'selected for test:', chosen)
        print('DSR (train+val, N=11):', {c: d['dsr'] for c, d in sorted(dsr.items())})
        write(rec, 'validation', stamp)
        return
    # ---- test (locked, one shot) ----
    if not a.unlock:
        raise SystemExit('test period is locked; pass --unlock (one run only)')
    vf, va = latest('validation')
    if not same_inputs(va, meta, code):
        raise SystemExit(f'{vf}: data/code changed since validation run')
    cands = a.candidates or []
    if not cands or len(cands) > 2 or any(c not in va['selected'] for c in cands):
        raise SystemExit(f'candidates must be 1-2 of the validation selection {va["selected"]}')
    try:
        with open(LOCK, 'x', encoding='utf-8') as f:     # atomic: second attempt fails here
            f.write(json.dumps(dict(utc=stamp, candidates=cands, validation_file=str(vf))))
    except FileExistsError:
        raise SystemExit(f'test already run once ({LOCK}); STRATEGY_SEARCH_V2.md 6.6')
    res, rep, uni = evaluate('test', [c for c in cfgs if c['id'] in cands], series, classes, verbose=False)
    accept = {c: res[c]['ann_return_raw'] > 0 and (res[c]['sharpe_raw'] or -9) >= 0.20 for c in cands}
    rec.update(validation_file=str(vf), gates=rep, universe=uni, results=res, accepted=accept,
               dsr_trainval={c: va['dsr_trainval'][c] for c in cands},
               verdict='accepted: ' + ','.join(c for c, v in accept.items() if v) if any(accept.values()) else 'not found')
    write(rec, 'test', stamp)
    for c in cands:
        m = res[c]
        print(f"{c}: SR {m['sharpe']} ret {m['ann_return']} DD {m['max_dd']} accepted={accept[c]} DSR={va['dsr_trainval'][c]['dsr']}")
    print('verdict:', rec['verdict'])


if __name__ == '__main__':
    main()
