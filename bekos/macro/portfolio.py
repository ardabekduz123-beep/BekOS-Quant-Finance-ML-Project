"""Portfolio construction and execution (STRATEGY_SEARCH_V2.md section 4).

Positions are weights = notional / equity. Target at bar i (instrument's own calendar) uses data
up to the close of i; it is executed at the open of bar i+1. Return of bar i+1 (compounded):
    (1 + h_i * overnight) * (1 + h_{i+1} * intraday - cost * |h_{i+1} - h_i|) - 1 - financing
Overnight return is 0 on Treasury roll days (data.py). Weights are reset to target at each open
(no price drift between rebalances; inside the dead band the weight is kept constant, which
implies small untracked drift trades). Financing for weekend/holiday days is booked on the next
bar. The 6x gross cap is applied to targets; realised gross is measured and reported.
"""
import numpy as np
import pandas as pd

from .signals import span, vol_daily

TARGET_VOL = 0.10
MAX_LEV_INSTRUMENT = 4.0
MAX_GROSS = 6.0
BUFFER = 0.10
FINANCING = 0.02
COST_BPS = dict(fx=1.0, equity=2.0, bond=1.5, metal=3.0, energy=5.0, ag=8.0, crypto=10.0)


def risk_budget(classes):
    by = {}
    for s, c in classes.items():
        by.setdefault(c, []).append(s)
    return {s: TARGET_VOL / (len(by) * len(by[c])) for s, c in classes.items()}


def targets(signals, data, classes):
    """Raw target weights per instrument (own index), then gross cap on a common calendar."""
    budget = risk_budget({s: classes[s] for s in signals})
    raw = {}
    for s, sig in signals.items():
        c = classes[s]
        ann = np.sqrt(365.0 if c == 'crypto' else 252.0)
        sigma = vol_daily(data[s], c) * ann
        w = (sig * budget[s] / sigma).clip(-MAX_LEV_INSTRUMENT, MAX_LEV_INSTRUMENT)
        raw[s] = w.fillna(0.0)
    cal = pd.DataFrame(raw).sort_index().ffill().fillna(0.0)
    gross = cal.abs().sum(axis=1)
    # use the previous calendar day's gross: daily closes differ by up to ~3h across venues
    # (crypto 00:00 UTC vs US 21:00 UTC), so same-day gross could carry later information
    scale = (MAX_GROSS / gross).clip(upper=1.0).shift(1).fillna(1.0)
    out = {}
    for s, w in raw.items():
        out[s] = w * scale.reindex(w.index).fillna(1.0)
    return out


def execute(target, df, cls, cost_mult=1.0, fin=None, symbol=None):
    """Return per-bar DataFrame: held weight, gross pnl, cost, financing, net pnl (own index).
    fin=None: v2 model (FINANCING x |h|, 365 days). fin=CFDFinancing: v3 sign-dependent rates,
    v3 cost table and bond roll cost (2 x cost x |h| on roll days)."""
    o, c = df['open'].to_numpy(), df['close'].to_numpy()
    on = df['ret_on'].to_numpy() if 'ret_on' in df else np.r_[np.nan, o[1:] / c[:-1] - 1]
    intra = c / o - 1
    tgt = target.reindex(df.index).fillna(0.0).to_numpy()
    days = np.r_[1, np.diff(df.index.values).astype('timedelta64[D]').astype(float)]
    table = fin.cost_bps if fin is not None else COST_BPS
    cost_rate = table[cls] * 1e-4 * cost_mult
    if fin is not None:
        r_long, r_short, divisor = fin.rates(symbol, cls, df.index)
    roll = df['roll'].to_numpy() if (fin is not None and fin.roll_cost and 'roll' in df) else np.zeros(len(df), bool)
    n = len(c)
    h = np.zeros(n)
    gross, cost, fcost = np.zeros(n), np.zeros(n), np.zeros(n)
    for i in range(1, n):
        prev = h[i - 1]
        want = tgt[i - 1]                      # decided at close i-1, filled at open i
        new = prev if abs(want - prev) < BUFFER * abs(prev) else want
        h[i] = new
        g_on = 0.0 if np.isnan(on[i]) else prev * on[i]
        cost[i] = cost_rate * abs(new - prev) * (1 + g_on)
        gross[i] = (1 + g_on) * (1 + new * intra[i]) - 1
        if fin is None:
            fcost[i] = FINANCING * abs(prev) * days[i] / 365.0
        else:   # rate set at the previous bar, applied to the weight held since then
            rate = r_long[i - 1] if prev > 0 else r_short[i - 1]
            fcost[i] = abs(prev) * rate * days[i] / divisor
        if roll[i]:
            cost[i] += 2 * cost_rate * abs(prev)
    out = pd.DataFrame(dict(h=h, gross=gross, cost=cost, fin=fcost), index=df.index)
    out['net'] = out.gross - out.cost - out.fin
    return out


def run_portfolio(signals, data, classes, cost_mult=1.0, fin=None):
    tg = targets(signals, data, classes)
    legs = {s: execute(tg[s], data[s], classes[s], cost_mult, fin, s) for s in tg}
    net = pd.DataFrame({s: l['net'] for s, l in legs.items()}).sort_index().fillna(0.0)
    return net, legs


def held_gross(legs):
    held = pd.DataFrame({s: l['h'] for s, l in legs.items()}).sort_index().ffill().fillna(0.0)
    return held.abs().sum(axis=1)
