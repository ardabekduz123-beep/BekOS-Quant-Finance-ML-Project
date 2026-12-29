"""v3 CFD financing model (docs/STRATEGY_SEARCH_V3.md section 3).

Annual financing rates (decimal) for long and short positions per bar, from FRED rates
(data/raw/fred) and IG's published CFD funding structure. A positive rate is a cost.
"""
from pathlib import Path

import numpy as np
import pandas as pd

FRED = Path('data/raw/fred')
FOREIGN = {'EUR_USD': 'IRSTCI01EZM156N', 'GBP_USD': 'IRSTCI01GBM156N', 'USD_JPY': 'IRSTCI01JPM156N',
           'AUD_USD': 'IRSTCI01AUM156N', 'USD_CAD': 'IRSTCI01CAM156N'}
ADMIN = dict(equity=0.035, energy=0.035, metal=0.010, fx=0.010, crypto=0.10, bond=0.0)
DIVISOR = dict(equity=360.0, energy=360.0, metal=360.0, fx=360.0, crypto=365.0, bond=360.0)
COST_BPS_V3 = dict(fx=1.0, equity=2.0, bond=3.0, metal=3.0, energy=5.0, ag=8.0, crypto=10.0)


def _fred(series_id):
    df = pd.read_csv(FRED / f'{series_id}.csv')
    s = pd.to_numeric(df.iloc[:, 1], errors='coerce')
    s.index = pd.to_datetime(df.iloc[:, 0])
    return (s / 100.0).dropna()


class CFDFinancing:
    """Callable: rates(symbol, cls, index) -> (long_rate, short_rate, divisor)."""

    def __init__(self, admin_mult=1.0):
        self.admin_mult = admin_mult
        self.usd = _fred('DFF')
        self.foreign = {k: _fred(v) for k, v in FOREIGN.items()}
        self.roll_cost = True
        self.cost_bps = COST_BPS_V3

    @staticmethod
    def _on(series, index):
        full = series.reindex(series.index.union(index)).sort_index().ffill()
        return full.reindex(index).bfill().to_numpy()

    def rates(self, symbol, cls, index):
        b = self._on(self.usd, index)
        a = ADMIN[cls] * self.admin_mult
        if cls in ('equity', 'energy', 'metal'):
            return b + a, a - b, DIVISOR[cls]
        if cls == 'fx':
            rf = self._on(self.foreign[symbol], index)
            return (b - rf) + a, (rf - b) + a, DIVISOR[cls]
        if cls == 'crypto':
            return b + a, np.full(len(index), a), DIVISOR[cls]
        if cls == 'bond':
            z = np.zeros(len(index))
            return z, z, DIVISOR[cls]
        raise ValueError(cls)
