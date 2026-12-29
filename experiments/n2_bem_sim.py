"""N2 (Noise Area + VWAP stop, v4) on MNQ through the BEM Classic 50K rules (config/bem_classic_50k_lab.toml)
with bekos/challenge.py. Rolling start on every trading day; fixed whole MNQ contracts.

Each day emits (1) a conservative intraday mark = realized so far + the worst adverse excursion of each
open segment (bar lows/highs between fill and exit), checked against the static and daily floors, and
(2) the closed P&L at the session close. Costs as in v4: 1.75 USD per side per contract.

    .venv/Scripts/python experiments/n2_bem_sim.py
"""
import json
import sys
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bekos import noise_multi as NM  # noqa: E402
from bekos.challenge import evaluate_challenge  # noqa: E402

RULES = tomllib.load(open(ROOT / 'config/bem_classic_50k_lab.toml', 'rb'))['challenge']
PV, COST = 2.0, 1.75


def day_trades(D):
    """Per trading day: list of segments (side, entry, exit, adverse_points) for 1 MNQ, using N2 rules."""
    spec, sig = D['spec'], NM.noise_sigma(D)
    O, H, L, C, V = D['open'], D['high'], D['low'], D['close'], D['volume']
    last = spec.nbars - 1
    out = {}
    for d in range(len(C)):
        if not D['full'][d] or np.isnan(sig[d]).any() or np.isnan(D['prev_adj'][d]):
            continue
        up, dn = max(O[d, 0], D['prev_adj'][d]), min(O[d, 0], D['prev_adj'][d])
        tp = (H[d] + L[d] + C[d]) / 3
        cv = np.cumsum(V[d])
        vwap = np.where(cv > 0, np.cumsum(tp * V[d]) / np.where(cv > 0, cv, 1), C[d])
        pos, entry, ej, segs = 0, None, None, []

        def close_seg(xj, xpx):
            bars = slice(ej, xj)                       # bars held: fill bar .. bar before exit fill
            adv = (L[d, bars].min() - entry) if pos == 1 else (entry - H[d, bars].max())
            segs.append((pos, entry, xpx, min(adv, pos * (xpx - entry))))

        for j in spec.checks:
            c = C[d, j]
            ub, lb = up * (1 + sig[d, j]), dn * (1 - sig[d, j])
            new, exited = pos, False
            if pos == 1 and c < max(ub, vwap[j]):
                new, exited = 0, True
            elif pos == -1 and c > min(lb, vwap[j]):
                new, exited = 0, True
            if pos == 0 and not exited:
                new = 1 if c > ub else (-1 if c < lb else 0)
            if new != pos:
                fill = O[d, j + 1]
                if pos:
                    close_seg(j + 1, fill)
                pos, entry, ej = new, (fill if new else None), (j + 1 if new else None)
        if pos:
            close_seg(last + 1, C[d, last])
        out[D['days'][d]] = segs
    return out


def events(trades, n):
    ev, real = [], 0.0
    for day, segs in sorted(trades.items()):
        if not segs:
            continue
        worst, run = 0.0, 0.0
        for side, e, x, adv in segs:
            worst = min(worst, run + n * (adv * PV) - n * COST)      # entry cost paid, adverse open
            run += n * (side * (x - e) * PV) - 2 * n * COST
        ts_mid = pd.Timestamp(day).tz_localize('UTC') + pd.Timedelta(hours=16)
        ts_end = pd.Timestamp(day).tz_localize('UTC') + pd.Timedelta(hours=21)
        ev.append(dict(ts=ts_mid.to_pydatetime(), equity_delta=real + worst, realized_delta=0.0))
        real += run
        ev.append(dict(ts=ts_end.to_pydatetime(), equity_delta=real, realized_delta=run))
    return ev


def rolling(ev, start='2019-06-01'):
    days = sorted({pd.Timestamp(e['ts']).date() for e in ev})
    res = []
    for s in days:
        if pd.Timestamp(s) < pd.Timestamp(start):
            continue
        i0 = next(i for i, e in enumerate(ev) if pd.Timestamp(e['ts']).date() >= s)
        base = sum(e['realized_delta'] for e in ev[:i0])
        sub = [dict(e, equity_delta=e['equity_delta'] - base) for e in ev[i0:]]
        out = evaluate_challenge(sub, RULES)
        end = out['phases'][-1].get('end')
        reason = out['phases'][-1].get('reason')
        res.append(dict(start=pd.Timestamp(s), status=out['status'], reason=reason,
                        days=(pd.Timestamp(end) - pd.Timestamp(s)).days if end else None))
    return pd.DataFrame(res)


def summarize(r, label):
    dec = r[r.status != 'incomplete']
    ps = dec[dec.status == 'passed']
    br = dec[dec.status == 'breached']
    q = [int(ps.days.quantile(x)) for x in (.25, .5, .75)] if len(ps) else None
    return dict(label=label, starts=len(dec), passed=len(ps), breached=len(br),
                pass_rate=round(len(ps) / len(dec), 3) if len(dec) else None,
                breach_reasons=br.reason.value_counts().to_dict(), days_p25_50_75=q)


def main():
    D = NM.load(NM.SPECS['MNQ'])
    tr = day_trades(D)
    out = {'rules': RULES}
    for n in (1, 2, 3, 4):
        ev = events(tr, n)
        r = rolling(ev)
        full = summarize(r, f'{n} MNQ, starts 2019-06..')
        recent = summarize(r[r.start >= '2025-01-01'], f'{n} MNQ, starts 2025-01..')
        out[f'{n}MNQ'] = dict(full=full, recent=recent,
                              by_year={int(y): summarize(g, str(y)) for y, g in r.groupby(r.start.dt.year)})
        print(full)
        print(recent)
        print({y: (v['passed'], v['breached'], v['days_p25_50_75']) for y, v in out[f'{n}MNQ']['by_year'].items()},
              flush=True)
    Path('experiments/results/n2_bem_sim.json').write_text(json.dumps(out, indent=1, default=str))


if __name__ == '__main__':
    main()
