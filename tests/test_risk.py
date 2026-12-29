"""Risk gate tests with hand-computed numbers (prices are illustrative, not market data)."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bekos import risk  # noqa: E402

R = risk.load_rules()
FLAT = risk.AccountState(balance=10000, equity=10000, day_start_balance=10000, day_start_equity=10000)


def intent(entry=4000.0, stop=3995.0, side='buy', spread=0.4):
    return risk.OrderIntent('t', side, entry, stop, spread)


class RiskTests(unittest.TestCase):
    def test_config_values(self):
        self.assertEqual((R.daily_stop_usd, R.equity_floor_usd, R.per_trade_usd, R.max_open_risk_usd),
                         (300.0, 9400.0, 50.0, 100.0))

    def test_sizing_hand_computed(self):
        # min lot 0.05 profile; per lot: 100*(5+0.4)=540 + commission 2*100*4000*0.000016=12.8 -> 552.8; 50/552.8=0.0904 -> floor 0.09
        d = risk.evaluate(R, intent(), FLAT)
        self.assertTrue(d.allow)
        self.assertEqual(d.lots, 0.09)
        self.assertAlmostEqual(d.risk_usd, 49.75, places=2)
        self.assertLessEqual(d.risk_usd, 50)

    def test_min_lot_too_risky_rejected(self):
        # 20$ stop: per lot 2052.8 -> 0.024 lots < volume_min 0.05
        d = risk.evaluate(R, intent(stop=3980.0), FLAT)
        self.assertFalse(d.allow)
        self.assertIn('min_lot_exceeds_risk_or_margin', d.reasons)

    def test_stop_required_and_side(self):
        self.assertIn('stop_missing_or_wrong_side', risk.evaluate(R, intent(stop=4001.0), FLAT).reasons)
        self.assertTrue(risk.evaluate(R, intent(stop=4005.0, side='sell'), FLAT).allow)

    def test_daily_stop_uses_floating_and_higher_reference(self):
        # day started with equity 10100 (floating profit); now equity 9800 -> loss 300 = daily stop
        s = risk.AccountState(balance=10000, equity=9800, day_start_balance=10000, day_start_equity=10100)
        self.assertIn('daily_stop_reached', risk.evaluate(R, intent(), s).reasons)

    def test_remaining_daily_budget_caps_size(self):
        # lost 270 today -> only 30$ budget -> 30/552.8 = 0.054 -> 0.05 lots
        s = risk.AccountState(balance=9730, equity=9730, day_start_balance=10000, day_start_equity=10000)
        d = risk.evaluate(R, intent(), s)
        self.assertEqual(d.lots, 0.05)
        self.assertLessEqual(d.risk_usd, 30)

    def test_max_loss_buffer(self):
        s = risk.AccountState(balance=9400, equity=9400, day_start_balance=9400, day_start_equity=9400)
        self.assertIn('max_loss_stop_reached', risk.evaluate(R, intent(), s).reasons)

    def test_open_risk_cap(self):
        s = risk.AccountState(balance=10000, equity=10000, day_start_balance=10000, day_start_equity=10000, open_risk_usd=100)
        self.assertIn('no_risk_budget', risk.evaluate(R, intent(), s).reasons)

    def test_margin_caps_size(self):
        # wide budget needs tiny stop; margin per lot 100*4000/10=40000; used 9000 of equity 10000 -> 0.025 lot max
        s = risk.AccountState(balance=10000, equity=10000, day_start_balance=10000, day_start_equity=10000, used_margin=9000)
        self.assertIn('min_lot_exceeds_risk_or_margin', risk.evaluate(R, intent(stop=3999.0), s).reasons)

    def test_unapproved_limits_refused(self):
        text = risk.DEFAULT_CONFIG.read_text(encoding='utf-8').replace('status = "approved"', 'status = "proposed"')
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'c.toml'
            p.write_text(text, encoding='utf-8')
            with self.assertRaises(ValueError):
                risk.load_rules(p)


if __name__ == '__main__':
    unittest.main()
