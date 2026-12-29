"""Metrics and the deflated Sharpe ratio (Bailey & Lopez de Prado, 2014)."""
import math
from statistics import NormalDist

import numpy as np
import pandas as pd

N01 = NormalDist()
EULER = 0.5772156649


def periods_per_year(r):
    years = max((r.index[-1] - r.index[0]).days / 365.25, 1e-9)
    return len(r) / years


def metrics(r, legs_net=None, classes=None, benchmark=None):
    r = r.fillna(0.0)
    ppy = periods_per_year(r)
    mu, sd = r.mean(), r.std()
    eq = (1 + r).cumprod()
    dd = 1 - eq / np.maximum(eq.cummax(), 1.0)   # start equity 1 counts as a peak
    down = r[r < 0].std()
    yearly = r.groupby(r.index.year).apply(lambda x: (1 + x).prod() - 1)
    out = dict(
        start=str(r.index[0].date()), end=str(r.index[-1].date()), days=len(r),
        ann_return=round(float((eq.iloc[-1]) ** (ppy / len(r)) - 1), 4),
        ann_vol=round(float(sd * math.sqrt(ppy)), 4),
        sharpe=round(float(mu / sd * math.sqrt(ppy)), 3) if sd > 0 else None,
        sortino=round(float(mu / down * math.sqrt(ppy)), 3) if down and down > 0 else None,
        max_dd=round(float(dd.max()), 4),
        max_dd_days=int(_longest_underwater(dd)),
        yearly={int(k): round(float(v), 4) for k, v in yearly.items()},
        skew=round(float(r.skew()), 3), kurt=round(float(r.kurt() + 3), 3),
        sr_per_period=float(mu / sd) if sd > 0 else 0.0, n=len(r),
        sharpe_raw=float(mu / sd * math.sqrt(ppy)) if sd > 0 else None, max_dd_raw=float(dd.max()),
        ann_return_raw=float((eq.iloc[-1]) ** (ppy / len(r)) - 1))
    if legs_net is not None and classes is not None:
        by = {}
        for s in legs_net.columns:
            by[classes[s]] = by.get(classes[s], 0.0) + float(legs_net[s].sum())
        out['class_pnl'] = {k: round(v, 4) for k, v in by.items()}
        tot = sum(by.values())
        out['top_class_share'] = round(max(by.values()) / tot, 3) if tot > 0 else None
    if benchmark is not None:
        b = benchmark.reindex(r.index).fillna(0.0)
        out['corr_long_only'] = round(float(np.corrcoef(r, b)[0, 1]), 3)
    return out


def _longest_underwater(dd):
    best = cur = 0
    for v in dd.to_numpy():
        cur = cur + 1 if v > 1e-12 else 0
        best = max(best, cur)
    return best


def deflated_sharpe(sr, sr_trials, n_obs, skew, kurt):
    """Probability that the true SR exceeds the expected max SR of N unskilled trials.
    sr and sr_trials are per-period (not annualised)."""
    n = len(sr_trials)
    v = float(np.var(sr_trials, ddof=1)) if n > 1 else 0.0
    sr0 = math.sqrt(v) * ((1 - EULER) * N01.inv_cdf(1 - 1 / n) + EULER * N01.inv_cdf(1 - 1 / (n * math.e))) if n > 1 else 0.0
    denom = math.sqrt(max(1 - skew * sr + (kurt - 1) / 4 * sr ** 2, 1e-12))
    z = (sr - sr0) * math.sqrt(n_obs - 1) / denom
    return dict(dsr=round(N01.cdf(z), 4), sr0_per_period=round(sr0, 5), n_trials=n)
