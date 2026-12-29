"""A2 bar-level backtester for the pre-registered candidates (docs/A2_STRATEGY_RULES.md).

Causality: a strategy sees bars only up to the signal bar i (it scans forward one bar at a time and
returns at the first bar whose close completes the setup). Entry is at bar i+1 open. The test period
is cut off BEFORE strategies run unless unlock_test=True, so development runs cannot see it.

Execution (pessimistic): same-bar stop+target -> stop; stop gapped through -> fill at bar open;
target fills at the target price only; session exit at NY 15:55 bar open.
"""
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from bekos import risk

NY = ZoneInfo('America/New_York')
DEV_END_UTC = pd.Timestamp('2026-06-01', tz='UTC')   # DECISIONS: Strateji seçim protokolü
STOP_BUFFER = 0.20
MIN_STOP = 1.00
EXIT_NY = (15, 55)


@dataclass
class Signal:
    i: int            # signal bar index (setup complete at its close)
    side: str         # 'buy' | 'sell'
    stop: float
    target: float | None = None   # absolute level (SB) or None -> rr based
    rr: float | None = None
    min_rr: float = 0.0


@dataclass
class Trade:
    strategy: str
    side: str
    entry_ts: pd.Timestamp
    exit_ts: pd.Timestamp
    entry: float
    exit: float
    stop: float
    target: float
    exit_reason: str
    path_ts: list = field(default_factory=list)      # bar open times while in trade
    path_worst: list = field(default_factory=list)   # worst exit-side price per bar


def prepare(df):
    """Add NY clock and trading-day key. tday = NY date of (ny_time + 4h): Asia 20:00 belongs to next day."""
    df = df.reset_index(drop=True).copy()
    ny = df['ts_utc'].dt.tz_convert(NY)
    df['ny_hm'] = ny.dt.hour * 100 + ny.dt.minute
    df['tday'] = (ny + pd.Timedelta(hours=4)).dt.date
    return df


def in_window(hm, start, end):
    return (hm >= start) & (hm <= end)


def fvg_at(h, l, o, c, i, side, min_size):
    """3-candle FVG completed at bar i (needs i-2, i-1, i only)."""
    if i < 2:
        return False
    if side == 'buy':
        gap = l[i] - h[i - 2]
        return gap >= min_size and c[i - 1] > o[i - 1]
    gap = l[i - 2] - h[i]
    return gap >= min_size and c[i - 1] < o[i - 1]


def day_slices(df):
    out = {}
    for k, idx in df.groupby('tday').indices.items():
        out[k] = idx
    return out


def _range(df, idx, start, end):
    m = in_window(df['ny_hm'].values[idx], start, end)
    sel = idx[m]
    if len(sel) == 0:
        return None
    return df['high'].values[sel].max(), df['low'].values[sel].min()


def _sweep_fvg(df, idx, win, lo_level, hi_level, fvg_min, target_mode, k, min_rr=0.0):
    """Generic: in window, sweep below lo_level (buy) / above hi_level (sell), then FVG closing back inside."""
    h, l, o, c, hm = (df[x].values for x in ('high', 'low', 'open', 'close', 'ny_hm'))
    swept = {'buy': None, 'sell': None}   # running extreme since sweep
    for i in idx:
        if not (win[0] <= hm[i] <= win[1]):
            continue
        if lo_level is not None and l[i] < lo_level:
            swept['buy'] = l[i] if swept['buy'] is None else min(swept['buy'], l[i])
        elif swept['buy'] is not None:
            swept['buy'] = min(swept['buy'], l[i])
        if hi_level is not None and h[i] > hi_level:
            swept['sell'] = h[i] if swept['sell'] is None else max(swept['sell'], h[i])
        elif swept['sell'] is not None:
            swept['sell'] = max(swept['sell'], h[i])
        for side in ('buy', 'sell'):
            ext = swept[side]
            if ext is None or not fvg_at(h, l, o, c, i, side, fvg_min):
                continue
            if side == 'buy' and c[i] > lo_level:
                tgt = hi_level if target_mode == 'level' else None
                return Signal(i, 'buy', ext - STOP_BUFFER, tgt, None if target_mode == 'level' else k, min_rr)
            if side == 'sell' and c[i] < hi_level:
                tgt = lo_level if target_mode == 'level' else None
                return Signal(i, 'sell', ext + STOP_BUFFER, tgt, None if target_mode == 'level' else k, min_rr)
    return None


