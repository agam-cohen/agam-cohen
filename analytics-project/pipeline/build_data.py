"""
Step 1 - clean and merge the raw data.

Inputs (download links in README):
  data/raw/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2024_<m>.zip  (BTS, 12 files)
  data/raw/asos.csv  (hourly airport weather, Iowa Environmental Mesonet / NOAA ASOS)

Output:
  data/work/flights_2024.pkl   - one row per scheduled flight, cleaned (~7M rows)

Cleaning rules
  * Cancelled flights keep NaN delays (never 0). Diverted flights are flagged separately.
  * Delay-cause minutes are only reported by BTS when ArrDelay >= 15; elsewhere they stay NaN.
  * Significant delay = 15+ minutes (BTS standard).
  * Per aircraft (Tail_Number) and day, flights are ordered by scheduled departure ->
    leg number, previous leg's arrival delay, and scheduled ground time (turn buffer).
"""
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "raw"
WORK = ROOT / "data" / "work"
WORK.mkdir(parents=True, exist_ok=True)

COLS = ["FlightDate", "Month", "DayOfWeek", "Reporting_Airline", "Tail_Number",
        "Flight_Number_Reporting_Airline", "Origin", "Dest", "CRSDepTime", "DepTime",
        "DepDelay", "CRSArrTime", "ArrDelay", "Cancelled", "CancellationCode", "Diverted",
        "Distance", "TaxiOut", "CarrierDelay", "WeatherDelay", "NASDelay", "SecurityDelay",
        "LateAircraftDelay"]
CAUSES = ["CarrierDelay", "WeatherDelay", "NASDelay", "SecurityDelay", "LateAircraftDelay"]


