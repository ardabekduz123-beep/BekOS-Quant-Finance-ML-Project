"""Strategy Search v5: the v4 N2 Noise Area rule, generalised to any session (docs/STRATEGY_SEARCH_V5.md).

bekos/intramom.py (v4) is left untouched; with the MNQ spec this module must reproduce v4's N2 daily
returns exactly (tested). Decision at the close of check bar j, fill at the open of bar j+1, flat at
the session close. Rolls: v4 rule for MNQ ('mnq'); median-based rule for v5 instruments ('median').
"""
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd


ROLL_K = 10   # v5 amendment 2026-11-29 (before any strategy result): 5 flagged ~3-5x too many rolls


@dataclass(frozen=True)
class Spec:
    code: str
    path: str
    open: str            # 'HH:MM' ET
    close: str
    tick: float
    point_value: float
    commission: float     # USD per side per contract
    slip_ticks: float = 2.0
    roll_mode: str = 'median'

    @property
    def nbars(self):
        o, c = (int(x[:2]) * 60 + int(x[3:]) for x in (self.open, self.close))
        return (c - o) // 5

    @property
    def checks(self):
        return list(range(5, self.nbars - 6, 6))      # closes at open+30, +60, ..., close-30

    def cost_frac(self, px):
        return (self.slip_ticks * self.tick * self.point_value + self.commission) / (px * self.point_value)


SPECS = {
    'MNQ': Spec('MNQ', 'data/derived/lse_mnq_m5_lab_input_2019-05_2026-11.csv', '09:30', '16:00', 0.25, 2.0, 0.75,
                roll_mode='mnq'),
    'ES': Spec('ES', 'data/raw/lse_v5_5m/SP500_5m_2019-05_2026-11.parquet', '09:30', '16:00', 0.25, 50.0, 2.5),
    'RTY': Spec('RTY', 'data/raw/lse_v5_5m/RUSSELL2000_5m_2019-05_2026-11.parquet', '09:30', '16:00', 0.10, 50.0, 2.5),
    'YM': Spec('YM', 'data/raw/lse_v5_5m/DOW_5m_2019-05_2026-11.parquet', '09:30', '16:00', 1.0, 5.0, 2.5),
    'GC': Spec('GC', 'data/raw/lse_v5_5m/GOLD_5m_2019-05_2026-11.parquet', '08:20', '13:30', 0.10, 100.0, 2.5),
    'CL': Spec('CL', 'data/raw/lse_v5_5m/CRUDEOIL_5m_2019-05_2026-11.parquet', '09:00', '14:30', 0.01, 1000.0, 2.5),
    'TY': Spec('TY', 'data/raw/lse_v5_5m/US10Y_5m_2019-05_2026-11.parquet', '08:20', '15:00', 1 / 64, 1000.0, 2.5),
}


def _read(path):
    p = Path(path)
    if p.suffix == '.csv':
        d = pd.read_csv(p)
        d['ts'] = pd.to_datetime(d['ts_utc'], utc=True)
    else:
        d = pd.read_parquet(p)
        d['ts'] = pd.to_datetime(d['time'], utc=True)
    return d.sort_values('ts').reset_index(drop=True)


def _rolls(d, mode):
    gap = np.log(d['open'] / d['close'].shift())
    dt = d['ts'].diff()
    et = d['et']
    if mode == 'mnq':
        hm = et.dt.strftime('%H:%M')
        m = ((hm == '18:00') & (dt == pd.Timedelta(minutes=65)) & et.dt.month.isin([3, 6, 9, 12])
             & et.dt.day.between(8, 21) & (gap.abs() > 0.006))
        return d.loc[m, 'et'].to_numpy(), gap[m].to_numpy()
    reopen = (dt >= pd.Timedelta(minutes=45)) & (dt < pd.Timedelta(hours=12))   # daily maintenance break, not weekends
    g = gap[reopen].abs()
    med = g.rolling(60, min_periods=20).median().shift(1)
    m_idx = g.index[(g > ROLL_K * med) & med.notna()]
    return d.loc[m_idx, 'et'].to_numpy(), gap[m_idx].to_numpy()


