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
    C: list[tuple] = []  # (section, quantity, value as written in the report, anchor text, window in characters)

    def add(sec, what, val, ctx=None, win=90):
        C.append((sec, what, val, ctx, win))

    # ---------------------------------------------------------------- data size & cleaning
    add("WHAT", "flights after cleaning", n0(q["rows"]), "אחרי הניקוי נשארו")
    add("WHAT", "cancelled", n0(q["cancelled"]), "טיסות מבוטלות (", 20)
    add("WHAT", "cancelled share", p2(q["cancelled"] / q["rows"]), "טיסות מבוטלות (", 30)
    add("WHAT", "diverted", n0(q["diverted"]), "ומוסטות (", 20)
    add("WHAT", "no tail number", n0(q["no_tail"]), "ללא מספר זנב", 40)
    add("WHAT", "no-tail share", f"{q['no_tail'] / q['rows'] * 100:.1f}%", "ללא מספר זנב", 40)
    add("WHAT", "valid aircraft turns", n0(q["valid_turns"]), "חיבורים תקינים", 20)
    add("WHAT", "flights with weather", n0(q["with_weather"]), "התצפית החמורה ביותר", 60)
    add("WHAT", "carriers", f"{int(q['carriers'])} חברות")
    add("WHAT", "origin airports", f"{int(q['airports'])} שדות")
    add("WHAT", "hourly cube rows", n0(len(cube)), "קוביה שעתית", 90)
    allrows = sum(len(r(n)) for n in ["cube", "routes", "daily", "legs", "propagation", "first_vs_rest", "weather",
                                      "aircraft_days"])
    ex_rows = len(r("aircraft_days"))
    add("WHAT", "rows in all tables", n0(allrows), "ובטבלאות נוספות", 160)
    lg_n = legs.n.sum()
    add("WHAT", "operated departures (snowball n)", n0(lg_n), "המראות שבוצעו", 25)
    add("WHAT", "turns with both delays known (heatmap n)", n0(prop.n.sum()), "משתמשת ב-", 20)
    add("WHAT", "turns excluded from heatmap", n0(q["valid_turns"] - prop.n.sum()), "חיבורים שבהם", 25)
    add("10x", "rows at 1x / 10x", f"{allrows:,} שורות הופכות ל-{(allrows - ex_rows) * 10 + ex_rows:,}")
    add("10x", "10x hourly-cube rows", n0(len(cube) * 10), "הקוביה השעתית:", 25)
    add("10x", "10x flights represented", n0(cube.flights.sum() * 10), "שמייצגות", 25)

    # ---------------------------------------------------------------- finding 1: airlines
    g = cube.groupby("carrier")[["flights", "cancelled", "arr_n", "arr_sum", "arr15"]].sum()
    g["mean"], g["r15"], g["cx"] = g.arr_sum / g.arr_n, g.arr15 / g.arr_n, g.cancelled / g.flights
    rm, r15 = g["mean"].rank(method="first").astype(int), g.r15.rank(method="first").astype(int)
    add("F1", "Alaska rank by mean", f"**{rm['AS']} מתוך 15**", "**Alaska** במקום", 20)
    add("F1", "Alaska mean", f"{g['mean']['AS']:.1f} דקות", "עיכוב נחיתה ממוצע", 20)
    add("F1", "Alaska rank by % late", f"**{r15['AS']}**", "אבל במקום", 10)
    add("F1", "Alaska % late", p1(g.r15["AS"]), "אבל במקום", 90)
    add("F1", "SkyWest ranks", f"ממקום {rm['OO']} למקום {r15['OO']}", "**SkyWest**", 30)
    add("F1", "Republic mean", f"{g['mean']['YX']:.1f} דקות", "**Republic** הכי טובה", 40)
    add("F1", "Republic % late", p1(g.r15["YX"]), "**Republic** הכי טובה", 60)
    add("F1", "Frontier % late", p1(g.r15["F9"]), "**Frontier** הכי גרועה", 30)
    add("F1", "Frontier mean", f"{g['mean']['F9']:.1f} דקות", "**Frontier** הכי גרועה", 60)
    add("F1", "American % late", p1(g.r15["AA"]), "**American** קרובה", 25)
    add("F1", "American mean", f"{g['mean']['AA']:.1f} דקות", "**American** קרובה", 50)
    add("F1", "Frontier cancelled", p1(g.cx["F9"]), "מבטלות", 15)
    add("F1", "Endeavor cancelled", p1(g.cx["9E"]), "מבטלות", 15)
    add("F1", "Southwest cancelled", p1(g.cx["WN"]), "**Southwest** עם", 15)
    add("F1", "Delta cancelled", p1(g.cx["DL"]), "**Delta** עם", 15)
    add("F1", "Endeavor mean", f"{g['mean']['9E']:.1f} דקות", "(Endeavor,", 15)
    rt = routes[(routes.origin == "ATL") & (routes.dest == "LGA")].groupby("carrier")[["flights", "arr_n", "arr15"]].sum()
    rt["r"] = rt.arr15 / rt.arr_n
    for c, nm in [("NK", "Spirit"), ("DL", "Delta"), ("WN", "Southwest"), ("B6", "JetBlue"), ("F9", "Frontier")]:
        add("F1", f"ATL-LGA {nm} % late", p1(rt.r[c]), f"| {nm} |", 10)
        add("F1", f"ATL-LGA {nm} n", f"| {int(rt.flights[c]):,} |", f"| {nm} |", 22)

    # ---------------------------------------------------------------- finding 2: snowball
    lg = legs.groupby("leg_c")[["n", "dep15", "dep_sum"]].sum()
    for k, word in [(1, "הראשונה ביום"), (2, "השנייה"), (3, "השלישית"), (4, "הרביעית"), (5, "החמישית"), (7, "השביעית")]:
        add("F2", f"flight {k} % late", p1(lg.dep15[k] / lg.n[k]), word, 8)
    add("F2", "flight 8+ % late", p1(lg.dep15[8] / lg.n[8]), "השמינית ומעלה", 30)
    add("F2", "flight 8+ n", n0(lg.n[8]), "השמינית ומעלה", 60)
    add("F2", "flight 1 n", n0(lg.n[1]), "קבוצה קטנה בהרבה", 30)
    add("F2", "mean delay flight 1", f"{lg.dep_sum[1] / lg.n[1]:.1f} דקות", "עולה מ-", 12)
    add("F2", "mean delay flight 7", f"{lg.dep_sum[7] / lg.n[7]:.1f} דקות", "בטיסה הראשונה ל-", 12)
    late = prop[~prop.prev_bin.isin(["On time / early", "1-14"])]
    ok = prop[prop.prev_bin.isin(["On time / early", "1-14"])]
    for what, val in [("after late landing: % next late", p1(late.dep15.sum() / late.n.sum())),
                      ("after late landing: n", n0(late.n.sum())),
                      ("after on-time landing: % next late", p1(ok.dep15.sum() / ok.n.sum())),
                      ("after on-time landing: n", n0(ok.n.sum()))]:
        add("F2", what, val, "**העברה ישירה:**", 260)
    b = late.groupby("buffer_bin")[["n", "dep15", "absorbed_sum"]].sum()
    add("F2", "late landing, <30 min turn", p1(b.dep15["<30"] / b.n["<30"]), "**זמן הקרקע הוא הבלם:**", 120)
    add("F2", "late landing, 90-119 min turn", p1(b.dep15["90-119"] / b.n["90-119"]), "**זמן הקרקע הוא הבלם:**", 160)
    add("F2", "minutes absorbed (90-119 min turn)", f"{b.absorbed_sum['90-119'] / b.n['90-119']:.0f} דקות",
        "**זמן הקרקע הוא הבלם:**", 200)
    f = fvr.groupby("first_bin")[["n", "dep15"]].sum()
    for what, val in [("first flight on time -> later late", p1(f.dep15["On time / early"] / f.n["On time / early"])),
                      ("first flight 1-3 h late -> later late", p1(f.dep15["1-3 hours late"] / f.n["1-3 hours late"])),
                      ("first flight 1-3 h late n", n0(f.n["1-3 hours late"]))]:
        add("F2", what, val, "**הטיסה הראשונה קובעת את היום:**", 200)
    hc = cube.groupby("dep_hour")[CAUSES].sum()
    sh = hc.c_late_aircraft / hc.sum(axis=1)
    add("F2", "late-aircraft share 06:00", f"{sh[6] * 100:.0f}%", "מאמת עצמאי", 160)
    add("F2", "late-aircraft share 19:00-20:00", f"{min(sh[19], sh[20]) * 100:.0f}%", "מאמת עצמאי", 200)
    hh = cube.groupby("dep_hour")[["dep_n", "dep15"]].sum()
    fr = cube[(cube.dow == 5) & (cube.dep_hour == 20)][["flights", "dep_n", "dep15"]].sum()
    for what, val in [("Friday 20:00 % late", p1(fr.dep15 / fr.dep_n)), ("Friday 20:00 n", n0(fr.flights)),
                      ("06:00 % late", p1(hh.dep15[6] / hh.dep_n[6])), ("20:00 % late", p1(hh.dep15[20] / hh.dep_n[20]))]:
        add("F2", what, val, "קליק על שישי 20:00", 130)
    dw = cube.groupby("dow")[["dep_n", "dep15"]].sum()
    for d, word in [(2, "שלישי"), (3, "רביעי"), (5, "שישי"), (1, "ושני")]:
        add("F2", f"weekday {d} % late", p1(dw.dep15[d] / dw.dep_n[d]), word, 8)
    add("F2", "overall % departing late", p1(cube.dep15.sum() / cube.dep_n.sum()), "ממוצע הכלל", 10)

    # ---------------------------------------------------------------- finding 3: causes & season
    tot = cube[CAUSES].sum()
    for c in CAUSES:
        add("F3", f"cause share {c}", p1(tot[c] / tot.sum()), "**הרכב הסיבות (2024):**", 260)
    cube["s"] = cube.month.map(SEASON)
    s = cube.groupby("s")[CAUSES + ["flights", "arr_n", "arr15", "cancelled", "dep_n", "dep15"]].sum()
    for se, row in [("Summer", "קיץ (יוני–אוגוסט) |"), ("Spring", "| אביב |"), ("Winter", "חורף (דצמבר–פברואר) |"),
                    ("Fall", "| סתיו |")]:
        add("F3", f"{se} % arriving late", p1(s.arr15[se] / s.arr_n[se]), row, 12)
        add("F3", f"{se} delay min per flight", f"| {s[CAUSES].sum(axis=1)[se] / s.flights[se]:.1f} |", row, 22)
        add("F3", f"{se} cancelled", p2(s.cancelled[se] / s.flights[se]), row, 34)
    add("F3", "winter extreme-weather share", p1(s.c_weather["Winter"] / s[CAUSES].sum(axis=1)["Winter"]), "ציפיית החורף", 130)
    add("F3", "summer extreme-weather share", p1(s.c_weather["Summer"] / s[CAUSES].sum(axis=1)["Summer"]), "ציפיית החורף", 150)
    add("F3", "summer % departing late (comparator B)", p1(s.dep15["Summer"] / s.dep_n["Summer"]), "B הוא יוני–אוגוסט", 50)
    add("F3", "summer flights (comparator B n)", n0(s.flights["Summer"]), "B הוא יוני–אוגוסט", 30)
    w = wx.groupby("condition")[["flights", "cancelled", "dep_n", "dep15"]].sum()
    for cnd, word in [("Thunderstorm", "סופת רעמים"), ("Snow / ice", "בשלג או קרח"), ("Clear", "במזג אוויר בהיר")]:
        add("F3", f"{cnd} % late", p1(w.dep15[cnd] / w.dep_n[cnd]), word, 20)
        add("F3", f"{cnd} % cancelled", p1(w.cancelled[cnd] / w.flights[cnd]), word, 45)
    add("F3", "Thunderstorm n", n0(w.flights["Thunderstorm"]), "סופת רעמים", 70)
    add("F3", "Thunderstorm share of departures", p2(w.flights["Thunderstorm"] / w.flights.sum()), "סופת רעמים", 85)
    add("F3", "Clear share of departures", p1(w.flights["Clear"] / w.flights.sum()), "במזג אוויר בהיר", 40)
    for col, word in [("dep_hour", "| שעת המראה |"), ("origin40", "| שדה מוצא |"), ("month", "| חודש |"),
                      ("carrier", "| חברה | Republic |"), ("dow", "| יום בשבוע |")]:
        bb = cube[cube.origin40 != "Other"] if col == "origin40" else cube
        gg = bb.groupby(col)[["flights", "dep_n", "dep15"]].sum()
        gg = gg[gg.flights >= max(300, gg.flights.sum() * 0.005)]
        rr = gg.dep15 / gg.dep_n
        add("F3", f"factor range {col} min", p1(rr.min()), word, 26)
        add("F3", f"factor range {col} max", p1(rr.max()), word, 50)

    # ---------------------------------------------------------------- unusual days
    a = daily.groupby("date")[["flights", "cancelled"]].sum()
    add("F4", "19 Jul all cancelled", p1(a.cancelled["2024-07-19"] / a.flights["2024-07-19"]), "ב-19 ביולי 2024 בוטלו", 15)
    d = daily[daily.date == "2024-07-19"].set_index("carrier")
    for c, nm in [("G4", "Allegiant"), ("9E", "Endeavor"), ("DL", "Delta")]:
        add("F4", f"19 Jul {nm} cancelled", p1(d.cancelled[c] / d.flights[c]), f"{nm} ביטלה", 12)
    dl = daily[daily.carrier == "DL"].set_index("date")
    cx = dl.cancelled / dl.flights
    four = cx[["2024-07-19", "2024-07-20", "2024-07-21", "2024-07-22"]]
    add("F4", "Delta 19-22 Jul range", f"{four.min() * 100:.0f}%–{four.max() * 100:.0f}%", "Delta המשיכה לבטל", 12)
    add("F4", "Delta normal daily median", p2(cx.median()), "חציון יומי רגיל", 12)

    # ---------------------------------------------------------------- flight-level (optional)
    pkl = ROOT / "data" / "work" / "flights_2024.pkl"
    if pkl.exists():
        df = pd.read_pickle(pkl)
        dd = df.dep_delay.dropna()
        add("WHAT", "columns after cleaning", f"{df.shape[1]} עמודות", "אחרי הניקוי נשארו", 40)
        add("WHAT", "dep delay median", f"{abs(dd.median()):.0f} דקות" if dd.median() < 0 else f"{dd.median():.0f} דקות",
            "חציון **", 14)
        add("WHAT", "dep delay median is negative", "−" if dd.median() < 0 else "+", "חציון **", 14)
        add("WHAT", "dep delay mean", f"{dd.mean():.1f} דקות", "ממוצע **", 14)
        add("WHAT", "dep delay p90", f"{dd.quantile(.9):.0f} דקות", "אחוזון 90 הוא", 14)
        add("WHAT", "dep delay p99", f"{dd.quantile(.99):.0f} דקות", "אחוזון 99 הוא", 14)
        add("WHAT", "share >= 3 h late", f"{(dd >= 180).mean() * 100:.1f}%", "ו-", 6)
        add("WHAT", "cause columns missing", f"{df.c_carrier.isna().mean() * 100:.1f}%", "בעמודות סיבות העיכוב יש", 8)
        add("WHAT", "all no-tail flights cancelled", "כולן טיסות מבוטלות" if bool(df.loc[df["tail"].isna(), "cancelled"].eq(1).all())
            else "NOT all no-tail flights are cancelled", "ללא מספר זנב", 40)
        med = df.groupby("carrier", observed=True).arr_delay.median()
        add("F1", "all airline medians negative", "**החציון של כל 15 החברות שלילי**" if (med < 0).all()
            else f"medians not all negative: {med.to_dict()}")
    else:
        print("note: data/work/flights_2024.pkl not found - flight-level checks skipped")

    # ---------------------------------------------------------------- check against the report
    text = REPORT.read_text(encoding="utf-8")
    flat = text.replace("**", "")
    rows, missing = [], 0
    for sec, what, val, ctx, win in C:
        alts = {val, val.replace("**", ""), val.replace("-", "\u2212"), val.replace("-", "\u200e\u2212")}
        if ctx is None:
            found = any(a in text or a in flat for a in alts)
        else:  # the value must sit next to its own label, not anywhere in the report
            found, i = False, text.find(ctx)
            while i >= 0 and not found:
                window = text[max(0, i - win):i + len(ctx) + win]
                found = any(a in window or a in window.replace("**", "") for a in alts)
                i = text.find(ctx, i + 1)
        missing += not found
        where = f"next to “{ctx}”" if ctx else "anywhere"
        rows.append(f"| {sec} | {what} | `{val}` | {where} | {'✓' if found else '✗ not found'} |")
    out = ["# Number verification", "",
           "Generated by `python scripts/verify_numbers.py`: every value is recomputed from `data/agg/` "
           "(and from `data/work/flights_2024.pkl` for flight-level statistics) and searched for in "
           "`docs/final-report.md`.", "",
           "Each value must appear next to its own label in the report (the anchor text, within a few characters),",
           "so a matching number elsewhere in the report cannot make a check pass.", "",
           f"**{len(C) - missing} of {len(C)} values found in the report as recomputed.**", "",
           "| Section | Quantity | Recomputed value | Where | In report |", "|---|---|---|---|---|"] + rows
    (ROOT / "docs" / "verification-numbers.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    json.dump({c[1]: c[2] for c in C}, open(ROOT / "docs" / "metrics.json", "w"), ensure_ascii=False, indent=1)
    for row in rows:
        if "✗" in row:
            print(row)
    print(f"{len(C) - missing}/{len(C)} values found")
    sys.exit(1 if missing else 0)


if __name__ == "__main__":
    main()
