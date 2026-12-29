"""Deterministic risk gate (BekOS account profile, config/risk_profile.toml).

No model, agent or vote can override a reject: callers get a RiskDecision and must obey it.
Conservative where costs are unknown:
- Daily loss counts floating P/L and commission; reference = max(balance, equity) at day start.
- An order's risk = loss at stop + round-trip commission + spread cost at entry.
- Lots are rounded DOWN to the volume step; if the minimum lot already exceeds the risk budget the order is rejected.
"""
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_DOWN
from pathlib import Path
import tomllib

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / 'config' / 'risk_profile.toml'


@dataclass(frozen=True)
class RiskRules:
    initial_balance: float
    daily_stop_pct: float
    max_loss_stop_pct: float
    risk_per_trade_pct: float
    max_open_risk_pct: float
    contract_size: float
    commission_rate: float
    leverage: float
    volume_min: float
    volume_step: float

    @property
    def daily_stop_usd(self):
        return self.initial_balance * self.daily_stop_pct / 100

    @property
    def equity_floor_usd(self):
        return self.initial_balance * (1 - self.max_loss_stop_pct / 100)

    @property
    def per_trade_usd(self):
        return self.initial_balance * self.risk_per_trade_pct / 100

    @property
    def max_open_risk_usd(self):
        return self.initial_balance * self.max_open_risk_pct / 100


def load_rules(path=DEFAULT_CONFIG):
    c = tomllib.loads(Path(path).read_text(encoding='utf-8'))
    lim, ins = c['limits'], c['instrument']
    if lim.get('status') != 'approved':
        raise ValueError('risk limits are not approved by the user')
    return RiskRules(
        initial_balance=float(c['account']['initial_balance']),
        daily_stop_pct=float(lim['daily_stop_pct']),
        max_loss_stop_pct=float(lim['max_loss_stop_pct']),
        risk_per_trade_pct=float(lim['risk_per_trade_pct']),
        max_open_risk_pct=float(lim['max_open_risk_pct']),
        contract_size=float(ins['contract_size']),
        commission_rate=float(ins['commission_rate_of_notional']),
        leverage=float(ins['leverage']),
        volume_min=float(ins['volume_min']),
        volume_step=float(ins['volume_step']),
    )


@dataclass(frozen=True)
class OrderIntent:
    intent_id: str
    side: str            # 'buy' | 'sell'
    entry: float         # expected fill price (ask for buy, bid for sell)
    stop: float          # mandatory protective stop
    spread_price: float  # current spread in price units


@dataclass(frozen=True)
class AccountState:
    balance: float
    equity: float                 # includes floating P/L
    day_start_balance: float
    day_start_equity: float
    open_risk_usd: float = 0.0    # sum of current open positions' risk-to-stop
    used_margin: float = 0.0


@dataclass(frozen=True)
class RiskDecision:
    intent_id: str
    allow: bool
    lots: float
    reasons: tuple = field(default_factory=tuple)
    risk_usd: float = 0.0
    limits: dict = field(default_factory=dict)


def commission_usd(rules, lots, price):
    # Broker commission unknown -> assumed rate on notional, charged on both sides (conservative).
    return 2 * lots * rules.contract_size * price * rules.commission_rate


def order_risk_usd(rules, lots, entry, stop, spread_price):
    return lots * rules.contract_size * (abs(entry - stop) + spread_price) + commission_usd(rules, lots, entry)


def floor_lots(rules, lots):
    step = Decimal(str(rules.volume_step))
    return float((Decimal(str(lots)) / step).to_integral_value(ROUND_DOWN) * step)


def daily_loss_usd(state):
    ref = max(state.day_start_balance, state.day_start_equity)
    return max(0.0, ref - state.equity)


def evaluate(rules, intent, state):
    reasons = []
    limits = {'daily_stop_usd': rules.daily_stop_usd, 'equity_floor_usd': rules.equity_floor_usd,
              'per_trade_usd': rules.per_trade_usd, 'max_open_risk_usd': rules.max_open_risk_usd}

    def reject(*why):
        return RiskDecision(intent.intent_id, False, 0.0, tuple(reasons) + why, 0.0, limits)

    if intent.side not in ('buy', 'sell'):
        return reject('invalid_side')
    dist = intent.entry - intent.stop if intent.side == 'buy' else intent.stop - intent.entry
    if dist <= 0:
        return reject('stop_missing_or_wrong_side')
    lost_today = daily_loss_usd(state)
    if lost_today >= rules.daily_stop_usd:
        return reject('daily_stop_reached')
    if state.equity <= rules.equity_floor_usd:
        return reject('max_loss_stop_reached')

    budget = min(rules.per_trade_usd,
                 rules.max_open_risk_usd - state.open_risk_usd,
                 rules.daily_stop_usd - lost_today,
                 state.equity - rules.equity_floor_usd)
    if budget <= 0:
        return reject('no_risk_budget')
    unit_risk = order_risk_usd(rules, 1.0, intent.entry, intent.stop, intent.spread_price)
    lots = floor_lots(rules, budget / unit_risk)
    free_margin = state.equity - state.used_margin
    margin_per_lot = rules.contract_size * intent.entry / rules.leverage
    lots = min(lots, floor_lots(rules, free_margin / margin_per_lot))
    if lots < rules.volume_min:
        return reject('min_lot_exceeds_risk_or_margin')
    risk = order_risk_usd(rules, lots, intent.entry, intent.stop, intent.spread_price)
    if risk > budget + 1e-9:  # invariant guard
        return reject('rounding_invariant_violated')
    return RiskDecision(intent.intent_id, True, lots, tuple(reasons), round(risk, 2), limits)
