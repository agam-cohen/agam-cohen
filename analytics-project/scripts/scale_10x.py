"""Generate the 10x stress-test copies of every aggregate table the dashboard reads.

The dashboard never reads raw flights at run time: every view re-aggregates additive sums from the tables in
data/agg/. Replicating each table 10x (a `replica` column 0-9 labels the copies) therefore scales the dashboard's
real workload. Rates are identical by construction; counts and row volume are x10. The 500 example aircraft-days
used by the timeline are examples, not volume, and stay 1x - exactly as in the app's stress mode.

Usage:  python scripts/scale_10x.py [--factor 10] [--out data/stress]
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ["cube", "routes", "daily", "legs", "propagation", "first_vs_rest", "weather"]


def scale(df: pd.DataFrame, factor: int) -> pd.DataFrame:
    return pd.concat([df.assign(replica=np.int8(r)) for r in range(factor)], ignore_index=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--factor", type=int, default=10)
    ap.add_argument("--out", default=str(ROOT / "data" / "stress"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    t, n1, n10 = time.perf_counter(), 0, 0
    for name in TABLES:
        df = pd.read_csv(ROOT / "data" / "agg" / f"{name}.csv.gz")
        big = scale(df, a.factor)
        big.to_csv(out / f"{name}_x{a.factor}.csv.gz", index=False, compression="gzip")
        n1, n10 = n1 + len(df), n10 + len(big)
        print(f"{name}: {len(df):,} -> {len(big):,} rows")
    print(f"total {n1:,} -> {n10:,} rows ({a.factor}x) in {out} | {time.perf_counter() - t:.1f} s")


if __name__ == "__main__":
    main()
