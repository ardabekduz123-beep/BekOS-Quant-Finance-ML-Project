"""Signal families T1-T5 (STRATEGY_SEARCH_V2.md section 5). Every function uses data up to and
including bar i to produce the signal at bar i (known at that bar's close). Lookbacks are in
trading bars; for crypto (7 bars a week) they are scaled by 365/252 to cover the same time span.
"""
import numpy as np
import pandas as pd

CRYPTO_SCALE = 365 / 252


def span(n, cls):
    return int(round(n * CRYPTO_SCALE)) if cls == 'crypto' else int(n)


def adj_price(df):
    """Total-path price from (roll-adjusted) close-to-close returns."""
    return (1 + df['ret_cc'].fillna(0)).cumprod() * df['close'].iloc[0]


def vol_daily(df, cls, n=60):
    return df['ret_cc'].ewm(span=span(n, cls), min_periods=span(20, cls)).std()


def tsmom(px, cls, lookback):
    L = span(lookback, cls)
    return np.sign(px / px.shift(L) - 1)


def ewmac(px, cls, fast, slow, vol):
    f = px.ewm(span=span(fast, cls), adjust=False).mean()
    s = px.ewm(span=span(slow, cls), adjust=False).mean()
    raw = (f - s) / (px * vol)
    raw[px.index < px.index[0] + pd.Timedelta(days=int(slow * 1.5))] = np.nan  # warm-up
    return (raw.clip(-2, 2) / 2)


def donchian(px, cls, n):
    N, X = span(n, cls), span(n // 2, cls)
    hi, lo = px.rolling(N).max().shift(1), px.rolling(N).min().shift(1)
    xhi, xlo = px.rolling(X).max().shift(1), px.rolling(X).min().shift(1)
    out = np.full(len(px), np.nan)
    pos = 0.0
    p, h, l, eh, el = px.to_numpy(), hi.to_numpy(), lo.to_numpy(), xhi.to_numpy(), xlo.to_numpy()
    for i in range(len(p)):
        if np.isnan(h[i]):
            continue
        if p[i] > h[i]:
            pos = 1.0
        elif p[i] < l[i]:
            pos = -1.0
        elif pos > 0 and p[i] < el[i]:
            pos = 0.0
        elif pos < 0 and p[i] > eh[i]:
            pos = 0.0
        out[i] = pos
    return pd.Series(out, index=px.index)


T1 = [63, 126, 252]
T2 = [(16, 64), (32, 128), (64, 256)]
T3 = [50, 100]
T5 = [126, 252]


def configs():
    c = [dict(id=f'T1_L{L}', family='T1', L=L) for L in T1]
    c += [dict(id=f'T2_{f}_{s}', family='T2', fast=f, slow=s) for f, s in T2]
    c += [dict(id=f'T3_N{n}', family='T3', N=n) for n in T3]
    c += [dict(id='T4_blend', family='T4')]
    c += [dict(id=f'T5_L{L}', family='T5', L=L) for L in T5]
    return c


NEIGHBORS = {'T1_L63': ['T1_L126'], 'T1_L126': ['T1_L63', 'T1_L252'], 'T1_L252': ['T1_L126'],
             'T2_16_64': ['T2_32_128'], 'T2_32_128': ['T2_16_64', 'T2_64_256'], 'T2_64_256': ['T2_32_128'],
             'T3_N50': ['T3_N100'], 'T3_N100': ['T3_N50'], 'T5_L126': ['T5_L252'], 'T5_L252': ['T5_L126'],
             'T4_blend': []}


def instrument_signal(cfg, df, cls):
    px, vol = adj_price(df), vol_daily(df, cls)
    fam = cfg['family']
    if fam == 'T1':
        return tsmom(px, cls, cfg['L'])
    if fam == 'T2':
        return ewmac(px, cls, cfg['fast'], cfg['slow'], vol)
    if fam == 'T3':
        return donchian(px, cls, cfg['N'])
    if fam == 'T4':
        parts = [tsmom(px, cls, L) for L in T1] + [ewmac(px, cls, f, s, vol) for f, s in T2]
        return pd.concat(parts, axis=1).mean(axis=1, skipna=False)
    raise ValueError(fam)


def cross_sectional(cfg, data, classes, min_members=4):
    """T5: on the first bar of each month, within each class with >= 4 members, long the best and
    short the worst 12-1 style return (skip 21 bars) as of the previous bar; ties -> no change.
    Returns {symbol: signal Series on own index}."""
    L = cfg['L']
    out = {}
    by_cls = {}
    for s, c in classes.items():
        if s in data:
            by_cls.setdefault(c, []).append(s)
    for c, members in by_cls.items():
        if len(members) < min_members or c == 'crypto':
            continue
        mom = {}
        for s in members:
            px = adj_price(data[s])
            mom[s] = px.shift(span(21, c)) / px.shift(span(21 + L, c)) - 1
        frame = pd.DataFrame(mom).sort_index().ffill()
        # causal month boundary (Codex review): on the FIRST bar of each month, rank the momentum
        # as of the previous bar (last bar of the prior month, already in the past)
        prev = frame.shift(1)
        per = frame.index.to_period('M')
        firsts = frame.index[np.r_[True, per[1:] != per[:-1]]][1:]
        sig = pd.DataFrame(np.nan, index=firsts, columns=members)
        for d in firsts:
            r = prev.loc[d].dropna()
            if len(r) < min_members or r.idxmax() == r.idxmin():
                continue
            sig.loc[d] = 0.0
            sig.loc[d, r.idxmax()] = 1.0
            sig.loc[d, r.idxmin()] = -1.0
        full = sig.reindex(frame.index).ffill()
        for s in members:
            out[s] = full[s].reindex(data[s].index).ffill()
    return out
