"""A2 evaluation on the DEVELOPMENT period (test LOCKED). Account profile: config/risk_profile.toml.

  python experiments/a2_eval.py signals  -> data/derived/a2_signal_bars.parquet (Kronos inputs)
  python experiments/a2_eval.py          -> experiments/results/a2_eval_<ts>.json + latest.json (dashboard input)
"""
from datetime import datetime, timezone
import dataclasses
import hashlib
import json
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bekos import backtest as bt, risk  # noqa: E402

PROC = ROOT / 'data' / 'processed'
OUT = ROOT / 'experiments' / 'results'
SIGNALS = ROOT / 'data' / 'derived' / 'a2_signal_bars.parquet'
KRONOS = ROOT / 'data' / 'derived' / 'kronos_preds.parquet'
FILTER_BASES = [('ORB', 2.0), ('ORB', 1.5), ('SMT', 3.0), ('AS', 3.0)]   # docs/A2_STRATEGY_RULES.md 'Ek ön kayıt'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def variants(have_kronos):
    for name, (_, pname, grid) in bt.STRATEGIES.items():
        for p in grid:
            yield name, pname, p, 'none'
    fl = ['F1'] + (['F2', 'F3'] if have_kronos else [])
    for name, p in FILTER_BASES:
        for f in fl:
            yield name, bt.STRATEGIES[name][1], p, f


def main(mode):
    df = bt.add_htf(bt.build_frame(PROC, unlock_test=False))
    assert df['ts_utc'].max() < bt.DEV_END_UTC
    if mode == 'signals':
        ts = set()

        def spy(d, s):
            ts.add(d['ts_utc'].iloc[s.i])
            return True
        for name, p in FILTER_BASES:
            bt.run_strategy(df, name, p, filt=spy)
        SIGNALS.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame({'ts_utc': sorted(ts)}).to_parquet(SIGNALS, index=False)
        print(SIGNALS, len(ts))
        return
    filters = {'none': None, 'F1': bt.filt_htf}
    if KRONOS.exists():
        k = pd.read_parquet(KRONOS)
        f2 = bt.make_filt_kronos(dict(zip(k['ts_utc'], k['pred_mean'])))
        filters |= {'F2': f2, 'F3': lambda d, s: bt.filt_htf(d, s) and f2(d, s)}
    base = risk.load_rules()
    rows = []
    for name, pname, p, fname in variants(KRONOS.exists()):
        row = {'strategy': name, 'param': f'{pname}={p}', 'filter': fname}
        for spread in (None, 0.45):
            tr = bt.run_strategy(df, name, p, spread_override=spread, filt=filters[fname])
            key = 'bar' if spread is None else 'sp045'
            row[f'trades_{key}'] = bt.trade_stats(tr, base)
            for vmin in (0.05, 0.01):
                acc = bt.simulate_account(tr, dataclasses.replace(base, volume_min=vmin))
                if not (spread is None and vmin == 0.05):
                    acc.pop('curve')
                row[f'account_{key}_v{vmin}'] = acc
        rows.append(row)
        a, s = row['account_bar_v0.05'], row['trades_bar']
        print(f"{name:4} {row['param']:12} {fname:4} n={s['n']:<4} avgR={s.get('avg_R')} | ret%={a['return_pct']} "
              f"dd%={a['max_dd_pct']} worstDay%={a['worst_day_pct']} taken={a['trades_taken']} rej={a['rejected']} "
              f"| ret% sp.45={row['account_sp045_v0.05']['return_pct']} v0.01={row['account_bar_v0.01']['return_pct']}", flush=True)
    rec = {'run': 'a2_eval', 'created_utc': datetime.now(timezone.utc).isoformat(), 'test_locked': True,
           'period_utc': [df['ts_utc'].iloc[0].isoformat(), bt.DEV_END_UTC.isoformat()],
           'variants_tried_total_dev': len(rows),
           'risk_profile': dataclasses.asdict(base),
           'inputs': {p.name: sha(p) for p in sorted(PROC.glob('mt5_*_M5_*.parquet'))} | ({KRONOS.name: sha(KRONOS)} if KRONOS.exists() else {}),
           'code': {f: sha(ROOT / f) for f in ('bekos/backtest.py', 'bekos/risk.py', 'config/risk_profile.toml')},
           'results': rows}
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"a2_eval_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json"
    out.write_text(json.dumps(rec, default=str), encoding='utf-8')
    (OUT / 'latest.json').write_text(json.dumps(rec, default=str), encoding='utf-8')
    print(out)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'run')
