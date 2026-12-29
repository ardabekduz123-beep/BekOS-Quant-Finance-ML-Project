"""Strategy Search v3 runner: CFD trend with realistic financing (docs/STRATEGY_SEARCH_V3.md).

    .venv/Scripts/python tools/run_v3.py --period train          # information only (data seen in v2)
    .venv/Scripts/python tools/run_v3.py --period validation     # decides; single candidate T4_blend
    .venv/Scripts/python tools/run_v3.py --period test --unlock  # once, only if validation passed

Reuses tools/run_v2.py evaluation (gates as of period end, common calendar, causal signals).
"""
import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from bekos.macro import data as D, signals as S, report as R  # noqa: E402
from bekos.macro.financing import CFDFinancing  # noqa: E402
import run_v2 as V2  # noqa: E402

CANDIDATE = 'T4_blend'
N_TRIALS = 12
RES = Path('experiments/results')
LOCK = RES / 'v3_test.lock'
CODE = V2.CODE + ['bekos/macro/financing.py', 'tools/run_v3.py']
OCEB = Path('.local/roboquant/oceb_nq_2025-07_2026-11_trades.txt')


def code_hashes():
    import hashlib
    return {f: hashlib.sha256(Path(f).read_bytes()).hexdigest()[:16] for f in CODE}


def write(rec, period, stamp):
    RES.mkdir(parents=True, exist_ok=True)
    out = RES / f'v3_{period}_{stamp}.json'
    out.write_text(json.dumps(rec, indent=1, default=str), encoding='utf-8')
    print('wrote', out)


def latest(period):
    files = sorted(RES.glob(f'v3_{period}_*.json'))
    if not files:
        raise SystemExit(f'run {period} first')
    return files[-1], json.loads(files[-1].read_text(encoding='utf-8'))


def bday_sharpe(daily):
    s = pd.Series(daily)
    s.index = pd.to_datetime(s.index)
    s = s[s.index.dayofweek < 5]
    return round(float(s.mean() / s.std() * math.sqrt(252)), 3) if s.std() > 0 else None


def oceb_overlap(daily):
    """Business-day Sharpe of the candidate and of OCEB over OCEB's 2025-07-02..2026-11-19 window."""
    if not OCEB.exists():
        return None
    rows = [x.split(',') for x in OCEB.read_text().strip().split(';')]
    t = pd.DataFrame(rows, columns=['entry', 'exit', 'pnl'])
    t['pnl'] = t.pnl.astype(float) - 5.0
    t['day'] = pd.to_datetime('20' + t.exit.str[:6], format='%Y%m%d')
    d = t.groupby('day').pnl.sum()
    cal = pd.bdate_range(d.index.min(), d.index.max())
    d = d.reindex(cal, fill_value=0.0)
    c = pd.Series(daily)
    c.index = pd.to_datetime(c.index)
    c = c.reindex(cal, fill_value=0.0)
    return dict(window=[str(cal[0].date()), str(cal[-1].date())],
                oceb_sharpe=round(float(d.mean() / d.std() * math.sqrt(252)), 3),
                candidate_sharpe=round(float(c.mean() / c.std() * math.sqrt(252)), 3) if c.std() > 0 else None,
                candidate_return=round(float((1 + c).prod() - 1), 4),
                note='OCEB: seller-selected period, 1 NQ contract, likely in-sample; candidate: out-of-sample test')


def strip_daily(res):
    return {k: {x: y for x, y in v.items() if x != 'daily'} for k, v in res.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--period', choices=['train', 'validation', 'test'], required=True)
    ap.add_argument('--unlock', action='store_true')
    a = ap.parse_args()
    series, classes, meta = D.load_raw()
    code = code_hashes()
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    rec = dict(period=a.period, utc=stamp, data=meta, code=code, candidate=CANDIDATE)
    fin, fin_alt = CFDFinancing(), CFDFinancing(admin_mult=1.5)
    cfgs = S.configs()
    cand = [c for c in cfgs if c['id'] == CANDIDATE]
    if a.period == 'train':
        res, rep, uni = V2.evaluate('train', cfgs, series, classes, fin=fin)
        rec.update(note='information only; train data were seen in v2', gates=rep, universe=uni, results=strip_daily(res))
        write(rec, 'train', stamp)
        return
    if a.period == 'validation':
        res, rep, uni = V2.evaluate('validation', cand, series, classes, fin=fin, fin_alt=fin_alt)
        m = res[CANDIDATE]
        passed = (m['sharpe_raw'] or -9) >= 0.20 and m['ann_return_raw'] > 0 and m['max_dd_raw'] <= 0.25
        tv, _, _ = V2.evaluate('trainval', cfgs, series, classes, verbose=False, fin=fin)
        srs = [tv[c['id']]['sr_per_period'] for c in cfgs if 'sr_per_period' in tv.get(c['id'], {})]
        t4 = tv[CANDIDATE]
        dsr = R.deflated_sharpe(t4['sr_per_period'], srs, t4['n'], t4['skew'], t4['kurt'])
        dsr['n_trials_preregistered'] = N_TRIALS
        rec.update(gates=rep, universe=uni, results=strip_daily(res), passed=passed, dsr_trainval=dsr,
                   trainval_sharpe={c['id']: tv[c['id']].get('sharpe') for c in cfgs})
        print(f'validation {CANDIDATE}: passed={passed}  DSR(train+val)={dsr["dsr"]}')
        write(rec, 'validation', stamp)
        return
    if not a.unlock:
        raise SystemExit('test period is locked; pass --unlock (one run only)')
    vf, va = latest('validation')
    if va.get('data') != meta or va.get('code') != code:
        raise SystemExit(f'{vf}: data/code changed since validation run')
    if not va.get('passed'):
        raise SystemExit('validation did not pass: v3 is "not found"; test stays locked')
    try:
        with open(LOCK, 'x', encoding='utf-8') as f:
            f.write(json.dumps(dict(utc=stamp, validation_file=str(vf))))
    except FileExistsError:
        raise SystemExit(f'test already run once ({LOCK})')
    res, rep, uni = V2.evaluate('test', cand, series, classes, verbose=False, fin=fin, fin_alt=fin_alt)
    m = res[CANDIDATE]
    accepted = m['ann_return_raw'] > 0 and (m['sharpe_raw'] or -9) >= 0.20
    rec.update(validation_file=str(vf), gates=rep, universe=uni, results=strip_daily(res), accepted=accepted,
               oceb=oceb_overlap(m['daily']), dsr_trainval=va['dsr_trainval'],
               verdict='accepted' if accepted else 'not found')
    write(rec, 'test', stamp)
    print(f"test {CANDIDATE}: SR {m['sharpe']} ret {m['ann_return']} DD {m['max_dd']} yearly {m['yearly']} "
          f"alt {m.get('alt_financing')} -> {rec['verdict']}")
    print('OCEB overlap:', rec['oceb'])


if __name__ == '__main__':
    main()
