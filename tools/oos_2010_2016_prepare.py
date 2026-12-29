"""Build 5-minute UTC bars for the pre-registered 2010-2016 out-of-sample test (docs/STATUS.md).

Source A: HistData.com NSX/USD M1 yearly zips (bid; stamps read as New York local time, see histdata()).
Source B: github.com/TamaraKGreen/nq-futures-stats-research raw_15y NQ 1-minute parquet
(New York local time, unadjusted front month). Its documented fix is re-implemented here:
prices x0.01 from 2012-02-05 18:00 to 2012-02-10 16:14 NY. The repository's own scripts are
not run. Ambiguous autumn hour = first pass, missing spring hour = shift forward.

Usage: python tools/oos_2010_2016_prepare.py
Writes data/derived/oos_{histdata_nsxusd,github_nq}_m5_2010-2016.csv and a manifest.
"""
import hashlib
import json
from pathlib import Path
import zipfile

import numpy as np
import pandas as pd

HIST = Path("data/raw/histdata_nsxusd")
GIT = Path("data/raw/github_nq_15y")
OUT = Path("data/derived")
YEARS = range(2010, 2017)
OHLC = ["open", "high", "low", "close"]
FIX = ("2012-02-05 18:00:00", "2012-02-10 16:14:00", 0.01)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def histdata():
    frames = []
    for y in YEARS:
        z = zipfile.ZipFile(HIST / f"HISTDATA_COM_ASCII_NSXUSD_M1_{y}.zip")
        name = next(n for n in z.namelist() if n.endswith(".csv"))
        with z.open(name) as f:
            d = pd.read_csv(f, sep=";", header=None, names=["dt", *OHLC, "volume"], dtype={"dt": str})
        frames.append(d)
    d = pd.concat(frames, ignore_index=True)
    # HistData's FAQ says fixed EST, but for NSXUSD the 09:30 ET open spike sits at 13:30 UTC in July
    # only when stamps are read as New York local time (checked against source B, 2026-12-03).
    local = pd.to_datetime(d.dt, format="%Y%m%d %H%M%S")
    ts = local.dt.tz_localize("America/New_York", ambiguous=np.ones(len(d), dtype=bool),
                              nonexistent="shift_forward").dt.tz_convert("UTC")
    return d.assign(ts=ts)[["ts", *OHLC, "volume"]]


def github():
    d = pd.concat([pd.read_parquet(GIT / f"nq_1min_{y}.parquet") for y in YEARS], ignore_index=True)
    local = pd.to_datetime(d.Date + " " + d.Time)
    d = d.rename(columns=str.lower).assign(local=local)
    mask = local.between(pd.Timestamp(FIX[0]), pd.Timestamp(FIX[1]))
    d.loc[mask, OHLC] = d.loc[mask, OHLC] * FIX[2]
    ts = local.dt.tz_localize("America/New_York", ambiguous=np.ones(len(d), dtype=bool),
                              nonexistent="shift_forward").dt.tz_convert("UTC")
    return d.assign(ts=ts)[["ts", *OHLC, "volume"]], int(mask.sum())


def to_m5(m1):
    m1 = m1.drop_duplicates("ts").sort_values("ts").set_index("ts")
    bad = (m1.high < m1[["open", "close"]].max(axis=1)) | (m1.low > m1[["open", "close"]].min(axis=1))
    m5 = m1.resample("5min", label="left", closed="left").agg(
        dict(open="first", high="max", low="min", close="last")).dropna()
    return m5, int(bad.sum()), len(m1)


def write(name, m5):
    path = OUT / f"oos_{name}_m5_2010-2016.csv"
    out = m5.reset_index()
    out["ts_utc"] = out.ts.dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    out[["ts_utc", *OHLC]].to_csv(path, index=False)
    return path


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {}
    a = histdata()
    m5, bad, rows = to_m5(a)
    p = write("histdata_nsxusd", m5)
    manifest["histdata_nsxusd"] = dict(
        inputs={f.name: sha(f) for f in sorted(HIST.glob("*.zip"))}, m1_rows=rows, m1_ohlc_inconsistent=bad,
        m5_rows=len(m5), first=str(m5.index[0]), last=str(m5.index[-1]), csv=str(p), csv_sha256=sha(p))
    b, fixed = github()
    m5, bad, rows = to_m5(b)
    p = write("github_nq", m5)
    manifest["github_nq"] = dict(
        repo_commit="33060d0ce1bb8ebdf239b713f70147599281d540",
        inputs={f.name: sha(f) for f in sorted(GIT.glob("*.parquet"))}, feb2012_bars_fixed=fixed, m1_rows=rows,
        m1_ohlc_inconsistent=bad, m5_rows=len(m5), first=str(m5.index[0]), last=str(m5.index[-1]),
        csv=str(p), csv_sha256=sha(p))
    (OUT / "oos_2010-2016_manifest.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps({k: {x: y for x, y in v.items() if x != "inputs"} for k, v in manifest.items()}, indent=2))


if __name__ == "__main__":
    main()
