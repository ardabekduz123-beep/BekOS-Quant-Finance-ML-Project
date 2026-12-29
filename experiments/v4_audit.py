"""v4 audit (TRAIN period only, 2019-05..2022-12): an independent, row-by-row re-implementation of the
Noise Area rules straight from the raw 5m CSV (no shared code with bekos/intramom.py except the
constants of the pre-registration), compared day by day with the engine. Also traces sample days.

    .venv/Scripts/python experiments/v4_audit.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bekos import intramom as IM  # noqa: E402

END = pd.Timestamp('2022-12-31')
CHECK_TIMES = [f'{h:02d}:{m:02d}' for h in range(10, 16) for m in (0, 30)]   # 10:00 .. 15:30


def independent(variant):
    raw = pd.read_csv(IM.DATA)
    raw['et'] = pd.to_datetime(raw['ts_utc'], utc=True).dt.tz_convert('America/New_York')
    raw = raw[raw['et'].dt.tz_localize(None) <= END + pd.Timedelta(days=1)]
    raw['bar_close'] = (raw['et'] + pd.Timedelta(minutes=5)).dt.strftime('%H:%M')   # timestamp = bar open
    raw['date'] = raw['et'].dt.date
    rth = raw[(raw['et'].dt.strftime('%H:%M') >= '09:30') & (raw['et'].dt.strftime('%H:%M') < '16:00')]
    days = []
    for date, g in rth.groupby('date'):
        g = g.set_index('bar_close')
        days.append((date, g))
    # roll gaps from the raw stream (same rule as the pre-registration)
    r = raw.reset_index(drop=True)
    gap = np.log(r['open'] / r['close'].shift())
    dt = pd.to_datetime(r['ts_utc'], utc=True).diff()
    roll = ((r['et'].dt.strftime('%H:%M') == '18:00') & (dt == pd.Timedelta(minutes=65))
            & r['et'].dt.month.isin([3, 6, 9, 12]) & r['et'].dt.day.between(8, 21) & (gap.abs() > 0.006))
    rolls = list(zip(r.loc[roll, 'et'], gap[roll]))
    out, trace = {}, {}
    full_hist = []           # (date, abs move by bar_close, open) for full days
    prev_close, prev_close_t = None, None
    daily_rets = []
    for date, g in days:
        full = len(g) == 78
        o930 = g['open'].iloc[0]
        if prev_close is not None:
            adj = sum(gg for t, gg in rolls if prev_close_t < t < g['et'].iloc[0])
            pc = prev_close * np.exp(adj)
        else:
            pc = None
        if full and pc is not None and len(full_hist) >= 14:
            hist = full_hist[-14:]
            lev = 1.0
            if variant == 'N3':
                rets = [x[2] for x in hist]
                lev = min(4.0, 0.02 / np.std(rets, ddof=1))
            up_base, dn_base = max(o930, pc), min(o930, pc)
            tp = (g['high'] + g['low'] + g['close']) / 3
            vwap = (tp * g['volume']).cumsum() / g['volume'].cumsum()
            pos, entry, ret, steps = 0, None, 0.0, []
            keys = list(g.index)
            for t in CHECK_TIMES:
                sig = np.mean([h[1][t] for h in hist])
                ub, lb = up_base * (1 + sig), dn_base * (1 - sig)
                c = g.loc[t, 'close']
                new = pos
                if variant == 'N1':
                    new = 1 if c > ub else (-1 if c < lb else pos)
                else:
                    ex = (pos == 1 and c < max(ub, vwap[t])) or (pos == -1 and c > min(lb, vwap[t]))
                    if ex:
                        new = 0
                    elif pos == 0:
                        new = 1 if c > ub else (-1 if c < lb else 0)
                if new != pos:
                    nxt = keys[keys.index(t) + 1]
                    fill = g.loc[nxt, 'open']
                    if pos:
                        ret += lev * pos * (fill / entry - 1)
                    ret -= lev * abs(new - pos) * 1.75 / (fill * 2)
                    pos, entry = new, (fill if new else None)
                steps.append(dict(t=t, close=c, ub=round(ub, 2), lb=round(lb, 2), vwap=round(vwap[t], 2), pos=pos))
            if pos:
                px = g['close'].iloc[-1]
                ret += lev * pos * (px / entry - 1) - lev * abs(pos) * 1.75 / (px * 2)
            out[pd.Timestamp(date)] = ret
            trace[str(date)] = dict(open=o930, prev_close_adj=round(pc, 2), lev=round(lev, 3), steps=steps)
        if full:
            move = (g['close'] / o930 - 1).abs()
            dret = g['close'].iloc[-1] / pc - 1 if pc is not None else np.nan
            full_hist.append((date, move, dret))
        prev_close, prev_close_t = g['close'].iloc[-1], g['et'].iloc[-1]
    return pd.Series(out), trace


def main():
    D = IM.load_days()
    sel = (D['days'] <= END)
    cache = {}
    report = {}
    for v in ('N1', 'N2', 'N3'):
        eng = pd.Series(IM.run(D, v, 1.0, cache), index=D['days'])[sel].dropna()
        ind, trace = independent(v)
        common = eng.index.intersection(ind.index)
        diff = (eng[common] - ind[common]).abs()
        report[v] = dict(engine_days=len(eng), independent_days=len(ind), common=len(common),
                         max_abs_diff=float(diff.max()), days_diff_gt_1e9=int((diff > 1e-9).sum()),
                         engine_sum=float(eng[common].sum()), independent_sum=float(ind[common].sum()))
        print(v, report[v])
        if v == 'N2':
            for day in ('2020-03-12', '2021-06-15', '2022-05-05'):
                if day in trace:
                    t = trace[day]
                    acts = [s for i, s in enumerate(t['steps']) if i == 0 or s['pos'] != t['steps'][i - 1]['pos']]
                    print(' trace', day, 'open', t['open'], 'prevC', t['prev_close_adj'], 'changes', acts[:6],
                          'ret', round(float(ind[pd.Timestamp(day)]), 5))
    Path('experiments/results/v4_audit.json').write_text(json.dumps(report, indent=1))


if __name__ == '__main__':
    main()
