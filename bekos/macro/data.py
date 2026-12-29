"""Load the v2 daily universe and apply the pre-registered data gates (STRATEGY_SEARCH_V2.md 2.2).

v2.1 amendment (docs/STRATEGY_SEARCH_V2_1.md, made before any strategy run): the 8x-median
"jump" test flagged real market moves (Feb 2018, Mar 2020, crypto); a spike-reversal variant still
flagged Mar 2020 and the FTX crash. Jumps are therefore REPORTED only; exclusion uses objective
checks: coverage (unchanged) and OHLC inconsistency > 0.5% of bars. Treasury futures get a
deterministic quarterly roll adjustment. Minimum universe 18 -> 15 instruments, 5 classes.

Interpretations fixed before any strategy run (recorded in the gate report):
  * "missing business days" is measured against a reference calendar = weekdays on which at least
    half of the non-crypto series have a bar (so exchange holidays are not counted as gaps);
    crypto is measured against calendar days.
  * Treasury futures: at most one roll day per quarter, detected causally (see roll_days); on it
    only the intraday return close/open - 1 is kept, the overnight roll gap is dropped.
  * Gates are evaluated on data up to the period end only (gates(asof=...)).
"""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

RAW = Path('data/raw/lse_v2_daily')
INVERT = {'USD_JPY', 'USD_CAD'}          # quote as USD per foreign unit
COVERAGE_START = pd.Timestamp('2017-12-01')
JUMP_K = 8.0
MIN_INSTRUMENTS, MIN_CLASSES = 15, 5


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_raw(manifest_path=RAW / 'manifest.json'):
    """Return {symbol: DataFrame(date index; open, high, low, close)}, class map, file hashes."""
    manifest = json.loads(Path(manifest_path).read_text())
    series, classes, meta = {}, {}, {}
    for m in manifest:
        if 'error' in m:
            meta[m['symbol']] = dict(error=m['error'])
            continue
        df = pd.read_parquet(m['file'])
        df['date'] = pd.to_datetime(df['date'])
        df = df.drop_duplicates('date', keep='last').set_index('date').sort_index()
        df = df[['open', 'high', 'low', 'close']].astype(float)
        df = df[(df > 0).all(axis=1)]
        if m['symbol'] in INVERT:
            inv = 1.0 / df
            df = pd.DataFrame(dict(open=inv.open, high=inv.low, low=inv.high, close=inv.close))
        series[m['symbol']] = df
        classes[m['symbol']] = m['cls']
        meta[m['symbol']] = dict(sha256=sha256(m['file']), rows=len(df), name=m.get('name'),
                                 first=str(df.index.min().date()), last=str(df.index.max().date()))
    return series, classes, meta


def roll_days(df, k=3.0):
    """Treasury futures roll, causal (Codex review 2026-11-27): in each window [last 3 weekdays of
    Feb/May/Aug/Nov, first 3 weekdays of Mar/Jun/Sep/Dec] the FIRST day whose |overnight gap|
    exceeds k x the median |gap| of the previous 60 bars is the roll day. Decided with data up to
    that bar's open only; later days in the window cannot change it. At most one per window."""
    gap = np.log(df.open / df.close.shift())
    scale = gap.abs().rolling(60, min_periods=20).median().shift(1)
    out = []
    for y in range(df.index.year.min(), df.index.year.max() + 1):
        for m in (3, 6, 9, 12):
            first = pd.Timestamp(y, m, 1)
            lo, hi = first - pd.offsets.BDay(3), first + pd.offsets.BDay(2)
            w = gap[(gap.index >= lo) & (gap.index <= hi)]
            hit = w[(w.abs() > k * scale.reindex(w.index)) & scale.reindex(w.index).notna()]
            if len(hit):
                out.append(hit.index[0])
    return out


def bad_prints(ret):
    lr = np.log1p(ret)
    scale = lr.abs().rolling(60, min_periods=20).median().shift(1)
    nxt = lr.shift(-1)
    hit = (lr.abs() > JUMP_K * scale) & scale.notna() & (np.sign(nxt) == -np.sign(lr)) & (nxt.abs() >= 0.8 * lr.abs())
    return [(str(d.date()), round(float(lr[d]), 4)) for d in lr.index[hit.fillna(False)]]


def gates(series, classes, asof=None):
    """Apply gates on data up to `asof` only (causal universe); return (kept series with
    roll-adjusted returns, report). A series must also still be alive near `asof`."""
    if asof is not None:
        series = {s: df[df.index <= pd.Timestamp(asof)] for s, df in series.items()}
        series = {s: df for s, df in series.items() if len(df)}
    data_end = max(df.index.max() for df in series.values())
    horizon = min(pd.Timestamp(asof), data_end) if asof is not None else data_end
    noncrypto = [s for s in series if classes[s] != 'crypto']
    counts = pd.concat([pd.Series(1, index=series[s].index[series[s].index.dayofweek < 5]) for s in noncrypto],
                       axis=1).sum(axis=1)
    ref_cal = counts[counts >= len(noncrypto) / 2].index.sort_values()
    report, kept = {}, {}
    for s, df in series.items():
        r = {}
        start, end = df.index.min(), df.index.max()
        r['starts_before_2017_12_01'] = bool(start < COVERAGE_START)
        if classes[s] == 'crypto':
            ref = pd.date_range(start, end, freq='D')
        else:
            ref = ref_cal[(ref_cal >= start) & (ref_cal <= end)]
        missing = len(ref.difference(df.index))
        miss = 100 * missing / max(len(ref), 1)
        r['missing_pct'] = round(miss, 3)
        r['alive_at_horizon'] = bool(end >= horizon - pd.Timedelta(days=10))
        ret = df.close.pct_change()
        rolls = roll_days(df) if classes[s] == 'bond' else []
        for d in rolls:   # keep only the intraday part of the roll day
            ret.loc[d] = df.close[d] / df.open[d] - 1.0
        r['roll_days'] = [str(d.date()) for d in rolls]
        r['bad_prints'] = bad_prints(ret)
        reasons = []
        if not r['starts_before_2017_12_01']:
            reasons.append('coverage: starts on/after 2017-12-01')
        if miss > 3.0:
            reasons.append(f"coverage: {r['missing_pct']}% days missing")
        if not r['alive_at_horizon']:
            reasons.append(f'coverage: series ends {end.date()} before horizon {horizon.date()}')
        eps = 1e-9
        bad_ohlc = ((df.high < df.low) | (df.close > df.high * (1 + eps)) | (df.close < df.low * (1 - eps))
                    | (df.open > df.high * (1 + eps)) | (df.open < df.low * (1 - eps)))
        bad = 100 * float(bad_ohlc.mean())
        r['ohlc_bad_pct'] = round(bad, 4)
        if bad > 0.5:
            reasons.append(f"OHLC inconsistent on {r['ohlc_bad_pct']}% of bars")
        r['kept'] = not reasons
        r['reasons'] = reasons
        report[s] = r
        if r['kept']:
            out = df.copy()
            out['ret_cc'] = ret
            on = df.open / df.close.shift() - 1
            for d in rolls:
                on.loc[d] = 0.0
            out['ret_on'] = on
            out['roll'] = out.index.isin(rolls)
            kept[s] = out
    by_cls = {}
    for s in kept:
        by_cls.setdefault(classes[s], []).append(s)
    summary = dict(n_kept=len(kept), n_classes=len(by_cls), by_class=by_cls,
                   passes=len(kept) >= MIN_INSTRUMENTS and len(by_cls) >= MIN_CLASSES)
    return kept, dict(series=report, summary=summary)
