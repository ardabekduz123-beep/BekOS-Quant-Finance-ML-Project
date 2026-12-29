"""N2 out-of-sample test on 2011-2016 NQ (pre-registered in docs/N2_OOS_2011_2016.md).

Builds 5m bars with volume from the two raw sources, then runs bekos.intramom N2 unchanged.
Source B (GitHub NQ, real volume) decides; source A (HistData, no volume -> 1 per minute) is info only.

Usage: python -m experiments.n2_oos_2011_2016
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from bekos import intramom as IM  # noqa: E402
from bekos.macro import report as R  # noqa: E402
import oos_2010_2016_prepare as P  # noqa: E402

FIRST, LAST = "2011-01-01", "2016-11-28"
OUT = ROOT / "experiments/results/n2_oos_2011_2016.json"
CODE = ["bekos/intramom.py", "experiments/n2_oos_2011_2016.py", "tools/oos_2010_2016_prepare.py"]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def m5_with_volume(m1, unit_volume):
    m1 = m1.drop_duplicates("ts").sort_values("ts").set_index("ts")
    if unit_volume:
        m1["volume"] = 1.0
    m5 = m1.resample("5min", label="left", closed="left").agg(
        dict(open="first", high="max", low="min", close="last", volume="sum")).dropna(subset=["close"])
    return m5


def write(name, m5):
    path = ROOT / f"data/derived/n2_{name}_m5v_2010-2016.csv"
    out = m5.reset_index()
    out["ts_utc"] = out.ts.dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    out[["ts_utc", "open", "high", "low", "close", "volume"]].to_csv(path, index=False)
    return path


def evaluate(path):
    D = IM.load_days(path)
    days = D["days"]
    sel = (days >= pd.Timestamp(FIRST)) & (days <= pd.Timestamp(LAST)) & D["full"]
    cache = {}
    res = {}
    for mult in (1.0, 2.0):
        r = IM.run(D, "N2", mult, cache)
        s = pd.Series(np.nan_to_num(r[sel]), index=days[sel])
        m = R.metrics(s)
        res[f"cost_x{int(mult)}"] = {k: m[k] for k in ("start", "end", "days", "ann_return", "ann_vol", "sharpe",
                                                      "max_dd", "max_dd_days", "yearly")}
        res[f"cost_x{int(mult)}"]["active_days"] = int((s != 0).sum())
        res[f"cost_x{int(mult)}"]["total_return"] = round(float((1 + s).prod() - 1), 4)
    res["full_days_in_period"] = int(sel.sum())
    res["rolls_detected_in_period"] = [r for r in D["rolls"] if FIRST <= r[:10] <= LAST]
    return res


def main():
    import os
    os.chdir(ROOT)
    a = m5_with_volume(P.histdata(), unit_volume=True)
    b, _ = P.github()
    b = m5_with_volume(b, unit_volume=False)
    paths = dict(B_github_nq=write("github_nq", b), A_histdata_nsxusd=write("histdata_nsxusd", a))
    result = dict(preregistration="docs/N2_OOS_2011_2016.md", period=[FIRST, LAST],
                  code_sha256={c: sha(ROOT / c) for c in CODE},
                  inputs={k: dict(path=str(p.relative_to(ROOT)), sha256=sha(p)) for k, p in paths.items()},
                  results={k: evaluate(p) for k, p in paths.items()})
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for k, v in result["results"].items():
        c1, c2 = v["cost_x1"], v["cost_x2"]
        print(f"{k}: SR {c1['sharpe']} ann {c1['ann_return']} vol {c1['ann_vol']} DD {c1['max_dd']} "
              f"total {c1['total_return']} active {c1['active_days']}/{v['full_days_in_period']} "
              f"| x2 SR {c2['sharpe']} ann {c2['ann_return']} | yearly {c1['yearly']} | rolls {len(v['rolls_detected_in_period'])}")


if __name__ == "__main__":
    main()