def load(spec):
    d = _read(spec.path)
    d['et'] = d['ts'].dt.tz_convert('America/New_York')
    roll_ts, roll_g = _rolls(d, spec.roll_mode)
    hm = d['et'].dt.strftime('%H:%M')
    o_min = int(spec.open[:2]) * 60 + int(spec.open[3:])
    ses = d[(hm >= spec.open) & (hm < spec.close)].copy()
    ses['j'] = ((ses['et'].dt.hour * 60 + ses['et'].dt.minute) - o_min) // 5
    ses['day'] = ses['et'].dt.date
    days = sorted(ses['day'].unique())
    n, D = spec.nbars, len(days)
    arr = {k: np.full((D, n), np.nan) for k in ('open', 'high', 'low', 'close', 'volume')}
    di = {x: i for i, x in enumerate(days)}
    rows, cols = ses['day'].map(di).to_numpy(), ses['j'].to_numpy()
    for k in arr:
        arr[k][rows, cols] = ses[k].to_numpy()
    full = ~np.isnan(arr['close']).any(axis=1)
    grp = ses.groupby('day')
    last_close = grp['close'].last().reindex(days).to_numpy()
    first_ts = grp['et'].first().reindex(days).to_numpy()
    last_ts = grp['et'].last().reindex(days).to_numpy()
    prev_adj = np.full(D, np.nan)
    for i in range(1, D):
        m = (roll_ts > last_ts[i - 1]) & (roll_ts < first_ts[i])
        prev_adj[i] = last_close[i - 1] * float(np.exp(roll_g[m].sum()))
    return dict(spec=spec, days=pd.to_datetime(days), full=full, prev_adj=prev_adj, last_close=last_close,
                rolls=[str(t) for t in roll_ts], **arr)


def noise_sigma(D, lookback=14):
    move = np.abs(D['close'] / D['open'][:, [0]] - 1)
    sig = np.full(move.shape, np.nan)
    idx = np.flatnonzero(D['full'])
    for k, d in enumerate(idx):
        if k >= lookback:
            sig[d] = move[idx[k - lookback:k]].mean(axis=0)
    return sig


def run_n2(D, cost_mult=1.0, sig=None):
    """Daily net return of N2 at 1x (NaN on non-trading days) and number of order changes per day."""
    spec = D['spec']
    sig = noise_sigma(D) if sig is None else sig
    O, H, L, C, V = D['open'], D['high'], D['low'], D['close'], D['volume']
    out = np.full(len(C), np.nan)
    trades = np.zeros(len(C), int)
    last = spec.nbars - 1
    for d in range(len(C)):
        if not D['full'][d] or np.isnan(sig[d]).any() or np.isnan(D['prev_adj'][d]):
            continue
        up, dn = max(O[d, 0], D['prev_adj'][d]), min(O[d, 0], D['prev_adj'][d])
        tp = (H[d] + L[d] + C[d]) / 3
        cv = np.cumsum(V[d])
        vwap = np.where(cv > 0, np.cumsum(tp * V[d]) / np.where(cv > 0, cv, 1), C[d])
        pos, entry, ret = 0, None, 0.0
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
                    ret += pos * (fill / entry - 1)
                ret -= cost_mult * abs(new - pos) * spec.cost_frac(fill)
                trades[d] += 1
                pos, entry = new, (fill if new else None)
        if pos:
            px = C[d, last]
            ret += pos * (px / entry - 1) - cost_mult * abs(pos) * spec.cost_frac(px)
        out[d] = ret
    return out, trades


def daily_vol(D, lookback=20):
    r = D['last_close'] / D['prev_adj'] - 1
    out = np.full(len(r), np.nan)
    idx = np.flatnonzero(D['full'])
    for k, d in enumerate(idx):
        if k >= lookback:
            out[d] = np.std(r[idx[k - lookback:k]], ddof=1)
    return out
