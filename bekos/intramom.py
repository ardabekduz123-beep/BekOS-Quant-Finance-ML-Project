"""Strategy Search v4: published intraday momentum rules on MNQ 5m (docs/STRATEGY_SEARCH_V4.md).

N1/N2/N3  Noise Area (Zarattini, Aziz, Barbon 2024)
M1/M2/M3  last-30-minute momentum (Baltussen, Da, Lammers, Martens 2021; Gao et al. 2018)

Causality: day d uses bars of day d up to the decision bar plus completed earlier days. A decision at
the close of bar j is filled at the open of bar j+1. All positions are flat at the 16:00 close.
"""
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path('data/derived/lse_mnq_m5_lab_input_2019-05_2026-11.csv')
NBARS = 78                      # 09:30 .. 15:55 bar opens
CHECKS = list(range(5, 72, 6))  # bar j closes at 09:35 + 5j -> 10:00 (j=5), 10:30 (11), ..., 15:30 (71)
J_10, J_1530 = 5, 71
COST_PER_SIDE_USD = 1.75        # 0.75 commission + 0.5 pt x 2 USD
POINT_VALUE = 2.0
ROLL_GAP = 0.006


def load_days(path=DATA):
    """Return dict with day index, OHLCV arrays (D, 78), prev_close_adj (roll-adjusted), roll days."""
    d = pd.read_csv(path)
    d['ts'] = pd.to_datetime(d['ts_utc'], utc=True)
    d['et'] = d['ts'].dt.tz_convert('America/New_York')
    d = d.sort_values('ts').reset_index(drop=True)
    gap = np.log(d['open'] / d['close'].shift())
    dt = d['ts'].diff()
    hm = d['et'].dt.strftime('%H:%M')
    roll = ((hm == '18:00') & (dt == pd.Timedelta(minutes=65)) & d['et'].dt.month.isin([3, 6, 9, 12])
            & d['et'].dt.day.between(8, 21) & (gap.abs() > ROLL_GAP))
    roll_events = d.loc[roll, ['et']].assign(gap=gap[roll])
    d['day'] = d['et'].dt.date
    rth = d[(hm >= '09:30') & (hm < '16:00')].copy()
    rth['j'] = ((rth['et'].dt.hour * 60 + rth['et'].dt.minute) - 570) // 5
    days = sorted(rth['day'].unique())
    D = len(days)
    arr = {k: np.full((D, NBARS), np.nan) for k in ('open', 'high', 'low', 'close', 'volume')}
    di = {day: i for i, day in enumerate(days)}
    idx_d = rth['day'].map(di).to_numpy()
    idx_j = rth['j'].to_numpy()
    for k in arr:
        arr[k][idx_d, idx_j] = rth[k].to_numpy()
    full = ~np.isnan(arr['close']).any(axis=1)
    last_close = np.array([rth.loc[rth['day'] == day, 'close'].iloc[-1] for day in days])
    # roll-adjusted previous RTH close: scale by every roll gap that happened between the two sessions
    prev_adj = np.full(D, np.nan)
    roll_ts = roll_events['et'].to_numpy()
    roll_g = roll_events['gap'].to_numpy()
    day_open_ts = rth.groupby('day')['et'].first().reindex(days).to_numpy()
    day_close_ts = rth.groupby('day')['et'].last().reindex(days).to_numpy()
    for i in range(1, D):
        m = (roll_ts > day_close_ts[i - 1]) & (roll_ts < day_open_ts[i])
        prev_adj[i] = last_close[i - 1] * float(np.exp(roll_g[m].sum()))
    return dict(days=pd.to_datetime(days), full=full, prev_adj=prev_adj, last_close=last_close,
                rolls=[str(t) for t in roll_ts], **arr)


def daily_return(D):
    return D['last_close'] / D['prev_adj'] - 1


def noise_sigma(D, lookback=14):
    """sigma[d, j] = mean over the previous `lookback` FULL days of |close[., j] / open[., 0] - 1|."""
    move = np.abs(D['close'] / D['open'][:, [0]] - 1)
    sig = np.full(move.shape, np.nan)
    full_idx = np.flatnonzero(D['full'])
    for k, d in enumerate(full_idx):
        if k >= lookback:
            sig[d] = move[full_idx[k - lookback:k]].mean(axis=0)
    return sig


