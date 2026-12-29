"""v8 session breakout legs (docs/STRATEGY_SEARCH_V8.md): breakout on a 5m close, fill at the next open."""
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Leg:
    path: str
    start: int       # minutes ET
    range_bars: int
    entry_end: int   # entry signals use bars range_bars .. entry_end-1
    nbars: int
    tick: float
    pv: float


LEGS = {'MNQ': Leg('data/derived/lse_mnq_m5_lab_input_2019-05_2026-11.csv', 570, 6, 30, 78, 0.25, 2.0),
        'GC': Leg('data/raw/lse_v5_5m/GOLD_5m_2019-05_2026-11.parquet', 1140, 84, 120, 156, 0.10, 10.0),
        'CL': Leg('data/raw/lse_v5_5m/CRUDEOIL_5m_2019-05_2026-11.parquet', 540, 6, 24, 66, 0.01, 100.0)}


def load(leg):
    d = pd.read_csv(leg.path) if leg.path.endswith('.csv') else pd.read_parquet(leg.path)
    et = pd.to_datetime(d['ts_utc'] if 'ts_utc' in d else d['time'], utc=True).dt.tz_convert('America/New_York')
    mins = et.dt.hour * 60 + et.dt.minute
    j = ((mins - leg.start) % 1440) // 5
    keep = (j < leg.nbars).to_numpy()
    naive = et.dt.tz_localize(None)
    day = (naive - pd.to_timedelta(j * 5, unit='min')).dt.normalize()
    if leg.start + leg.nbars * 5 > 1440:
        day = day + pd.Timedelta(days=1)          # label by the date the session ends
    days = pd.DatetimeIndex(day[keep].unique()).sort_values()
    r, c = days.get_indexer(pd.DatetimeIndex(day[keep])), j[keep].to_numpy()
    A = {}
    for k in ('open', 'high', 'low', 'close'):
        A[k] = np.full((len(days), leg.nbars), np.nan)
        A[k][r, c] = d[k].to_numpy()[keep]
    A['days'] = days
    A['full'] = ~np.isnan(A['close']).any(axis=1)
    return A


def run(A, leg, variant, cost_mult=1.0):
    """Per valid session: net R, worst mark in R (conservative, incl. entry cost), 0 when no trade."""
    rows = []
    side_cost = cost_mult * (0.75 / leg.pv + 2 * leg.tick)
    for d in np.flatnonzero(A['full']):
        O, H, L, C = (A[k][d] for k in ('open', 'high', 'low', 'close'))
        hi, lo = H[:leg.range_bars].max(), L[:leg.range_bars].min()
        net = worst = 0.0
        for s in range(leg.range_bars, leg.entry_end):
            side = 1 if C[s] > hi else (-1 if C[s] < lo else 0)
            if not side:
                continue
            e, stop = O[s + 1], lo if side == 1 else hi
            risk = side * (e - stop)
            if risk <= leg.tick:
                break
            target, x = e + side * 2 * risk, None
            mae = 0.0
            for b in range(s + 1, leg.nbars):
                adv = L[b] if side == 1 else H[b]
                fav = H[b] if side == 1 else L[b]
                if side * (adv - stop) <= 0:
                    x = stop if side * (O[b] - stop) > 0 else O[b]
                    break
                mae = min(mae, side * (adv - e))
                if variant == 'R2' and side * (fav - target) >= leg.tick:
                    x = target
                    break
            if x is None:
                x = C[-1]
            pts = side * (x - e)
            net = (pts - 2 * side_cost) / risk
            worst = min(net, (min(mae, pts) - side_cost) / risk)
            break
        rows.append((A['days'][d], net, worst))
    return pd.DataFrame(rows, columns=['day', 'r', 'worst']).set_index('day')
