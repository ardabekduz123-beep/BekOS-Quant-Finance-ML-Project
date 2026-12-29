"""Sequential, static-loss challenge audit. No Monte Carlo or success probability.

Input events are chronological conservative open-equity marks and closed PnL.
Daily floor resets at 22 UTC from max(balance, equity), not New York midnight.
Stage passing is checked at the end of a trading day, then the next day starts
at the initial balance. Fees must already be reflected in every equity mark.
"""
from collections import defaultdict
from datetime import timedelta
import math


def trading_day(ts, reset_hour=22):
    # Label the session by its closing calendar date: daytime trades keep
    # their date; 22:00+ belongs to the following session.
    return (ts + timedelta(hours=(24-reset_hour) % 24)).date().isoformat()


def evaluate_challenge(events, rules):
    initial = float(rules['initial_balance'])
    targets = rules['phase_targets']
    if initial <= 0 or not targets or any(float(t) <= 0 for t in targets):
        raise ValueError('Invalid challenge balance/targets')
    grouped = defaultdict(list)
    last_ts = None
    for e in events:
        if last_ts is not None and e['ts'] < last_ts:
            raise ValueError('Challenge events must be chronological')
        last_ts = e['ts']
        if not all(math.isfinite(float(e[k])) for k in ('equity_delta', 'realized_delta')):
            raise ValueError('Non-finite challenge event')
        grouped[trading_day(e['ts'], rules['reset_hour_utc'])].append(e)
    phase, base, bal = 0, 0.0, initial
    stages, days = [], []
    qualifying, start = [], None
    # equity_delta is the cumulative change of the original strategy account.
    # base removes all PnL of prior stages when a new challenge account starts.
    original_realized = 0.0
    static_floor = initial - rules['maximum_loss']
    for day, marks in grouped.items():
        if start is None:
            start = day
        day_start = bal
        # This engine is flat across resets. Refuse to invent reset equity for
        # imported event streams with overnight exposure.
        if marks[0].get('carried_position', False):
            raise ValueError('Overnight positions need explicit reset equity')
        daily_floor = day_start - rules['daily_loss']
        worst = bal
        for e in marks:
            eq = initial + e['equity_delta'] - base
            worst = min(worst, eq)
            original_realized += e['realized_delta']
            bal = initial + original_realized - base
            if eq <= static_floor or eq <= daily_floor:
                reason = 'maximum_loss' if eq <= static_floor else 'daily_loss'
                stages.append({'phase': phase + 1, 'start': start, 'end': day,
                               'status': 'breached', 'reason': reason,
                               'equity_at_breach': eq, 'balance': bal,
                               'qualifying_days': qualifying.copy()})
                return {'status': 'breached', 'phases': stages, 'days': days,
                        'breach_ts_utc': e['ts'].isoformat()}
        pnl = bal - day_start
        if pnl >= rules['qualifying_day_profit'] - 1e-8:
            qualifying.append(day)
        days.append({'day': day, 'phase': phase + 1, 'net_pnl': pnl,
                     'balance': bal, 'worst_equity': worst,
                     'qualifies': pnl >= rules['qualifying_day_profit'] - 1e-8})
        if (bal - initial >= targets[phase] - 1e-8
                and len(qualifying) >= rules['minimum_qualifying_days']):
            stages.append({'phase': phase + 1, 'start': start, 'end': day,
                           'status': 'passed', 'net_pnl': bal - initial,
                           'qualifying_days': qualifying.copy()})
            phase += 1
            if phase == len(targets):
                return {'status': 'passed', 'phases': stages, 'days': days}
            base = original_realized
            bal, qualifying, start = initial, [], None
    if phase < len(targets):
        stages.append({'phase': phase + 1, 'start': start, 'end': None,
                       'status': 'incomplete', 'net_pnl': bal - initial,
                       'qualifying_days': qualifying})
    return {'status': 'incomplete', 'phases': stages, 'days': days}
