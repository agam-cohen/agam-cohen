"""Build data/episodes.json - analytical episodes whose 'observed' numbers are computed from data/agg/.

Each episode stores the starting question, the team's prior expectation, the observed result, interpretation,
alternative explanations, uncertainty notes and the exact dashboard state (URL parameters) to reproduce it.
Run:  python scripts/build_episodes.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
AGG = ROOT / "data" / "agg"
r = lambda n: pd.read_csv(AGG / f"{n}.csv.gz", dtype={"tail": str})  # noqa: E731


AIRLINE = {"AA": "American", "AS": "Alaska", "B6": "JetBlue", "DL": "Delta", "F9": "Frontier", "G4": "Allegiant",
           "HA": "Hawaiian", "MQ": "Envoy", "NK": "Spirit", "OH": "PSA", "OO": "SkyWest", "UA": "United",
           "WN": "Southwest", "YX": "Republic", "9E": "Endeavor"}


def p(x: float, d: int = 1) -> str:
    return f"{x * 100:.{d}f}%"


def main() -> None:
    cube, legs, prop, fvr, daily, wx = r("cube"), r("legs"), r("propagation"), r("first_vs_rest"), r("daily"), r("weather")
    eps = []

    g = legs.groupby("leg_c")[["n", "dep15", "dep_sum"]].sum()
    g["r"] = g.dep15 / g.n
    peak = int(g.r.idxmax())
    eps.append(dict(
        id="E1", question="Does a delay snowball through an aircraft's day?",
        expectation="If a plane's early flight is late, its later flights that day will also be late.",
        observed=f"1st flight of the day: {p(g.r[1])} depart 15+ min late (n = {int(g.n[1]):,}); flight {peak}: "
                 f"{p(g.r[peak])} (n = {int(g.n[peak]):,}). Mean departure delay rises from {g.dep_sum[1] / g.n[1]:.1f} "
                 f"to {g.dep_sum[peak] / g.n[peak]:.1f} min.",
        interpretation="Delay accumulates along the aircraft rotation.",
        alternatives="Later flights also depart in busier afternoon/evening hours (congestion, thunderstorms), so part "
                     "of the rise is time-of-day, not propagation.",
        uncertainty="Tail-number linking excludes flights without a tail number; 8 = 8 or more flights.",
        state={"view": "snowball", "s_split": "all", "s_metric": "late"}))

    late = prop[~prop.prev_bin.isin(["On time / early", "1-14"])]
    ok = prop[prop.prev_bin.isin(["On time / early", "1-14"])]
    b = late.groupby("buffer_bin")[["n", "dep15", "absorbed_sum"]].sum()
    b["r"] = b.dep15 / b.n
    eps.append(dict(
        id="E2", question="How much of a late arrival is passed on, and does ground time stop it?",
        expectation="Not formulated in advance (follow-up question to E1).",
        observed=f"After landing 15+ min late, {p(late.dep15.sum() / late.n.sum())} of next departures are 15+ min late "
                 f"(n = {int(late.n.sum()):,}) vs {p(ok.dep15.sum() / ok.n.sum())} after an on-time landing "
                 f"(n = {int(ok.n.sum()):,}). With <30 min scheduled ground time: {p(b.r['<30'])}; with 90-119 min: "
                 f"{p(b.r['90-119'])} (mean {b.absorbed_sum['90-119'] / b.n['90-119']:.0f} min absorbed).",
        interpretation="Scheduled turn time is the main brake on propagation.",
        alternatives="Long turns are more common at outstations and off-peak hours, which are less congested anyway.",
        uncertainty="Turn time is the scheduled, not actual, ground time.",
        state={"view": "snowball", "p_metric": "late"}))

    f = fvr.groupby("first_bin")[["n", "dep15"]].sum()
    f["r"] = f.dep15 / f.n
    eps.append(dict(
        id="E3", question="If the plane's first flight of the day is late, what happens to its later flights?",
        expectation="Later flights of the same plane will be late as well.",
        observed=f"Later flights late when the first flight was on time/early: {p(f.r['On time / early'])} "
                 f"(n = {int(f.n['On time / early']):,}); 1-3 hours late: {p(f.r['1-3 hours late'])} "
                 f"(n = {int(f.n['1-3 hours late']):,}).",
        interpretation="Confirmed at aircraft level. The same test at system level on the 8,837-flight sample was "
                       "inconclusive (morning vs evening Spearman rho = 0.07) because flights could not be linked.",
        alternatives="Bad-weather days delay both the first and later flights (common cause).",
        uncertainty="Weather-day confounding is not removed.",
        state={"view": "snowball", "s_split": "first"}))

    c = cube.groupby("carrier")[["arr_n", "arr_sum", "arr15", "flights", "cancelled"]].sum()
    c["avg"], c["r15"] = c.arr_sum / c.arr_n, c.arr15 / c.arr_n
    ra, r15 = c.avg.rank(method="first").astype(int), c.r15.rank(method="first").astype(int)
    eps.append(dict(
        id="E4", question="Is the airline with a low average delay also the one least likely to be late?",
        expectation="An airline with a low average delay will also have few 15+ minute delays and few cancellations.",
        observed=f"Alaska (AS): rank {ra['AS']} by average arrival delay ({c.avg['AS']:.1f} min) but rank {r15['AS']} by "
                 f"share arriving 15+ min late ({p(c.r15['AS'])}). SkyWest (OO): rank {ra['OO']} → {r15['OO']}. "
                 f"Best by share late: Republic ({p(c.r15['YX'])}); worst: Frontier ({p(c.r15['F9'])}).",
        interpretation="The mean is pulled by early arrivals and a few extreme delays; rankings differ by measure.",
        alternatives="Network differences (hubs, route length, regional vs mainline) - not airline effort alone.",
        uncertainty="Differences of 1-2 points between mid-table airlines are not meaningful for a traveller.",
        state={"view": "reliability", "rk_l": "avg_arr", "rk_r": "arr_ge15", "hl": "AS"}))

    # same rule as the dashboard's "Which choice changes your risk the most?" dumbbell (% departing 15+ min late)
    rng = []
    for col, lab, fmt in [("dep_hour", "Departure hour", lambda v: f"{int(v):02d}:00"),
                          ("origin40", "Departure airport", str),
                          ("month", "Month", lambda v: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep",
                                                        "Oct", "Nov", "Dec"][int(v) - 1]),
                          ("carrier", "Airline", lambda v: AIRLINE.get(v, v)), ("dow", "Day of week", lambda v: ["Mon", "Tue", "Wed", "Thu", "Fri",
                                                                                          "Sat", "Sun"][int(v) - 1])]:
        bb = cube[cube.origin40 != "Other"] if col == "origin40" else cube
        h = bb.groupby(col)[["flights", "dep_n", "dep15"]].sum()
        h = h[h.flights >= max(300, h.flights.sum() * 0.005)]
        h["r"] = h.dep15 / h.dep_n
        rng.append(f"{lab} {p(h.r.min())} ({fmt(h.r.idxmin())}) to {p(h.r.max())} ({fmt(h.r.idxmax())})")
    eps.append(dict(
        id="E5", question="Which choice changes the risk of a delay the most?",
        expectation="Not formulated in advance.",
        observed="Share departing 15+ min late, best to worst value: " + "; ".join(rng) + ".",
        interpretation="Time of day is the largest single lever for a traveller; the weekday matters least.",
        alternatives="Hour and airline are correlated (network carriers' schedules), ranges are marginal not causal.",
        uncertainty="Ranges depend on the minimum-volume threshold used to exclude tiny groups "
                    "(max(300 flights, 0.5% of the selection)).",
        state={"view": "causes", "f_m": "late"}))

    dl = daily[daily.carrier == "DL"].set_index("date")
    jul = [f"2024-07-{d}" for d in (19, 20, 21, 22)]
    vals = ", ".join(f"{d[-2:]} Jul {p(dl.cancelled[d] / dl.flights[d], 0)}" for d in jul)
    eps.append(dict(
        id="E6", question="Which airline had an unusual week, and why?",
        expectation="Not formulated in advance (question from the user-observation task).",
        observed=f"Delta cancelled {vals} of its flights (n per day ≈ {int(dl.flights[jul].mean()):,}).",
        interpretation="Matches the 19 July 2024 CrowdStrike/Windows IT outage; DOT classified the disruption as "
                       "controllable by the airline.",
        alternatives="None found in the data; the event is external information (news), not in the dataset.",
        uncertainty="Attribution to the IT outage relies on external reporting.",
        state={"view": "calendar", "cal_m": "cancel", "cal_who": "DL", "cal_day": "2024-07-19"}))

    cube["season"] = cube.month.map({12: "Winter", 1: "Winter", 2: "Winter", 3: "Spring", 4: "Spring", 5: "Spring",
                                     6: "Summer", 7: "Summer", 8: "Summer", 9: "Fall", 10: "Fall", 11: "Fall"})
    cz = ["c_weather", "c_nas", "c_carrier", "c_late_aircraft", "c_security"]
    s = cube.groupby("season")[["arr_n", "arr15", "flights", "cancelled"] + cz].sum()
    tot = s[cz].sum(axis=1)
    eps.append(dict(
        id="E7", question="Is winter the worst season for delays?",
        expectation="Winter will have more delays because of rain and storms; summer more because of holiday load.",
        observed=f"Delay minutes per flight: summer (Jun-Aug) {tot['Summer'] / s.flights['Summer']:.1f}, winter "
                 f"(Dec-Feb) {tot['Winter'] / s.flights['Winter']:.1f}, fall {tot['Fall'] / s.flights['Fall']:.1f}. "
                 f"Arriving 15+ min late: summer {p(s.arr15['Summer'] / s.arr_n['Summer'])}, winter "
                 f"{p(s.arr15['Winter'] / s.arr_n['Winter'])}. Extreme-weather share of delay minutes: winter "
                 f"{p(s.c_weather['Winter'] / tot['Winter'])}, summer {p(s.c_weather['Summer'] / tot['Summer'])}.",
        interpretation="Summer is worse overall; winter has a larger extreme-weather share. Partly confirmed.",
        alternatives="Summer thunderstorms are recorded mostly as NAS (normal weather), not as extreme weather.",
        uncertainty="One year of data; December 2024 and January-February 2024 are grouped as one winter.",
        state={"view": "causes", "c_by": "season", "c_norm": "per_flight"}))

    w = wx.groupby("condition")[["flights", "cancelled", "dep_n", "dep15"]].sum()
    eps.append(dict(
        id="E8", question="Does bad weather at the departure airport delay flights?",
        expectation="Storms and rain will increase delays.",
        observed=f"Thunderstorm hours: {p(w.dep15['Thunderstorm'] / w.dep_n['Thunderstorm'])} late, "
                 f"{p(w.cancelled['Thunderstorm'] / w.flights['Thunderstorm'])} cancelled (n = {int(w.flights['Thunderstorm']):,}); "
                 f"clear: {p(w.dep15['Clear'] / w.dep_n['Clear'])} late, {p(w.cancelled['Clear'] / w.flights['Clear'])} cancelled "
                 f"(n = {int(w.flights['Clear']):,}).",
        interpretation="Severe weather multiplies risk but is rare, so it explains a small share of annual delay.",
        alternatives="Weather elsewhere in the network (destination, previous airport) is not captured.",
        uncertainty="Weather matched for 10 airports only, by departure hour.",
        state={"view": "causes", "wx_y": "late"}))

    rt = r("routes")
    q = rt[(rt.origin == "ATL") & (rt.dest == "LGA") & rt.month.between(5, 8)].groupby("carrier")[["arr_n", "arr15", "flights"]].sum()
    q["r"] = q.arr15 / q.arr_n
    eps.append(dict(
        id="E9", question="Which airline is most reliable from Atlanta to New York LaGuardia in May-August?",
        expectation="User-observation task 1 (replaces the Rome-Budapest question, which the US data cannot answer).",
        observed="Arriving 15+ min late, May-Aug 2024: " + "; ".join(f"{AIRLINE.get(k, k)} {p(v.r)} (n = {int(v.flights):,})"
                                                                     for k, v in q.sort_values("r").iterrows()) + ".",
        interpretation="Answerable in seconds with the route planner and the month filter.",
        alternatives="Few airlines fly a given route; differences reflect schedules as well as airlines.",
        uncertainty="Route-level n can be small for minor carriers.",
        state={"view": "airports", "m": "5-8", "r_o": "ATL", "r_d": "LGA", "r_m": "arr_ge15"}))

    (ROOT / "data" / "episodes.json").write_text(json.dumps(eps, indent=2, ensure_ascii=False), encoding="utf-8")
    for e in eps:
        print(e["id"], "|", e["observed"])


if __name__ == "__main__":
    main()
