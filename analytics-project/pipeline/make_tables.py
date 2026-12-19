"""
Step 2 - aggregate the cleaned flights into small additive tables for the dashboard.

Every table stores SUMS and COUNTS (never averages), so the app can filter and re-aggregate
any slice exactly. Output: data/agg/*.csv.gz (a few MB in total, small enough for GitHub).
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "data" / "work"
AGG = ROOT / "data" / "agg"
AGG.mkdir(parents=True, exist_ok=True)
CAUSES = ["c_carrier", "c_weather", "c_nas", "c_security", "c_late_aircraft"]


def metrics(g):
    """Additive metrics for any groupby."""
    out = g.agg(flights=("cancelled", "size"), cancelled=("cancelled", "sum"),
                diverted=("diverted", "sum"),
                dep_n=("dep_delay", "count"), dep_sum=("dep_delay", "sum"), dep15=("dep15", "sum"),
                arr_n=("arr_delay", "count"), arr_sum=("arr_delay", "sum"), arr15=("arr15", "sum"),
                **{c: (c, "sum") for c in CAUSES})
    return out.reset_index()


def save(df, name):
    for c in df.select_dtypes("float").columns:
        df[c] = df[c].round(2)
    df.to_csv(AGG / f"{name}.csv.gz", index=False, compression="gzip")
    print(f"{name}: {len(df):,} rows")


def main():
    df = pd.read_pickle(WORK / "flights_2024.pkl")
    df["carrier"] = df["carrier"].astype(str)
    df["origin"] = df["origin"].astype(str)
    top = df["origin"].value_counts().head(40).index
    df["origin40"] = df["origin"].where(df["origin"].isin(top), "OTHER")

    save(metrics(df.groupby(["carrier", "month", "dow", "dep_hour"], observed=True)), "cube_time")
    save(metrics(df.groupby(["origin40", "carrier", "month"], observed=True)), "cube_airport")
    save(metrics(df.groupby(["origin40", "dep_hour"], observed=True)), "airport_hour")
    save(metrics(df.groupby(["date", "carrier"], observed=True)), "daily")

    # --- the snowball, per aircraft ---
    op = df[(df.cancelled == 0) & df["leg"].notna()].copy()
    op["leg_c"] = op["leg"].clip(upper=8).astype(int)
    save(op.groupby(["carrier", "month", "leg_c"]).agg(
        n=("dep15", "count"), dep15=("dep15", "sum"), dep_sum=("dep_delay", "sum"),
        late_ac=("c_late_aircraft", "sum")).reset_index(), "legs")

    t = op[op["prev_arr_delay"].notna() & op["dep_delay"].notna()].copy()
    t["prev_bin"] = pd.cut(t["prev_arr_delay"], [-1e4, 0, 15, 30, 60, 120, 240, 1e4],
                           labels=["early", "0-14", "15-29", "30-59", "60-119", "120-239", "240+"])
    t["buffer_bin"] = pd.cut(t["turn_buffer"], [0, 30, 45, 60, 90, 120, 180, 1440],
                             labels=["<30", "30-44", "45-59", "60-89", "90-119", "120-179", "180+"])
    t["absorbed"] = t["prev_arr_delay"] - t["dep_delay"]
    save(t.groupby(["carrier", "month", "prev_bin", "buffer_bin"], observed=True).agg(
        n=("dep15", "count"), dep15=("dep15", "sum"), dep_sum=("dep_delay", "sum"),
        absorbed_sum=("absorbed", "sum")).reset_index(), "propagation")

    # first flight of the aircraft's day -> its later legs
    first = op[op["leg"] == 1][["tail", "date", "dep_delay"]].rename(columns={"dep_delay": "first_dep"})
    rest = op[op["leg"] >= 2].merge(first, on=["tail", "date"])
    rest = rest[rest["first_dep"].notna()]
    rest["first_bin"] = pd.cut(rest["first_dep"], [-1e4, 0, 15, 60, 180, 1e4],
                               labels=["בזמן/מוקדם", "1-14 דק'", "15-59 דק'", "60-179 דק'", "180+ דק'"])
    save(rest.groupby(["carrier", "month", "first_bin", "leg_c"], observed=True).agg(
        n=("dep15", "count"), dep15=("dep15", "sum"), dep_sum=("dep_delay", "sum")).reset_index(),
        "first_vs_rest")

    # weather at the 10 big airports
    w = df[df["condition"].notna()]
    save(w.groupby(["origin", "month", "condition"], observed=True).agg(
        flights=("cancelled", "size"), cancelled=("cancelled", "sum"),
        dep_n=("dep_delay", "count"), dep_sum=("dep_delay", "sum"), dep15=("dep15", "sum"),
        c_weather=("c_weather", "sum"), c_nas=("c_nas", "sum")).reset_index(), "weather")

    # delay distribution (histogram) for the reliability tab
    del t, rest, w
    edges = np.array([-30] + list(range(-15, 181, 15)) + [240, 360])
    m = df["arr_delay"].notna().to_numpy()
    lo = edges[np.clip(np.searchsorted(edges, df["arr_delay"].to_numpy()[m], side="right") - 1,
                       0, len(edges) - 1)]
    h = pd.DataFrame({"carrier": df["carrier"].to_numpy()[m], "month": df["month"].to_numpy()[m],
                      "bin_lo": lo})
    save(h.groupby(["carrier", "month", "bin_lo"]).size().rename("n").reset_index(), "arr_hist")
    del h, lo

    # cancellation reasons
    c = df[df.cancelled == 1]
    save(c.groupby(["carrier", "month", "cancel_code"], observed=True).size()
         .rename("n").reset_index(), "cancel_codes")

    # example aircraft days for the timeline view
    rng = np.random.default_rng(7)
    days = op.groupby(["tail", "date"]).agg(legs=("leg", "max"), first=("dep_delay", "first"),
                                            carrier=("carrier", "first")).reset_index()
    days = days[days["legs"] >= 4]
    pick = pd.concat([days[days["first"] >= 45].sample(250, random_state=1),
                      days[days["first"].between(-10, 5)].sample(150, random_state=2)])
    ex = df.merge(pick[["tail", "date"]], on=["tail", "date"])
    ex = ex[["tail", "date", "carrier", "leg", "origin", "dest", "crs_dep_min", "crs_arr_min",
             "dep_delay", "arr_delay", "turn_buffer", "c_late_aircraft", "c_carrier", "c_weather",
             "c_nas", "cancelled"]].sort_values(["tail", "date", "leg"])
    save(ex, "aircraft_days")

    q = pd.read_csv(WORK / "quality.csv", index_col=0)
    q.to_csv(AGG / "quality.csv")


if __name__ == "__main__":
    main()
