"""Generate a 10x stress-test copy of the dashboard's main table (data/agg/cube.csv.gz).

The dashboard never reads raw flights at run time; every view re-aggregates additive sums from the hourly cube
(airport x airline x month x weekday x hour). Scaling the cube therefore scales the dashboard's real workload.
Each replica keeps the schema and the sums; a `replica` column (0-9) labels it. Rates are identical by
construction, counts are x10 - the test measures responsiveness, not new findings.

Usage:  python scripts/scale_10x.py [--factor 10] [--out data/stress/cube_x10.csv.gz]
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def scale(cube: pd.DataFrame, factor: int) -> pd.DataFrame:
    return pd.concat([cube.assign(replica=np.int8(r)) for r in range(factor)], ignore_index=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--factor", type=int, default=10)
    ap.add_argument("--out", default=str(ROOT / "data" / "stress" / "cube_x10.csv.gz"))
    a = ap.parse_args()
    t = time.perf_counter()
    cube = pd.read_csv(ROOT / "data" / "agg" / "cube.csv.gz")
    big = scale(cube, a.factor)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    big.to_csv(out, index=False, compression="gzip")
    print(f"{len(cube):,} rows -> {len(big):,} rows ({a.factor}x) | flights represented "
          f"{int(cube.flights.sum()):,} -> {int(big.flights.sum()):,} | {out} | {time.perf_counter() - t:.1f} s")


if __name__ == "__main__":
    main()
