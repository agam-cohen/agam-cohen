"""
US Flight Delays 2024 - interactive visual analytics dashboard (Streamlit).

Data: all 7,079,061 US domestic flights of 2024 (BTS, with aircraft tail numbers) + hourly ASOS weather at the
10 busiest airports, pre-aggregated by pipeline/make_tables.py into data/agg/.
Run:  streamlit run app.py
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import streamlit as st

T0 = time.perf_counter()
st.set_page_config(page_title="US Flight Delays 2024", page_icon="✈️", layout="wide")

# Streamlit Cloud keeps imported modules alive between git pushes; reload a dashboard module whose file changed
# since it was loaded, so a new app.py never runs against stale helpers (seen as an ImportError after a push).
import importlib, os, sys  # noqa: E401,E402
for _m in ("dashboard.theme", "dashboard.data", "dashboard.state", "dashboard.views"):
    _mod = sys.modules.get(_m)
    if _mod is not None and os.path.getmtime(_mod.__file__) > getattr(_mod, "_loaded_at", 0):
        importlib.reload(_mod)
        _mod._loaded_at = time.time()

from dashboard import state, views  # noqa: E402
from dashboard.data import DOW, MONTHS, NAMES, Slice, describe, load, rows_in_memory, stress_tables, total  # noqa: E402
from dashboard.state import Field  # noqa: E402
from dashboard.theme import CSS, fmt_n, pct, wide  # noqa: E402

st.markdown(CSS, unsafe_allow_html=True)
D = load()
REAL = D["cube"]
ALL_CAR = sorted(REAL["carrier"].unique(), key=lambda c: NAMES.get(c, c))
AIRPORTS = REAL[REAL.origin40 != "Other"].groupby("origin40").flights.sum().sort_values(ascending=False).index.tolist()
AP_OPTS = ["All airports"] + AIRPORTS + ["Other (smaller airports)"]
st.session_state["_airport_opts"] = AP_OPTS
VIEWS = {"snowball": "❄️ Snowball effect", "reliability": "🏆 Airline reliability", "when": "🕐 When to fly",
         "causes": "🔍 Causes", "airports": "🗺️ Airports & routes", "calendar": "📅 Unusual days",
         "compare": "⚖️ Compare A vs B"}
EPISODES = json.loads((Path(__file__).parent / "data" / "episodes.json").read_text(encoding="utf-8"))

sub = lambda opts: (lambda v: set(v) <= set(opts) and len(v) > 0)  # noqa: E731
one = lambda *opts: (lambda v: v in opts)  # noqa: E731
rng = lambda lo, hi: (lambda v: lo <= v[0] <= v[1] <= hi)  # noqa: E731
MEAS = tuple(views.MEASURES)
# Every field is validated: an edited or stale link falls back to the default instead of drifting or crashing.
state.register({
    "view": Field("str", "snowball", one(*VIEWS)),
    "car": Field("list_str", ALL_CAR, sub(ALL_CAR)), "ap": Field("str", "All airports", one(*AP_OPTS)),
    "m": Field("range", (1, 12), rng(1, 12)), "dow": Field("list_int", list(DOW), sub(list(DOW))),
    "h": Field("range", (0, 23), rng(0, 23)), "x10": Field("bool", False),
    "s_metric": Field("str", "late", one("late", "avg")), "s_split": Field("str", "all", one("all", "first", "airline")),
    "s_upto": Field("int", 8, lambda v: 1 <= v <= 8), "p_metric": Field("str", "late", one("late", "absorbed")),
    "g_kind": Field("str", "late", one("late", "ontime")), "plane": Field("str", ""),
    "rel_x": Field("str", "avg_arr", one(*views.XOPT)), "rel_thr": Field("int", 15, one(15, 30, 60, 120, 180)),
    "rel_c": Field("str", "cancel", one(*views.COPT)), "hl": Field("str", "", one("", *ALL_CAR)),
    "rk_l": Field("str", "avg_arr", one(*views.RANKS)), "rk_r": Field("str", "arr_ge15", one(*views.RANKS)),
    "w_rows": Field("str", "dow", one("dow", "month", "carrier", "origin40")), "w_m": Field("str", "late", one(*MEAS)),
    "w_cell": Field("str", ""),
    "c_by": Field("str", "dep_hour", one("dep_hour", "month", "season", "dow", "carrier", "origin40")),
    "c_norm": Field("str", "share", one("share", "per_flight", "hours")), "f_m": Field("str", "late", one(*MEAS)),
    "wx_y": Field("str", "late", one(*MEAS)), "map_m": Field("str", "late", one(*MEAS)),
    "r_o": Field("str", "ATL"), "r_d": Field("str", "LGA"), "r_m": Field("str", "arr_ge15", one("arr_ge15", "cancel", "avg_arr")),
    "cal_m": Field("str", "cancel", one("cancel", "late", "z")), "cal_who": Field("str", "all", one("all", *ALL_CAR)),
    "cal_day": Field("str", "2024-07-19", lambda v: "2024-01-01" <= v <= "2024-12-31" and len(v) == 10),
    "b_car": Field("list_str", ALL_CAR, sub(ALL_CAR)), "b_ap": Field("str", "All airports", one(*AP_OPTS)),
    "b_m": Field("range", (6, 8), rng(1, 12)), "b_dow": Field("list_int", list(DOW), sub(list(DOW))),
    "b_h": Field("range", (0, 23), rng(0, 23)),
    "ep": Field("str", ""),
})
state.init()

# ------------------------------------------------------------------ sidebar: filters, sharing, stress mode, episodes
with st.sidebar:
    st.header("Filters (slice A)")
    st.multiselect("Airlines", ALL_CAR, key="car", format_func=lambda c: f"{NAMES.get(c, c)} ({c})")
    st.selectbox("Departure airport", AP_OPTS, key="ap")
    state.range_widget(st.select_slider, "Months", "m", options=list(range(1, 13)), format_func=lambda m: MONTHS[m - 1])
    st.multiselect("Days of the week", list(DOW), key="dow", format_func=lambda d: DOW[d])
    state.range_widget(st.slider, "Scheduled departure hour", "h", min_value=0, max_value=23, format="%d:00")
    c1, c2 = st.columns(2)
    c1.button("↺ Reset view", on_click=state.reset, **wide(st.button))
    share = c2.popover("🔗 Copy link", **wide(st.popover)) if hasattr(st, "popover") else st.expander("🔗 Copy link")
    st.divider()
    st.toggle("10× stress test", key="x10",
              help="Every view reads 10 synthetic replicas of every aggregate table (rates unchanged, counts ×10). "
                   "Only the 500 example aircraft-days of the timeline stay 1×. See docs/benchmark-10x.md.")
    st.toggle("Analytical episodes", key="_show_ep", value=bool(st.session_state.get("ep")))
    perf = st.empty()
    st.caption("Source: U.S. DOT Bureau of Transportation Statistics, Jan–Dec 2024 · weather: ASOS / Iowa Environmental Mesonet")


def to_slice(car, ap, mo, dows, hrs) -> Slice:
    return Slice(list(car), None if ap == "All airports" else ("Other" if ap.startswith("Other") else ap),
                 tuple(mo), list(dows), tuple(hrs))


ss = st.session_state
if not ss.car or not ss.dow:
    st.warning("Select at least one airline and one day of the week.")
    st.stop()
A = to_slice(ss.car, ss.ap, ss.m, ss.dow, ss.h)
B = to_slice(ss.b_car, ss.b_ap, ss.b_m, ss.b_dow, ss.b_h)
DV = stress_tables(D) if ss.x10 else D   # the tables every view reads (10x replicas in stress mode)
CUBE = DV["cube"]
cube = A.apply(CUBE)
TOT = total(cube)

st.title("US flight delays 2024")
k = st.columns(4)
k[0].metric("Flights (filtered)", fmt_n(TOT.flights))
k[1].metric("Departed 15+ min late", pct(TOT.late, 1))
k[2].metric("Cancelled", pct(TOT.cancel, 2))
k[3].metric("Average departure delay", f"{TOT.avg_dep:.1f} min")
st.markdown(f"<div class='filters'><b>Active filters (slice A):</b> {describe(A, len(ALL_CAR))}"
            + (" · <b>10× stress test</b>" if ss.x10 else "") + "</div>", unsafe_allow_html=True)

# ------------------------------------------------------------------ episodes (toggleable annotation layer)
if ss.get("_show_ep"):
    ids = [""] + [e["id"] for e in EPISODES]
    if ss.ep not in ids:
        ss.ep = ""
    with st.container(border=True):
        st.selectbox("Analytical episode", ids, key="ep",
                     format_func=lambda i: "Choose an episode…" if not i else next(f"{e['id']} · {e['question']}"
                                                                                    for e in EPISODES if e["id"] == i))
        if ss.ep:
            e = next(e for e in EPISODES if e["id"] == ss.ep)
            st.button("▶ Reproduce this view", on_click=state.apply, args=({**e["state"], "ep": e["id"]},))
            st.markdown(f"**Expectation:** {e['expectation']}  \n**Observed:** {e['observed']}  \n"
                        f"**Interpretation:** {e['interpretation']}  \n**Alternative explanations:** {e['alternatives']}  \n"
                        f"**Uncertainty:** {e['uncertainty']}")

# ------------------------------------------------------------------ navigation (part of the URL state)
if ss.view not in VIEWS:
    ss.view = "snowball"
st.radio("View", list(VIEWS), key="view", format_func=VIEWS.get, horizontal=True, label_visibility="collapsed")
if ss.x10:
    st.info(f"10× stress test: every view reads 10 synthetic replicas of every aggregate table — "
            f"{fmt_n(rows_in_memory(DV))} rows instead of {fmt_n(rows_in_memory(D))} (hourly cube: {fmt_n(len(CUBE))}). "
            "Counts (n, flights) are ×10; rates and averages are unchanged by construction. Only the 500 example "
            "aircraft-days in the timeline stay 1×. Not tested here: 70.8 M raw flight rows (see docs/benchmark-10x.md).")

v = ss.view
if v == "snowball":
    views.snowball(DV, A)
elif v == "reliability":
    views.reliability(cube, TOT)
elif v == "when":
    views.when(cube, TOT, AIRPORTS)
elif v == "causes":
    views.causes(cube, DV, A, AIRPORTS)
elif v == "airports":
    views.airports(DV, A, CUBE)
elif v == "calendar":
    views.calendar(DV, A)
else:
    views.compare(DV, A, B, CUBE)

state.sync_url()
with share:
    st.caption("This link reopens exactly this view (filters, view, selections).")
    st.code(state.share_url(), language=None)
perf.caption(f"⏱ render {time.perf_counter() - T0:.2f} s (server, this run) · rows in memory {fmt_n(rows_in_memory(DV))}"
             f"{' (10× synthetic)' if ss.x10 else ''} · hourly-cube rows after filters {fmt_n(len(cube))} · "
             "aggregation: additive sums, re-aggregated per view")
