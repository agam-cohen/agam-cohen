"""Loading the pre-aggregated tables, filtering and rate computation."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

AGG = Path(__file__).resolve().parents[1] / "data" / "agg"

NAMES = {"AA": "American", "AS": "Alaska", "B6": "JetBlue", "DL": "Delta", "F9": "Frontier",
         "G4": "Allegiant", "HA": "Hawaiian", "MQ": "Envoy", "NK": "Spirit", "OH": "PSA",
         "OO": "SkyWest", "UA": "United", "WN": "Southwest", "YX": "Republic", "9E": "Endeavor"}
DOW = {1: "Monday", 2: "Tuesday", 3: "Wednesday", 4: "Thursday", 5: "Friday", 6: "Saturday", 7: "Sunday"}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
SEASON = {12: "Winter", 1: "Winter", 2: "Winter", 3: "Spring", 4: "Spring", 5: "Spring",
          6: "Summer", 7: "Summer", 8: "Summer", 9: "Fall", 10: "Fall", 11: "Fall"}
CAUSES = {"c_late_aircraft": "Plane arrived late from its previous flight",
          "c_carrier": "Airline (crew, maintenance, boarding)",
          "c_nas": "Air-traffic system & normal weather",
          "c_weather": "Extreme weather",
          "c_security": "Security"}
SUMS = ["flights", "cancelled", "dep_n", "dep_sum", "dep15", "arr_n", "arr_sum", "arr15", "arr30", "arr60", "arr120",
        "arr180", "rec_n", "rec_sum"] + list(CAUSES)
COORDS = {"ATL": (33.64, -84.43), "DFW": (32.90, -97.04), "DEN": (39.86, -104.67), "ORD": (41.98, -87.90),
          "CLT": (35.21, -80.94), "LAX": (33.94, -118.41), "PHX": (33.43, -112.01), "LAS": (36.08, -115.15),
          "SEA": (47.45, -122.31), "LGA": (40.78, -73.87), "MCO": (28.43, -81.31), "BOS": (42.36, -71.01),
          "DCA": (38.85, -77.04), "SFO": (37.62, -122.38), "DTW": (42.21, -83.35), "EWR": (40.69, -74.17),
          "MSP": (44.88, -93.22), "JFK": (40.64, -73.78), "IAH": (29.99, -95.34), "SLC": (40.79, -111.98),
          "MIA": (25.80, -80.29), "PHL": (39.87, -75.24), "BNA": (36.12, -86.68), "BWI": (39.18, -76.67),
          "SAN": (32.73, -117.19), "FLL": (26.07, -80.15), "AUS": (30.19, -97.67), "MDW": (41.79, -87.75),
          "TPA": (27.98, -82.53), "DAL": (32.85, -96.85), "STL": (38.75, -90.37), "HNL": (21.32, -157.92),
          "RDU": (35.88, -78.79), "PDX": (45.59, -122.60), "HOU": (29.65, -95.28), "SMF": (38.70, -121.59),
          "IAD": (38.95, -77.46), "SJC": (37.36, -121.93), "MSY": (29.99, -90.26), "MCI": (39.30, -94.71)}
TABLES = ["cube", "routes", "daily", "legs", "propagation", "first_vs_rest", "weather", "aircraft_days"]


def _downcast(df: pd.DataFrame) -> pd.DataFrame:
    for c in df.columns:
        if pd.api.types.is_integer_dtype(df[c]):
            df[c] = pd.to_numeric(df[c], downcast="integer")
        elif pd.api.types.is_float_dtype(df[c]):
            df[c] = df[c].astype("float32")
    return df


@st.cache_data(show_spinner="Loading 7 million flights (pre-aggregated)...")
def load() -> dict:
    d = {n: _downcast(pd.read_csv(AGG / f"{n}.csv.gz", dtype={"tail": str})) for n in TABLES}
    for v in d.values():
        if "carrier" in v:
            v["carrier"] = v["carrier"].astype(str)
    d["daily"]["date"] = pd.to_datetime(d["daily"]["date"])
    d["daily"]["month"] = d["daily"]["date"].dt.month
    d["daily"]["dow"] = d["daily"]["date"].dt.dayofweek + 1
    d["quality"] = pd.read_csv(AGG / "quality.csv", index_col=0)["value"]
    return d


@st.cache_data(show_spinner="Building the 10× stress-test cube...")
def stress_cube(_cube: pd.DataFrame, factor: int = 10) -> pd.DataFrame:
    """10 synthetic replicas of the real hourly cube (same schema, labelled by `replica`).
    Rates are unchanged by construction; only volume grows. See scripts/scale_10x.py."""
    out = pd.concat([_cube.assign(replica=np.int8(r)) for r in range(factor)], ignore_index=True)
    return out


@dataclass
class Slice:
    """One set of filters (slice A = sidebar, slice B = comparator)."""
    car: list
    ap: str | None
    mo: tuple
    dows: list
    hrs: tuple

    def apply(self, df: pd.DataFrame, airport: bool = True, hour: bool = True, month: bool = True,
              dow: bool = True) -> pd.DataFrame:
        m = np.ones(len(df), dtype=bool)
        if "carrier" in df:
            m &= df["carrier"].isin(self.car).to_numpy()
        if month and "month" in df:
            m &= df["month"].between(*self.mo).to_numpy()
        if dow and "dow" in df:
            m &= df["dow"].isin(self.dows).to_numpy()
        if airport and self.ap and "origin40" in df:
            m &= (df["origin40"] == self.ap).to_numpy()
        if hour and "dep_hour" in df:
            m &= df["dep_hour"].between(*self.hrs).to_numpy()
        return df[m]


def rates(g: pd.DataFrame) -> pd.DataFrame:
    g = g.astype({c: "float64" for c in g.columns if c in SUMS}).copy()
    z = lambda s: s.replace(0, np.nan)  # noqa: E731
    g["late"] = g["dep15"] / z(g["dep_n"])
    for t in (15, 30, 60, 120, 180):
        g[f"arr_ge{t}"] = g[f"arr{t}"] / z(g["arr_n"])
    g["cancel"] = g["cancelled"] / z(g["flights"])
    g["avg_dep"] = g["dep_sum"] / z(g["dep_n"])
    g["avg_arr"] = g["arr_sum"] / z(g["arr_n"])
    g["recovery"] = g["rec_sum"] / z(g["rec_n"])
    return g


def total(df: pd.DataFrame) -> pd.Series:
    return rates(df[SUMS].sum().to_frame().T).iloc[0]
