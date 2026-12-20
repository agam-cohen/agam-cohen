"""Recompute every number cited in docs/final-report.md and check that the report states it.

Sources: data/agg/*.csv.gz (always), data/work/flights_2024.pkl (flight-level checks; skipped if absent),
docs/benchmark-10x.md (timings are measured, not recomputed). Writes docs/verification-numbers.md.
Exit code 1 if a cited value is missing from the report.
Usage:  python scripts/verify_numbers.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
AGG = ROOT / "data" / "agg"
REPORT = ROOT / "docs" / "final-report.md"
CAUSES = ["c_late_aircraft", "c_carrier", "c_nas", "c_weather", "c_security"]
SEASON = {12: "Winter", 1: "Winter", 2: "Winter", 3: "Spring", 4: "Spring", 5: "Spring",
          6: "Summer", 7: "Summer", 8: "Summer", 9: "Fall", 10: "Fall", 11: "Fall"}
r = lambda n: pd.read_csv(AGG / f"{n}.csv.gz")  # noqa: E731
p1 = lambda x: f"{x * 100:.1f}%"  # noqa: E731
p2 = lambda x: f"{x * 100:.2f}%"  # noqa: E731
n0 = lambda x: f"{int(x):,}"  # noqa: E731


def main() -> None:
    cube, legs, prop, fvr, daily, wx, routes = (r(n) for n in
                                                 ["cube", "legs", "propagation", "first_vs_rest", "daily", "weather", "routes"])
    q = pd.read_csv(AGG / "quality.csv", index_col=0)["value"]
    C: list[tuple[str, str, str]] = []  # (section, what, value as written in the report)

    def add(sec, what, val):
        C.append((sec, what, val))

    # ---------------------------------------------------------------- data size & cleaning
    for k, lab in [("rows", "flights after cleaning"), ("cancelled", "cancelled"), ("diverted", "diverted"),
                   ("no_tail", "no tail number"), ("valid_turns", "valid aircraft turns"),
                   ("with_weather", "flights with weather")]:
        add("WHAT", lab, n0(q[k]))
    add("WHAT", "carriers", f"{int(q['carriers'])} חברות")
    add("WHAT", "origin airports", f"{int(q['airports'])} שדות")
    add("WHAT", "cancelled share", p2(q["cancelled"] / q["rows"]))
    add("WHAT", "no-tail share", f"{q['no_tail'] / q['rows'] * 100:.1f}%")
    add("WHAT", "cube rows", n0(len(cube)))
    lg_n = legs.n.sum()
    add("WHAT", "operated departures with tail number (snowball n)", n0(lg_n))
    add("WHAT", "turns with both delays known (heatmap n)", n0(prop.n.sum()))
    add("WHAT", "turns excluded from heatmap (a leg cancelled/diverted)", n0(q["valid_turns"] - prop.n.sum()))
    add("10x", "10x cube rows", n0(len(cube) * 10))
    add("10x", "10x flights represented", n0(cube.flights.sum() * 10))

    # ---------------------------------------------------------------- finding 1: airlines
    g = cube.groupby("carrier")[["flights", "cancelled", "arr_n", "arr_sum", "arr15", "dep_n", "dep15"]].sum()
    g["mean"], g["r15"], g["cx"] = g.arr_sum / g.arr_n, g.arr15 / g.arr_n, g.cancelled / g.flights
    rm, r15 = g["mean"].rank(method="first").astype(int), g.r15.rank(method="first").astype(int)
    add("F1", "Alaska rank by mean", f"במקום **5 מתוך 15**" if rm["AS"] == 5 else f"rank {rm['AS']}")
    add("F1", "Alaska mean", f"{g['mean']['AS']:.1f} דקות")
    add("F1", "Alaska rank by % late", f"במקום **{r15['AS']}**")
    add("F1", "Alaska % late", p1(g.r15["AS"]))
    add("F1", "SkyWest ranks", f"ממקום {rm['OO']} למקום {r15['OO']}")
    for c, nm in [("YX", "Republic"), ("F9", "Frontier"), ("AA", "American")]:
        add("F1", f"{nm} % late", p1(g.r15[c]))
        add("F1", f"{nm} mean", f"{g['mean'][c]:.1f}")
    for c, nm in [("F9", "Frontier"), ("9E", "Endeavor"), ("WN", "Southwest"), ("DL", "Delta")]:
        add("F1", f"{nm} cancelled", p1(g.cx[c]))
    add("F1", "Endeavor mean", f"{g['mean']['9E']:.1f} דקות")
    rt = routes[(routes.origin == "ATL") & (routes.dest == "LGA")].groupby("carrier")[["flights", "arr_n", "arr15"]].sum()
    rt["r"] = rt.arr15 / rt.arr_n
    for c, nm in [("NK", "Spirit"), ("DL", "Delta"), ("WN", "Southwest"), ("B6", "JetBlue"), ("F9", "Frontier")]:
        add("F1", f"ATL-LGA {nm} % late", p1(rt.r[c]))
    for c in ["NK", "DL"]:
        add("F1", f"ATL-LGA {c} n", n0(rt.flights[c]))

    # ---------------------------------------------------------------- finding 2: snowball
    lg = legs.groupby("leg_c")[["n", "dep15", "dep_sum"]].sum()
    for k in [1, 2, 3, 4, 5, 7]:
        add("F2", f"leg {k} % late", p1(lg.dep15[k] / lg.n[k]))
    add("F2", "leg 8+ % late", p1(lg.dep15[8] / lg.n[8]))
    add("F2", "mean delay leg 1", f"{lg.dep_sum[1] / lg.n[1]:.1f}")
    add("F2", "mean delay leg 7", f"{lg.dep_sum[7] / lg.n[7]:.1f}")
    late = prop[~prop.prev_bin.isin(["On time / early", "1-14"])]
    ok = prop[prop.prev_bin.isin(["On time / early", "1-14"])]
    add("F2", "after late landing: % next late", p1(late.dep15.sum() / late.n.sum()))
    add("F2", "after late landing: n", n0(late.n.sum()))
    add("F2", "after on-time landing: % next late", p1(ok.dep15.sum() / ok.n.sum()))
    add("F2", "after on-time landing: n", n0(ok.n.sum()))
    b = late.groupby("buffer_bin")[["n", "dep15", "absorbed_sum"]].sum()
    add("F2", "late landing, <30 min turn", p1(b.dep15["<30"] / b.n["<30"]))
    add("F2", "late landing, 90-119 min turn", p1(b.dep15["90-119"] / b.n["90-119"]))
    add("F2", "minutes absorbed with 90-119 min turn", f"{b.absorbed_sum['90-119'] / b.n['90-119']:.0f} דקות")
    f = fvr.groupby("first_bin")[["n", "dep15"]].sum()
    add("F2", "first flight on time -> later late", p1(f.dep15["On time / early"] / f.n["On time / early"]))
    add("F2", "first flight 1-3 h late -> later late", p1(f.dep15["1-3 hours late"] / f.n["1-3 hours late"]))
    add("F2", "first flight 1-3 h late n", n0(f.n["1-3 hours late"]))
    hc = cube.groupby("dep_hour")[CAUSES].sum()
    sh = hc.c_late_aircraft / hc.sum(axis=1)
    add("F2", "late-aircraft share 06:00", f"{sh[6] * 100:.0f}%")
    add("F2", "late-aircraft share 19:00-20:00", f"{min(sh[19], sh[20]) * 100:.0f}%")
    hh = cube.groupby("dep_hour")[["dep_n", "dep15"]].sum()
    add("F2", "06:00 % late", p1(hh.dep15[6] / hh.dep_n[6]))
    add("F2", "20:00 % late", p1(hh.dep15[20] / hh.dep_n[20]))
    fr = cube[(cube.dow == 5) & (cube.dep_hour == 20)][["flights", "dep_n", "dep15"]].sum()
    add("F2", "Friday 20:00 % late", p1(fr.dep15 / fr.dep_n))
    add("F2", "Friday 20:00 n", n0(fr.flights))
    dw = cube.groupby("dow")[["dep_n", "dep15"]].sum()
    for d, nm in [(1, "Monday"), (2, "Tuesday"), (3, "Wednesday"), (5, "Friday")]:
        add("F2", f"{nm} % late", p1(dw.dep15[d] / dw.dep_n[d]))
    add("F2", "overall % departing late", p1(cube.dep15.sum() / cube.dep_n.sum()))

    # ---------------------------------------------------------------- finding 3: causes & season
    tot = cube[CAUSES].sum()
    for c in CAUSES:
        add("F3", f"cause share {c}", p1(tot[c] / tot.sum()))
    cube["s"] = cube.month.map(SEASON)
    s = cube.groupby("s")[CAUSES + ["flights", "arr_n", "arr15", "cancelled", "dep_n", "dep15"]].sum()
    for se in ["Summer", "Spring", "Winter", "Fall"]:
        add("F3", f"{se} % arriving late", p1(s.arr15[se] / s.arr_n[se]))
        add("F3", f"{se} delay min per flight", f"| {s[CAUSES].sum(axis=1)[se] / s.flights[se]:.1f} |")
        add("F3", f"{se} cancelled", p2(s.cancelled[se] / s.flights[se]))
    add("F3", "winter extreme-weather share", p1(s.c_weather["Winter"] / s[CAUSES].sum(axis=1)["Winter"]))
    add("F3", "summer extreme-weather share", p1(s.c_weather["Summer"] / s[CAUSES].sum(axis=1)["Summer"]))
    add("F3", "summer % departing late (comparator B)", p1(s.dep15["Summer"] / s.dep_n["Summer"]))
    w = wx.groupby("condition")[["flights", "cancelled", "dep_n", "dep15"]].sum()
    for cnd in ["Thunderstorm", "Snow / ice", "Clear"]:
        add("F3", f"{cnd} % late", p1(w.dep15[cnd] / w.dep_n[cnd]))
        add("F3", f"{cnd} % cancelled", p1(w.cancelled[cnd] / w.flights[cnd]))
    add("F3", "Thunderstorm n", n0(w.flights["Thunderstorm"]))
    add("F3", "Thunderstorm share of departures", p2(w.flights["Thunderstorm"] / w.flights.sum()))
    add("F3", "Clear share of departures", p1(w.flights["Clear"] / w.flights.sum()))
    for col, nm in [("dep_hour", "hour"), ("origin40", "airport"), ("month", "month"), ("carrier", "airline"),
                    ("dow", "weekday")]:
        bb = cube[cube.origin40 != "Other"] if col == "origin40" else cube
        gg = bb.groupby(col)[["flights", "dep_n", "dep15"]].sum()
        gg = gg[gg.flights >= max(300, gg.flights.sum() * 0.005)]
        rr = gg.dep15 / gg.dep_n
        add("F3", f"factor range {nm} min", p1(rr.min()))
        add("F3", f"factor range {nm} max", p1(rr.max()))

    # ---------------------------------------------------------------- unusual days
    a = daily.groupby("date")[["flights", "cancelled"]].sum()
    add("F4", "19 Jul all cancelled", p1(a.cancelled["2024-07-19"] / a.flights["2024-07-19"]))
    d = daily[daily.date == "2024-07-19"].set_index("carrier")
    for c, nm in [("G4", "Allegiant"), ("9E", "Endeavor"), ("DL", "Delta")]:
        add("F4", f"19 Jul {nm} cancelled", p1(d.cancelled[c] / d.flights[c]))
    dl = daily[daily.carrier == "DL"].set_index("date")
    cx = dl.cancelled / dl.flights
    four = cx[["2024-07-19", "2024-07-20", "2024-07-21", "2024-07-22"]]
    add("F4", "Delta 19-22 Jul range", f"{four.min() * 100:.0f}%–{four.max() * 100:.0f}%")
    add("F4", "Delta normal daily median", p2(cx.median()))

    # ---------------------------------------------------------------- flight-level (optional)
    pkl = ROOT / "data" / "work" / "flights_2024.pkl"
    if pkl.exists():
        df = pd.read_pickle(pkl, )
        dd = df.dep_delay.dropna()
        add("WHAT", "columns after cleaning", f"{df.shape[1]} עמודות")
        add("WHAT", "dep delay median", f"‎−{abs(dd.median()):.0f} דקות" if dd.median() < 0 else f"{dd.median():.0f}")
        add("WHAT", "dep delay mean", f"{dd.mean():.1f} דקות")
        add("WHAT", "dep delay p90", f"אחוזון 90 הוא {dd.quantile(.9):.0f}")
        add("WHAT", "dep delay p99", f"אחוזון 99 הוא {dd.quantile(.99):.0f}")
        add("WHAT", "share >= 3 h late", f"{(dd >= 180).mean() * 100:.1f}%")
        add("WHAT", "cause columns missing", f"{df.c_carrier.isna().mean() * 100:.1f}%")
        med = df.groupby("carrier", observed=True).arr_delay.median()
        add("F1", "all airline medians negative", "**החציון של כל 15 החברות שלילי**" if (med < 0).all()
            else f"medians not all negative: {med.to_dict()}")
    else:
        print("note: data/work/flights_2024.pkl not found - flight-level checks skipped")

    # ---------------------------------------------------------------- check against the report
    text = REPORT.read_text(encoding="utf-8")
    flat = text.replace("**", "")
    rows, missing = [], 0
    for sec, what, val in C:
        alts = {val, val.replace("**", ""), val.replace("-", "\u2212"), val.replace("-", "\u200e\u2212")}
        found = any(a in text or a in flat for a in alts)
        missing += not found
        rows.append(f"| {sec} | {what} | `{val}` | {'✓' if found else '✗ not in report'} |")
    out = ["# Number verification", "",
           "Generated by `python scripts/verify_numbers.py`: every value is recomputed from `data/agg/` "
           "(and from `data/work/flights_2024.pkl` for flight-level statistics) and searched for in "
           "`docs/final-report.md`.", "",
           f"**{len(C) - missing} of {len(C)} values found in the report as recomputed.**", "",
           "| Section | Quantity | Recomputed value | In report |", "|---|---|---|---|"] + rows
    (ROOT / "docs" / "verification-numbers.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    json.dump({w: v for _, w, v in C}, open(ROOT / "docs" / "metrics.json", "w"), ensure_ascii=False, indent=1)
    for row in rows:
        if "✗" in row:
            print(row)
    print(f"{len(C) - missing}/{len(C)} values found")
    sys.exit(1 if missing else 0)


if __name__ == "__main__":
    main()
