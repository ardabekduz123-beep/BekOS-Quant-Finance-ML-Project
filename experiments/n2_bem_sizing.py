"""N2 + cushion-based contract sizing (Grossman & Zhou 1993 idea) through BEM Classic 50K rules.
Pre-registered in docs/STATUS.md (2026-11-29, before results). Day-level simulator that mirrors
bekos/challenge.py for flat-overnight strategies; verified against it at fixed size before use.

    .venv/Scripts/python experiments/n2_bem_sizing.py
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'experiments'))
from bekos import noise_multi as NM  # noqa: E402
import n2_bem_sim as S  # noqa: E402

R = S.RULES
INIT, FLOOR = R['initial_balance'], R['initial_balance'] - R['maximum_loss']


def day_values(trades):
    """Per trading day (only days with at least one segment): worst intraday P&L and realized P&L for 1 MNQ."""
    rows = []
    for day, segs in sorted(trades.items()):
        if not segs:
            continue
        worst, run = 0.0, 0.0
        for side, e, x, adv in segs:
            worst = min(worst, run + adv * S.PV - S.COST)
            run += side * (x - e) * S.PV - 2 * S.COST
        rows.append((pd.Timestamp(day), worst, run))
    return pd.DataFrame(rows, columns=['day', 'worst1', 'real1'])


def simulate(dv, i0, sizer):
    """Run one challenge from row i0. sizer(balance) -> contracts for the day. Mirrors challenge.py."""
    targets = R['phase_targets']
    phase, bal, qual = 0, INIT, 0
    start_day = dv.day.iat[i0]
    for i in range(i0, len(dv)):
        n = sizer(bal)
        day_start = bal
        eq_worst = bal + n * dv.worst1.iat[i]
        if eq_worst <= FLOOR or eq_worst <= day_start - R['daily_loss']:
            reason = 'maximum_loss' if eq_worst <= FLOOR else 'daily_loss'
            return 'breached', reason, None
        bal += n * dv.real1.iat[i]
        if bal - day_start >= R['qualifying_day_profit'] - 1e-8:
            qual += 1
        if bal - INIT >= targets[phase] - 1e-8 and qual >= R['minimum_qualifying_days']:
            phase += 1
            if phase == len(targets):
                return 'passed', None, (dv.day.iat[i] - start_day).days
            bal, qual = INIT, 0
    return 'incomplete', None, None


def fixed(n):
    return lambda bal: n


def cushion(nmax):
    step = R['maximum_loss'] / nmax
    return lambda bal: min(nmax, max(1, math.floor((bal - FLOOR) / step)))


def run_all(dv, sizer, start='2019-06-01'):
    res = []
    for i in range(len(dv)):
        if dv.day.iat[i] < pd.Timestamp(start):
            continue
        st, reason, days = simulate(dv, i, sizer)
        res.append(dict(start=dv.day.iat[i], status=st, reason=reason, days=days))
    return pd.DataFrame(res)


def main():
    D = NM.load(NM.SPECS['MNQ'])
    tr = S.day_trades(D)
    dv = day_values(tr)
    # verification against bekos/challenge.py (fixed 2 MNQ)
    ref = json.loads(Path('experiments/results/n2_bem_sim.json').read_text())
    chk = S.summarize(run_all(dv, fixed(2)), 'check')
    want = ref['2MNQ']['full']
    same = (chk['passed'], chk['breached'], chk['days_p25_50_75']) == (want['passed'], want['breached'],
                                                                        want['days_p25_50_75'])
    print('verify vs challenge.py (2 MNQ fixed):', same, chk['passed'], chk['breached'], chk['days_p25_50_75'],
          '| ref', want['passed'], want['breached'], want['days_p25_50_75'])
    if not same:
        raise SystemExit('simulator does not reproduce bekos/challenge.py; results not used')
    out = {}
    for nmax in (2, 3, 4):
        for name, sz in ((f'fixed_{nmax}', fixed(nmax)), (f'cushion_{nmax}', cushion(nmax))):
            r = run_all(dv, sz)
            out[name] = dict(full=S.summarize(r, name), recent=S.summarize(r[r.start >= '2025-01-01'], name + ' 2025+'))
            f, rc = out[name]['full'], out[name]['recent']
            print(f"{name:10} all: pass {f['pass_rate']} ({f['passed']}/{f['starts']}) breach {f['breach_reasons']} "
                  f"days {f['days_p25_50_75']} | 2025+: pass {rc['pass_rate']} ({rc['passed']}/{rc['starts']}) "
                  f"days {rc['days_p25_50_75']}", flush=True)
    Path('experiments/results/n2_bem_sizing.json').write_text(json.dumps(out, indent=1, default=str))


if __name__ == '__main__':
    main()