def sig_silver_bullet(df, idx, fvg_min):
    rng = _range(df, idx, 900, 955)
    if rng is None:
        return None
    return _sweep_fvg(df, idx, (1000, 1055), rng[1], rng[0], fvg_min, 'level', None, min_rr=1.5)


def _asia(df, idx):
    hm = df['ny_hm'].values[idx]
    sel = idx[hm >= 2000]
    if len(sel) == 0:
        return None
    return df['high'].values[sel].max(), df['low'].values[sel].min()


def sig_asia_sweep(df, idx, k):
    a = _asia(df, idx)
    if a is None:
        return None
    return _sweep_fvg(df, idx, (200, 455), a[1], a[0], 1.0, 'rr', k)


def sig_smt(df, idx, k):
    a = _asia(df, idx)
    if a is None or 'x_high' not in df:
        return None
    hm = df['ny_hm'].values[idx]
    sel = idx[hm >= 2000]
    xa_hi, xa_lo = np.nanmax(df['x_high'].values[sel]), np.nanmin(df['x_low'].values[sel])
    if np.isnan(xa_hi) or np.isnan(xa_lo):
        return None
    h, l, o, c, xh, xl = (df[x].values for x in ('high', 'low', 'open', 'close', 'x_high', 'x_low'))
    x_swept_lo = x_swept_hi = False
    pending = None   # (side, bar_of_smt, extreme)
    for i in idx:
        if not (200 <= df['ny_hm'].values[i] <= 1055):
            continue
        if np.isnan(xl[i]):
            continue
        x_swept_lo |= xl[i] < xa_lo
        x_swept_hi |= xh[i] > xa_hi
        if pending is None:
            if l[i] < a[1] and not x_swept_lo:
                pending = ['buy', i, l[i]]
            elif h[i] > a[0] and not x_swept_hi:
                pending = ['sell', i, h[i]]
            continue
        side, i0, ext = pending
        pending[2] = min(ext, l[i]) if side == 'buy' else max(ext, h[i])
        if i - i0 > 6:
            pending = None
            continue
        if fvg_at(h, l, o, c, i, side, 1.0):
            stop = pending[2] - STOP_BUFFER if side == 'buy' else pending[2] + STOP_BUFFER
            return Signal(i, side, stop, None, k)
    return None


def sig_orb(df, idx, k):
    rng = _range(df, idx, 800, 825)
    if rng is None:
        return None
    hi, lo = rng
    mid = (hi + lo) / 2
    c, hm = df['close'].values, df['ny_hm'].values
    for i in idx:
        if 830 <= hm[i] <= 1055:
            if c[i] > hi:
                return Signal(i, 'buy', mid, None, k)
            if c[i] < lo:
                return Signal(i, 'sell', mid, None, k)
    return None


STRATEGIES = {
    'SB': (sig_silver_bullet, 'fvg_min', (0.5, 1.0, 2.0)),
    'AS': (sig_asia_sweep, 'k', (1.5, 2.0, 3.0)),
    'SMT': (sig_smt, 'k', (1.5, 2.0, 3.0)),
    'ORB': (sig_orb, 'k', (1.5, 2.0, 3.0)),
}