def hhmm_to_min(s):
    s = pd.to_numeric(s, errors="coerce")
    return (s // 100) * 60 + s % 100


def load_month(path):
    with zipfile.ZipFile(path) as z:
        name = [n for n in z.namelist() if n.endswith(".csv")][0]
        with z.open(name) as f:
            df = pd.read_csv(f, usecols=COLS, dtype={"CRSDepTime": str, "DepTime": str,
                                                     "CRSArrTime": str, "Tail_Number": str,
                                                     "CancellationCode": str})
    return df


def main():
    files = sorted(RAW.glob("On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2024_*.zip"),
                   key=lambda p: int(p.stem.rsplit("_", 1)[1]))
    assert len(files) == 12, f"expected 12 monthly files in {RAW}, found {len(files)}"
    parts = []
    for p in files:
        d = load_month(p)
        print(f"{p.name}: {len(d):,} rows")
        parts.append(d)
    df = pd.concat(parts, ignore_index=True)
    del parts
    n_raw = len(df)

    df = df.rename(columns={"Reporting_Airline": "carrier", "Tail_Number": "tail",
                            "Flight_Number_Reporting_Airline": "flight_no", "Origin": "origin",
                            "Dest": "dest", "Month": "month", "DayOfWeek": "dow",
                            "FlightDate": "date", "DepDelay": "dep_delay", "ArrDelay": "arr_delay",
                            "Cancelled": "cancelled", "Diverted": "diverted",
                            "CancellationCode": "cancel_code", "Distance": "distance",
                            "TaxiOut": "taxi_out"})
    df = df.drop_duplicates()
    n_dup = n_raw - len(df)

    df["cancelled"] = df["cancelled"].fillna(0).astype("int8")
    df["diverted"] = df["diverted"].fillna(0).astype("int8")
    df.loc[df.cancelled == 1, ["dep_delay", "arr_delay"]] = np.nan
    df.loc[df.diverted == 1, "arr_delay"] = np.nan

    # times
    df["crs_dep_min"] = hhmm_to_min(df.pop("CRSDepTime")).astype("float32")
    df["crs_arr_min"] = hhmm_to_min(df.pop("CRSArrTime")).astype("float32")
    df.pop("DepTime")
    df["dep_hour"] = (df["crs_dep_min"] // 60).clip(0, 23).astype("int8")

    # flags (BTS standard >= 15)
    df["dep15"] = (df["dep_delay"] >= 15).astype("float32").where(df["dep_delay"].notna())
    df["arr15"] = (df["arr_delay"] >= 15).astype("float32").where(df["arr_delay"].notna())

    # causes only when reported (arr_delay >= 15)
    rep = df["arr_delay"] >= 15
    for c in CAUSES:
        df.loc[~rep, c] = np.nan
        df.loc[rep, c] = df.loc[rep, c].fillna(0)
    df = df.rename(columns={"CarrierDelay": "c_carrier", "WeatherDelay": "c_weather",
                            "NASDelay": "c_nas", "SecurityDelay": "c_security",
                            "LateAircraftDelay": "c_late_aircraft"})

    # ---- aircraft rotations (the real snowball) ----
    df["tail"] = df["tail"].where(df["tail"].notna() & (df["tail"].str.len() >= 3))
    df = df.sort_values(["tail", "date", "crs_dep_min"], kind="mergesort").reset_index(drop=True)
    g = df[df["tail"].notna()].groupby(["tail", "date"], sort=False)
    has = df["tail"].notna()
    df.loc[has, "leg"] = g.cumcount() + 1
    df.loc[has, "legs_today"] = g["flight_no"].transform("size")
    df.loc[has, "prev_arr_delay"] = g["arr_delay"].shift(1)
    df.loc[has, "prev_crs_arr_min"] = g["crs_arr_min"].shift(1)
    df.loc[has, "prev_dest"] = g["dest"].shift(1)
    df.loc[has, "first_dep_delay"] = g["dep_delay"].transform("first")
    df["turn_buffer"] = df["crs_dep_min"] - df["prev_crs_arr_min"]
    # a valid turn = previous leg landed where this one departs, same day, positive buffer
    ok = (df["prev_dest"] == df["origin"]) & (df["turn_buffer"] > 0)
    df.loc[~ok, ["turn_buffer", "prev_arr_delay"]] = np.nan
    df = df.drop(columns=["prev_crs_arr_min", "prev_dest"])

    for c in ["month", "dow", "leg", "legs_today"]:
        df[c] = df[c].astype("float32") if df[c].isna().any() else df[c].astype("int16")
    for c in df.select_dtypes("float64").columns:
        df[c] = df[c].astype("float32")
    for c in ["carrier", "origin", "dest", "cancel_code"]:
        df[c] = df[c].astype("category")

    # ---- weather (10 big airports) ----
    w = pd.read_csv(RAW / "asos.csv", na_values=["M"], low_memory=False)
    tz = {"ATL": "America/New_York", "CLT": "America/New_York", "MCO": "America/New_York",
          "LGA": "America/New_York", "DFW": "America/Chicago", "ORD": "America/Chicago",
          "DEN": "America/Denver", "PHX": "America/Phoenix", "LAX": "America/Los_Angeles",
          "LAS": "America/Los_Angeles"}
    w["p01i"] = pd.to_numeric(w["p01i"].replace("T", "0.001"), errors="coerce")
    w["valid"] = pd.to_datetime(w["valid"], utc=True)
    out = []
    for st, z in tz.items():
        s = w[w.station == st].copy()
        s["local"] = s["valid"].dt.tz_convert(z).dt.tz_localize(None).dt.floor("h")
        wx = s["wxcodes"].fillna("")
        s["snow"] = wx.str.contains("SN|PL|FZ").astype(int)
        s["thunder"] = wx.str.contains("TS").astype(int)
        s["rain"] = wx.str.contains("RA|DZ").astype(int)
        s["fog"] = (wx.str.contains("FG|BR") | (s["vsby"] < 3)).astype(int)
        a = s.groupby("local").agg(temp_f=("tmpf", "mean"), wind_kt=("sknt", "max"),
                                   gust_kt=("gust", "max"), precip_in=("p01i", "max"),
                                   vis_mi=("vsby", "min"), snow=("snow", "max"),
                                   thunder=("thunder", "max"), rain=("rain", "max"),
                                   fog=("fog", "max")).reset_index()
        a["origin"] = st
        out.append(a)
    wh = pd.concat(out, ignore_index=True)
    wh["condition"] = np.select(
        [wh.thunder == 1, wh.snow == 1, wh.fog == 1, (wh.rain == 1) | (wh.precip_in > 0.01),
         wh.wind_kt >= 20],
        ["סופת רעמים", "שלג/קרח", "ערפל/ראות נמוכה", "גשם", "רוח חזקה"], default="בהיר")
    wh.to_pickle(WORK / "weather_hourly.pkl")

    df["dep_local_hour"] = (pd.to_datetime(df["date"]) +
                            pd.to_timedelta(df["dep_hour"].astype(int), unit="h"))
    df["origin"] = df["origin"].astype(str)
    df = df.merge(wh[["origin", "local", "condition", "precip_in", "wind_kt", "vis_mi", "temp_f"]],
                  left_on=["origin", "dep_local_hour"], right_on=["origin", "local"], how="left")
    df = df.drop(columns=["local", "dep_local_hour"])
    df["origin"] = df["origin"].astype("category")

    df.to_pickle(WORK / "flights_2024.pkl")
    q = {"raw_rows": n_raw, "duplicates_removed": n_dup, "rows": len(df),
         "cancelled": int(df.cancelled.sum()), "diverted": int(df.diverted.sum()),
         "no_tail": int(df["tail"].isna().sum()), "carriers": df.carrier.nunique(),
         "airports": df.origin.nunique(), "with_weather": int(df.condition.notna().sum()),
         "valid_turns": int(df.turn_buffer.notna().sum())}
    pd.Series(q).to_csv(WORK / "quality.csv", header=["value"])
    print(pd.Series(q).to_string())


if __name__ == "__main__":
    main()
