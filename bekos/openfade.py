"""Strategy Search v6: opening fade on MNQ (docs/STRATEGY_SEARCH_V6.md). Our own rules, inspired by
Grant, Wolf, Yu (2005). Signal known at the 09:45 close (bar 2), filled at the 09:45 open (bar 3).

Implementation clarification (written before any result): if, at the fill, price is already at or through
the gap-fill target (variant A), the trade is skipped (return 0) instead of filling at a worse price.
"""
import numpy as np

from .intramom import COST_PER_SIDE_USD, POINT_VALUE

J_SIG, J_ENTRY = 2, 3          # 09:40 bar closes at 09:45; entry at the 09:45 bar open
J_NOON = 29                    # 11:55 bar closes at 12:00
TICK = 0.25
CONFIGS = {'F_k10_A': (1.0, 'A'), 'F_k10_B': (1.0, 'B'), 'F_k15_A': (1.5, 'A'), 'F_k15_B': (1.5, 'B')}


def opening_move(D):
    return D['close'][:, J_SIG] / D['prev_adj'] - 1


def move_sigma(D, lookback=60, min_obs=40):
    m = opening_move(D)
    out = np.full(len(m), np.nan)
    idx = np.flatnonzero(D['full'] & ~np.isnan(m))
    for k, d in enumerate(idx):
        if k >= min_obs:
            w = m[idx[max(0, k - lookback):k]]
            out[d] = np.std(w, ddof=1)
    return out


def _cost(px, mult):
    return mult * COST_PER_SIDE_USD / (px * POINT_VALUE)


def run(D, cfg, cost_mult=1.0, sig=None):
    """Daily net return (NaN = not a full trading day / no history; 0 = no trade)."""
    k, variant = CONFIGS[cfg]
    sig = move_sigma(D) if sig is None else sig
    O, H, L, C = D['open'], D['high'], D['low'], D['close']
    m_all = opening_move(D)
    last = J_NOON if variant == 'B' else C.shape[1] - 1
    out = np.full(len(C), np.nan)
    for d in range(len(C)):
        if not D['full'][d] or np.isnan(sig[d]) or np.isnan(D['prev_adj'][d]):
            continue
        m = m_all[d]
        out[d] = 0.0
        if abs(m) < k * sig[d]:
            continue
        side = -1 if m > 0 else 1
        entry = O[d, J_ENTRY]
        target = D['prev_adj'][d]
        if variant == 'A' and side * (target - entry) <= 0:
            continue                                    # gap already closed at the fill: skip
        stop = entry * (1 - side * abs(m))
        exitp = None
        for j in range(J_ENTRY, last + 1):
            # stop first (conservative); gap through the stop fills at the bar open
            if side == 1 and L[d, j] <= stop:
                exitp = min(O[d, j], stop) if j > J_ENTRY else stop
                break
            if side == -1 and H[d, j] >= stop:
                exitp = max(O[d, j], stop) if j > J_ENTRY else stop
                break
            if variant == 'A':
                if side == 1 and H[d, j] > target + TICK:
                    exitp = target
                    break
                if side == -1 and L[d, j] < target - TICK:
                    exitp = target
                    break
        if exitp is None:
            exitp = C[d, last]
        out[d] = side * (exitp / entry - 1) - _cost(entry, cost_mult) - _cost(exitp, cost_mult)
    return out
