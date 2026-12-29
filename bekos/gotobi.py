"""Strategy Search v7: Tokyo fixing / gotobi effect on USD/JPY (docs/STRATEGY_SEARCH_V7.md).
Fixed-time trades on JST calendar day D; entry and exit at the open of the first 1m bar at or after the
scheduled minute (at most 5 minutes late, else skipped). No stops, no targets."""
import calendar
from datetime import date, timedelta
from pathlib import Path

import holidays
import numpy as np
import pandas as pd

DATA = Path('data/raw/lse_v7_usdjpy/USD_JPY_1m_2016-12-02_2026-12-01.parquet')
JST = pd.Timedelta(hours=9)
COST_JPY = 0.008                      # round trip, 0.8 pip
MAX_LATE = pd.Timedelta(minutes=5)
# name: (side, entry JST hh:mm, exit JST hh:mm), both on day D
CONFIGS = {'G_A': (1, '03:00', '09:55'), 'G_B': (1, '09:00', '09:55'), 'G_C': (-1, '09:55', '12:00')}


def load(path=DATA):
    df = pd.read_parquet(path)
    t = pd.to_datetime(df['time'], utc=True)
    return pd.Series(df['open'].to_numpy(float), index=t.dt.tz_localize(None)).sort_index()


def _jp_hol(years):
    return holidays.Japan(years=years)


def business_days(a, z):
    hol = _jp_hol(range(a.year - 1, z.year + 2))
    d, out = a, []
    while d <= z:
        if d.weekday() < 5 and d not in hol:
            out.append(d)
        d += timedelta(days=1)
    return out


def gotobi_days(a, z):
    """Set of JST business days that are gotobi days (5,10,15,20,25, month end; shifted to previous business day)."""
    hol = _jp_hol(range(a.year - 1, z.year + 2))
    out = set()
    y, m = a.year, a.month
    while (y, m) <= (z.year, z.month):
        last = calendar.monthrange(y, m)[1]
        for dd in (5, 10, 15, 20, 25, last):
            d = date(y, m, dd)
            while d.weekday() >= 5 or d in hol:
                d -= timedelta(days=1)
            if a <= d <= z:
                out.add(d)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _hm(s):
    h, m = s.split(':')
    return pd.Timedelta(hours=int(h), minutes=int(m))


def price_at(px, ts_utc):
    i = px.index.searchsorted(ts_utc)
    if i < len(px) and px.index[i] - ts_utc <= MAX_LATE:
        return float(px.iat[i])
    return np.nan


def trades(px, cfg, days, cost_mult=1.0):
    """DataFrame (day, gross, net, pips) for config cfg on JST days; skipped trades are omitted."""
    side, t_in, t_out = CONFIGS[cfg]
    rows = []
    for d in days:
        base = pd.Timestamp(d)
        e = price_at(px, base + _hm(t_in) - JST)
        x = price_at(px, base + _hm(t_out) - JST)
        if np.isnan(e) or np.isnan(x):
            continue
        gross = side * (x / e - 1)
        rows.append((pd.Timestamp(d), gross, gross - cost_mult * COST_JPY / e, side * (x - e) * 100))
    return pd.DataFrame(rows, columns=['day', 'gross', 'net', 'pips'])