def execute(df, sig, name, spread_override=None):
    """Simulate one signal; returns Trade or None (skipped). Uses bars i+1.. only."""
    j = sig.i + 1
    if j >= len(df) or df['tday'].values[j] != df['tday'].values[sig.i]:
        return None
    o, h, l, sp, hm = (df[x].values for x in ('open', 'high', 'low', 'spread_price', 'ny_hm'))
    spread = (lambda n: spread_override) if spread_override is not None else (lambda n: sp[n])
    if (hm[j] // 100, hm[j] % 100) >= EXIT_NY or hm[j] >= 1600 and hm[j] < 2000:
        return None
    entry = o[j] + spread(j) if sig.side == 'buy' else o[j]
    risk_px = entry - sig.stop if sig.side == 'buy' else sig.stop - entry
    if risk_px < MIN_STOP:
        return None
    if sig.target is not None:
        target = sig.target
        reward = target - entry if sig.side == 'buy' else entry - target
        if reward <= 0 or reward / risk_px < sig.min_rr:
            return None
    else:
        target = entry + sig.rr * risk_px if sig.side == 'buy' else entry - sig.rr * risk_px
    t = Trade(name, sig.side, df['ts_utc'].iloc[j], None, entry, None, sig.stop, target, None)
    n = j
    while n < len(df) and df['tday'].values[n] == df['tday'].values[sig.i]:
        if (hm[n] // 100, hm[n] % 100) >= EXIT_NY and hm[n] < 2000:
            px = o[n] if sig.side == 'buy' else o[n] + spread(n)
            return _close(t, df, n, px, 'session_end')
        if sig.side == 'buy':
            worst = l[n]
            t.path_ts.append(df['ts_utc'].iloc[n]); t.path_worst.append(worst)
            if l[n] <= sig.stop:
                return _close(t, df, n, min(sig.stop, o[n]), 'stop')
            if h[n] >= target:
                return _close(t, df, n, target, 'target')
        else:
            ask_h, ask_l, ask_o = h[n] + spread(n), l[n] + spread(n), o[n] + spread(n)
            t.path_ts.append(df['ts_utc'].iloc[n]); t.path_worst.append(ask_h)
            if ask_h >= sig.stop:
                return _close(t, df, n, max(sig.stop, ask_o), 'stop')
            if ask_l <= target:
                return _close(t, df, n, target, 'target')
        n += 1
    # data ended inside the day: close at last available close (bid side)
    n -= 1
    px = df['close'].values[n] if sig.side == 'buy' else df['close'].values[n] + spread(n)
    return _close(t, df, n, px, 'data_end')


def _close(t, df, n, px, reason):
    t.exit_ts, t.exit, t.exit_reason = df['ts_utc'].iloc[n], float(px), reason
    return t


def add_htf(df, span=50):
    """F1: H1 bars built from M5. H1 bar for hour h is usable once h+1h <= known_at of the M5 bar
    (the hour has ended). Clarification of the pre-registration: hours cut short by session breaks
    still close at h+1h. Adds htf_close, htf_ema, htf_n (number of completed H1 bars)."""
    hour = df['ts_utc'].dt.floor('h')
    h1 = df.groupby(hour)['close'].last().rename('htf_close').to_frame()
    h1['htf_ema'] = h1['htf_close'].ewm(span=span, adjust=False).mean()
    h1['htf_n'] = np.arange(1, len(h1) + 1)
    h1['h_end'] = h1.index + pd.Timedelta(hours=1)
    h1 = h1.reset_index(drop=True).sort_values('h_end')
    left = df[['known_at_utc']].reset_index().sort_values('known_at_utc')
    m = pd.merge_asof(left, h1, left_on='known_at_utc', right_on='h_end', direction='backward')
    m = m.set_index('index').sort_index()
    out = df.copy()
    for c in ('htf_close', 'htf_ema', 'htf_n'):
        out[c] = m[c].values
    return out


def filt_htf(df, sig):
    n = df['htf_n'].values[sig.i]
    if np.isnan(n) or n < 50:
        return False
    c, e = df['htf_close'].values[sig.i], df['htf_ema'].values[sig.i]
    return c > e if sig.side == 'buy' else c < e


def make_filt_kronos(pred_mean_by_ts):
    """F2: pred_mean_by_ts maps signal-bar ts_utc -> mean of predicted 12 closes (precomputed)."""
    def f(df, sig):
        p = pred_mean_by_ts.get(df['ts_utc'].iloc[sig.i])
        if p is None:  # <400 bars of history -> no forecast -> reject (same as F1 with <50 hours)
            return False
        c = df['close'].values[sig.i]
        return p > c if sig.side == 'buy' else p < c
    return f


def run_strategy(df, name, param, spread_override=None, filt=None):
    fn, pname, _ = STRATEGIES[name]
    trades = []
    for _, idx in day_slices(df).items():
        sig = fn(df, idx, param)
        if sig is not None and filt is not None and not filt(df, sig):
            continue
        if sig is not None:
            tr = execute(df, sig, name, spread_override)
            if tr is not None:
                trades.append(tr)
    return trades


def load_m5(processed_dir, symbol):
    files = sorted(Path(processed_dir).glob(f'mt5_{symbol}_M5_*.parquet'))
    if not files:
        raise FileNotFoundError(symbol)
    return pd.read_parquet(files[-1])


def build_frame(processed_dir, unlock_test=False):
    xau = load_m5(processed_dir, 'XAUUSD')
    xag = load_m5(processed_dir, 'XAGUSD')[['ts_utc', 'high', 'low']].rename(columns={'high': 'x_high', 'low': 'x_low'})
    df = xau.merge(xag, on='ts_utc', how='left')
    if not unlock_test:
        df = df[df['ts_utc'] < DEV_END_UTC]
    return prepare(df)


# ---------------- Single-account simulation (risk gate sizing) ----------------

def simulate_account(trades, rules):
    """One account from the first trade. Every trade passes through risk.evaluate (deterministic sizing).
    Returns dict with equity curve (by exit), intrabar worst equity, rejections and summary."""
    bal = peak = rules.initial_balance
    day, dsb = None, bal
    curve, rejected, taken, worst_dd, worst_day = [], {}, 0, 0.0, 0.0
    day_low = bal
    for t in trades:
        d = t.entry_ts.date()
        if d != day:
            if day is not None:
                worst_day = max(worst_day, (dsb - day_low) / rules.initial_balance)
            day, dsb, day_low = d, bal, bal
        dec = risk.evaluate(rules, risk.OrderIntent('x', t.side, t.entry, t.stop, 0.0),
                            risk.AccountState(balance=bal, equity=bal, day_start_balance=dsb, day_start_equity=dsb))
        if not dec.allow:
            rejected[dec.reasons[0]] = rejected.get(dec.reasons[0], 0) + 1
            continue
        sgn = 1 if t.side == 'buy' else -1
        comm = risk.commission_usd(rules, dec.lots, t.entry)
        for w in t.path_worst:   # intrabar worst equity while in trade
            eq = bal - comm / 2 + dec.lots * rules.contract_size * (w - t.entry) * sgn
            day_low = min(day_low, eq)
            worst_dd = max(worst_dd, (peak - eq) / peak)
        bal += dec.lots * rules.contract_size * (t.exit - t.entry) * sgn - comm
        day_low = min(day_low, bal)
        peak = max(peak, bal)
        worst_dd = max(worst_dd, (peak - bal) / peak)
        taken += 1
        curve.append((t.exit_ts.isoformat(), round(bal, 2)))
    if day is not None:
        worst_day = max(worst_day, (dsb - day_low) / rules.initial_balance)
    months = {}
    prev = rules.initial_balance
    for ts, b in curve:
        months[ts[:7]] = b
    m_ret, last = [], rules.initial_balance
    for k in sorted(months):
        m_ret.append((months[k] - last) / last)
        last = months[k]
    return {'final_balance': round(bal, 2), 'return_pct': round(100 * (bal / rules.initial_balance - 1), 2),
            'max_dd_pct': round(100 * worst_dd, 2), 'worst_day_pct': round(100 * worst_day, 2),
            'trades_taken': taken, 'rejected': rejected,
            'months': len(m_ret), 'months_positive': int(sum(r > 0 for r in m_ret)),
            'curve': curve}


def trade_stats(trades, rules):
    if not trades:
        return {'n': 0}
    r = []
    for t in trades:
        risk_px = abs(t.entry - t.stop)
        sgn = 1 if t.side == 'buy' else -1
        cost_r = 2 * t.entry * rules.commission_rate / risk_px   # commission per unit, in R
        r.append((t.exit - t.entry) * sgn / risk_px - cost_r)
    r = np.array(r)
    eq = np.cumsum(r)
    dd = float((np.maximum.accumulate(np.concatenate([[0], eq]))[1:] - eq).max())
    return {'n': len(r), 'win_pct': round(100 * float((r > 0).mean()), 1), 'avg_R': round(float(r.mean()), 3),
            'total_R': round(float(r.sum()), 2), 'max_dd_R': round(dd, 2),
            'exits': {k: sum(t.exit_reason == k for t in trades) for k in ('target', 'stop', 'session_end', 'data_end')}}
