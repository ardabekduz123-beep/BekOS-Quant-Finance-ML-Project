"""A0 smoke test: NautilusTrader on Windows with a synthetic XAUUSD-like CFD and bars.
Synthetic data only - verifies install/API, says nothing about strategy performance."""
from decimal import Decimal

import numpy as np
import pandas as pd

from nautilus_trader.backtest.engine import BacktestEngine, BacktestEngineConfig
from nautilus_trader.config import LoggingConfig
from nautilus_trader.model.currencies import USD
from nautilus_trader.model.data import Bar, BarType
from nautilus_trader.model.enums import AccountType, OmsType, OrderSide
from nautilus_trader.model.identifiers import InstrumentId, Symbol, Venue
from nautilus_trader.model.instruments import Cfd
from nautilus_trader.model.objects import Money, Price, Quantity
from nautilus_trader.persistence.wranglers import BarDataWrangler
from nautilus_trader.trading.strategy import Strategy
from nautilus_trader.config import StrategyConfig

VENUE = Venue("SIM")
iid = InstrumentId(Symbol("XAUUSD"), VENUE)
inst = Cfd(
    instrument_id=iid,
    raw_symbol=Symbol("XAUUSD"),
    asset_class=__import__("nautilus_trader.model.enums", fromlist=["AssetClass"]).AssetClass.COMMODITY,
    quote_currency=USD,
    price_precision=2,
    size_precision=2,
    price_increment=Price.from_str("0.01"),
    size_increment=Quantity.from_str("0.01"),
    lot_size=Quantity.from_str("1"),
    max_quantity=None, min_quantity=Quantity.from_str("0.01"),
    max_notional=None, min_notional=None, max_price=None, min_price=None,
    margin_init=Decimal("0.05"), margin_maint=Decimal("0.05"),
    maker_fee=Decimal(0), taker_fee=Decimal(0),
    ts_event=0, ts_init=0,
)

rng = np.random.default_rng(42)
n = 500
close = 2000 + np.cumsum(rng.normal(0, 0.5, n))
openp = np.r_[close[0], close[:-1]]
high = np.maximum(openp, close) + 0.2
low = np.minimum(openp, close) - 0.2
idx = pd.date_range("2024-01-02 00:00", periods=n, freq="1min", tz="UTC")
df = pd.DataFrame({"open": openp, "high": high, "low": low, "close": close, "volume": 1.0}, index=idx)

bar_type = BarType.from_str("XAUUSD.SIM-1-MINUTE-BID-EXTERNAL")
# NOTE: BarDataWrangler.process(df) raised 'buffer source array is read-only' with pandas 3 (CoW); build Bars directly.
bars = [Bar(bar_type, Price(o, 2), Price(h, 2), Price(l, 2), Price(c, 2), Quantity(1, 2), ts, ts)
        for o, h, l, c, ts in zip(openp, high, low, close, (idx + pd.Timedelta(minutes=1)).as_unit("ns").asi8.tolist())]


class Cfg(StrategyConfig, frozen=True):
    bar_type: BarType


class BuyOnceSellLater(Strategy):
    def __init__(self, config):
        super().__init__(config)
        self.n = 0

    def on_start(self):
        self.subscribe_bars(self.config.bar_type)

    def on_bar(self, bar: Bar):
        self.n += 1
        side = {10: OrderSide.BUY, 60: OrderSide.SELL}.get(self.n)
        if side:
            self.submit_order(self.order_factory.market(iid, side, Quantity.from_str("1.00")))


eng = BacktestEngine(BacktestEngineConfig(logging=LoggingConfig(log_level="WARNING")))
eng.add_venue(VENUE, oms_type=OmsType.NETTING, account_type=AccountType.MARGIN,
              base_currency=USD, starting_balances=[Money(10_000, USD)])
eng.add_instrument(inst)
SPREAD = 0.30  # synthetic constant spread (USD/oz), assumption only
ask_type = BarType.from_str("XAUUSD.SIM-1-MINUTE-ASK-EXTERNAL")
ask_bars = [Bar(ask_type, Price(b.open.as_double() + SPREAD, 2), Price(b.high.as_double() + SPREAD, 2),
                Price(b.low.as_double() + SPREAD, 2), Price(b.close.as_double() + SPREAD, 2), b.volume, b.ts_event, b.ts_init)
            for b in bars]
eng.add_data(bars)
eng.add_data(ask_bars)
eng.add_strategy(BuyOnceSellLater(Cfg(bar_type=bar_type)))
eng.run()
fills = eng.trader.generate_order_fills_report()
print(fills[["side", "filled_qty", "avg_px", "ts_last"]].to_string() if len(fills) else "NO FILLS")
print("bars:", len(bars), "| bar10 close:", round(close[9], 2), "| bar60 close:", round(close[59], 2))
pos = eng.trader.generate_positions_report(); print(pos[[c for c in pos.columns if "pnl" in c or "px" in c]].to_string())
print("account:", eng.trader.generate_account_report(VENUE).tail(1)[["total"]].to_string())
eng.dispose()