def vol_daily(D, lookback=14):
    r = pd.Series(daily_return(D))
    full = pd.Series(D['full'])
    out = np.full(len(r), np.nan)
    full_idx = np.flatnonzero(D['full'])
    rr = r.to_numpy()
    for k, d in enumerate(full_idx):
        if k >= lookback:
            w = rr[full_idx[k - lookback:k]]
            out[d] = np.std(w, ddof=1)
    return out


def _cost(lev, dpos, px, mult=1.0):
    return mult * lev * abs(dpos) * COST_PER_SIDE_USD / (px * POINT_VALUE)


def run_noise(D, variant, cost_mult=1.0, sig=None, vold=None):
    """variant in {'N1','N2','N3'}; returns daily net return array (NaN for non-trading days)."""
    sig = noise_sigma(D) if sig is None else sig
    vold = vol_daily(D) if vold is None else vold
    O, H, L, C, V = D['open'], D['high'], D['low'], D['close'], D['volume']
    out = np.full(len(C), np.nan)
    trades = np.zeros(len(C), int)
    for d in range(len(C)):
        if not D['full'][d] or np.isnan(sig[d]).any() or np.isnan(D['prev_adj'][d]):
            continue
        lev = 1.0
        if variant == 'N3':
            if np.isnan(vold[d]) or vold[d] <= 0:
                continue
            lev = min(4.0, 0.02 / vold[d])
        base_up = max(O[d, 0], D['prev_adj'][d])
        base_dn = min(O[d, 0], D['prev_adj'][d])
        tp = (H[d] + L[d] + C[d]) / 3
        cv = np.cumsum(V[d])
        vwap = np.where(cv > 0, np.cumsum(tp * V[d]) / np.where(cv > 0, cv, 1), C[d])
        pos, entry, ret = 0, None, 0.0
        for j in CHECKS:
            c = C[d, j]
            ub, lb = base_up * (1 + sig[d, j]), base_dn * (1 - sig[d, j])
            new = pos
            if variant == 'N1':
                if c > ub:
                    new = 1
                elif c < lb:
                    new = -1
            else:
                exited = False
                if pos == 1 and c < max(ub, vwap[j]):
                    new, exited = 0, True
                elif pos == -1 and c > min(lb, vwap[j]):
                    new, exited = 0, True
                if pos == 0 and not exited:
                    if c > ub:
                        new = 1
                    elif c < lb:
                        new = -1
            if new != pos:
                fill = O[d, j + 1]
                if pos != 0:
                    ret += lev * pos * (fill / entry - 1)
                ret -= _cost(lev, new - pos, fill, cost_mult)
                trades[d] += 1
                pos, entry = new, (fill if new != 0 else None)
        if pos != 0:
            px = C[d, NBARS - 1]
            ret += lev * pos * (px / entry - 1)
            ret -= _cost(lev, pos, px, cost_mult)
        out[d] = ret
    return out, trades


def run_last30(D, variant, cost_mult=1.0):
    """variant in {'M1','M2','M3'}."""
    O, C = D['open'], D['close']
    out = np.full(len(C), np.nan)
    for d in range(len(C)):
        if not D['full'][d] or np.isnan(D['prev_adj'][d]):
            continue
        r_rod = C[d, J_1530] / D['prev_adj'][d] - 1
        r_onfh = C[d, J_10] / D['prev_adj'][d] - 1
        if variant == 'M1':
            s = np.sign(r_rod)
        elif variant == 'M2':
            s = np.sign(r_onfh)
        else:
            s = np.sign(r_rod) if np.sign(r_rod) == np.sign(r_onfh) else 0.0
        if s == 0:
            out[d] = 0.0
            continue
        entry, exitp = O[d, J_1530 + 1], C[d, NBARS - 1]
        out[d] = s * (exitp / entry - 1) - _cost(1.0, 1, entry, cost_mult) - _cost(1.0, 1, exitp, cost_mult)
    return out


CONFIGS = ['N1', 'N2', 'N3', 'M1', 'M2', 'M3']


def run(D, cfg, cost_mult=1.0, cache=None):
    if cfg.startswith('N'):
        cache = cache if cache is not None else {}
        if 'sig' not in cache:
            cache['sig'], cache['vold'] = noise_sigma(D), vol_daily(D)
        r, _ = run_noise(D, cfg, cost_mult, cache['sig'], cache['vold'])
        return r
    return run_last30(D, cfg, cost_mult)
