"""
US Flight Delays 2024 - interactive visual analytics dashboard.

Data: all 7,079,061 US domestic flights of 2024 (Bureau of Transportation Statistics, incl. aircraft
tail numbers) + hourly airport weather (ASOS) at the 10 busiest airports.
Run:  streamlit run app.py
"""
import inspect
import time
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

AGG = Path(__file__).parent / "data" / "agg"
st.set_page_config(page_title="US Flight Delays 2024", page_icon="✈️", layout="wide")

# ------------------------------------------------------------------ colour-blind-safe palette (Okabe-Ito)
BLUE, ORANGE, GREEN, VERMILLION, SKY, PINK = "#0072B2", "#E69F00", "#009E73", "#D55E00", "#56B4E9", "#CC79A7"
OI = [BLUE, ORANGE, GREEN, VERMILLION, SKY, PINK]
GREY, LIGHT, INK, INK2, GRID = "#AAAAAA", "#E4E8EE", "#1a1a1a", "#5f6b7a", "#ececec"
SEQ = "Cividis"
DIV = [[0, BLUE], [0.5, "#f4f4f4"], [1, VERMILLION]]
CAUSES = {"c_late_aircraft": ("Plane arrived late from its previous flight", BLUE),
          "c_carrier": ("Airline (crew, maintenance, boarding)", ORANGE),
          "c_nas": ("Air-traffic system & normal weather", GREEN),
          "c_weather": ("Extreme weather", SKY),
          "c_security": ("Security", PINK)}
NAMES = {"AA": "American", "AS": "Alaska", "B6": "JetBlue", "DL": "Delta", "F9": "Frontier",
         "G4": "Allegiant", "HA": "Hawaiian", "MQ": "Envoy", "NK": "Spirit", "OH": "PSA",
         "OO": "SkyWest", "UA": "United", "WN": "Southwest", "YX": "Republic", "9E": "Endeavor"}
DOW = {1: "Monday", 2: "Tuesday", 3: "Wednesday", 4: "Thursday", 5: "Friday", 6: "Saturday", 7: "Sunday"}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
SEASON = {12: "Winter", 1: "Winter", 2: "Winter", 3: "Spring", 4: "Spring", 5: "Spring",
          6: "Summer", 7: "Summer", 8: "Summer", 9: "Fall", 10: "Fall", 11: "Fall"}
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
LAYOUT = dict(template="plotly_white", font=dict(family="Inter, Arial, sans-serif", size=13, color=INK),
              margin=dict(l=55, r=25, t=50, b=50), hoverlabel=dict(font_size=13), title_font=dict(size=16))

st.markdown("""<style>
[data-testid="stMetricValue"] {font-size: 1.7rem;}
.q {font-size: 1.35rem; font-weight: 650; margin: 6px 0 2px 0;}
.hint {color:#5f6b7a; font-size: 0.86rem; margin: 0 0 6px 0;}
</style>""", unsafe_allow_html=True)


def _wide(fn):
    """Newer Streamlit uses width='stretch', older uses use_container_width=True."""
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        params = {}
    if "width" in params and "use_container_width" not in params:
        return {"width": "stretch"}
    return {"use_container_width": True}


def style(fig, **kw):
    fig.update_layout(**LAYOUT)
    fig.update_layout(**kw)
    fig.update_xaxes(gridcolor=GRID, zeroline=False)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    return fig


def show(fig, key=None, select=False):
    """Draw a chart. With select=True, return the points the user clicked (empty list if none)."""
    if select:
        try:
            ev = st.plotly_chart(fig, key=key, on_select="rerun", selection_mode=("points",), **_wide(st.plotly_chart))
            sel = ev.get("selection", {}) if hasattr(ev, "get") else getattr(ev, "selection", {})
            pts = sel.get("points", []) if hasattr(sel, "get") else getattr(sel, "points", [])
            return list(pts or [])
        except Exception as e:  # noqa: BLE001
            st.session_state["sel_err"] = f"{type(e).__name__}: {e}"
    st.plotly_chart(fig, key=key, **_wide(st.plotly_chart))
    return []


def question(text, hint=None):
    st.markdown(f"<div class='q'>{text}</div>", unsafe_allow_html=True)
    if hint:
        st.markdown(f"<div class='hint'>{hint}</div>", unsafe_allow_html=True)


def pct(v, d=0):
    return "–" if v is None or pd.isna(v) else f"{v * 100:.{d}f}%"


# ------------------------------------------------------------------ data
@st.cache_data(show_spinner="Loading 7 million flights (pre-aggregated)...")
def load():
    r = lambda n: pd.read_csv(AGG / f"{n}.csv.gz", dtype={"tail": str})
    d = {n: r(n) for n in ["cube", "routes", "daily", "legs", "propagation", "first_vs_rest", "weather",
                           "aircraft_days"]}
    for v in d.values():
        if "carrier" in v:
            v["carrier"] = v["carrier"].astype(str)
    d["daily"]["date"] = pd.to_datetime(d["daily"]["date"])
    d["daily"]["month"] = d["daily"]["date"].dt.month
    d["daily"]["dow"] = d["daily"]["date"].dt.dayofweek + 1
    d["quality"] = pd.read_csv(AGG / "quality.csv", index_col=0)["value"]
    return d


D = load()
CUBE = D["cube"]
ALL_CAR = sorted(CUBE["carrier"].unique(), key=lambda c: NAMES.get(c, c))
AIRPORTS = CUBE[CUBE.origin40 != "Other"].groupby("origin40").flights.sum().sort_values(ascending=False).index.tolist()
SUMS = ["flights", "cancelled", "dep_n", "dep_sum", "dep15", "arr_n", "arr_sum", "arr15", "arr30", "arr60", "arr120",
        "arr180", "rec_n", "rec_sum"] + list(CAUSES)

with st.sidebar:
    st.header("Filters")
    car = st.multiselect("Airlines", ALL_CAR, default=ALL_CAR, format_func=lambda c: f"{NAMES.get(c, c)} ({c})")
    ap = st.selectbox("Departure airport", ["All airports"] + AIRPORTS + ["Other (smaller airports)"])
    mo = st.select_slider("Months", options=list(range(1, 13)), value=(1, 12), format_func=lambda m: MONTHS[m - 1])
    dows = st.multiselect("Days of the week", list(DOW), default=list(DOW), format_func=lambda d: DOW[d])
    hrs = st.slider("Scheduled departure hour", 0, 23, (0, 23), format="%d:00")
    st.divider()
    st.caption("Source: U.S. DOT Bureau of Transportation Statistics, Jan–Dec 2024 · weather: ASOS / Iowa Environmental Mesonet")

if not car or not dows:
    st.warning("Select at least one airline and one day of the week.")
    st.stop()
AP = None if ap == "All airports" else ("Other" if ap.startswith("Other") else ap)


def F(df, airport=True, hour=True, month=True, dow=True):
    m = np.ones(len(df), dtype=bool)
    if "carrier" in df:
        m &= df["carrier"].isin(car).to_numpy()
    if month and "month" in df:
        m &= df["month"].between(*mo).to_numpy()
    if dow and "dow" in df:
        m &= df["dow"].isin(dows).to_numpy()
    if airport and AP and "origin40" in df:
        m &= (df["origin40"] == AP).to_numpy()
    if hour and "dep_hour" in df:
        m &= df["dep_hour"].between(*hrs).to_numpy()
    return df[m]


def rates(g):
    g = g.copy()
    z = lambda s: s.replace(0, np.nan)
    g["late"] = g["dep15"] / z(g["dep_n"])
    for t in (15, 30, 60, 120, 180):
        g[f"arr_ge{t}"] = g[f"arr{t}"] / z(g["arr_n"])
    g["cancel"] = g["cancelled"] / z(g["flights"])
    g["avg_dep"] = g["dep_sum"] / z(g["dep_n"])
    g["avg_arr"] = g["arr_sum"] / z(g["arr_n"])
    g["recovery"] = g["rec_sum"] / z(g["rec_n"])
    return g


cube = F(CUBE)
TOT = rates(cube[SUMS].sum().to_frame().T).iloc[0]

st.title("US flight delays 2024")
k = st.columns(4)
k[0].metric("Flights (filtered)", f"{int(TOT.flights):,}")
k[1].metric("Departed 15+ min late", pct(TOT.late, 1))
k[2].metric("Cancelled", pct(TOT.cancel, 2))
k[3].metric("Average departure delay", f"{TOT.avg_dep:.1f} min")

tabs = st.tabs(["❄️ Snowball effect", "🏆 Airline reliability", "🕐 When to fly", "🔍 Causes", "🗺️ Airports & routes",
                "📅 Unusual days", "ℹ️ Data"])

# ======================================================================= SNOWBALL
with tabs[0]:
    question("Does one late flight make the same airplane's next flights late too?",
             "Every airplane flies several flights a day. Each point is the n-th flight of the same airplane that day.")
    c1, c2 = st.columns(2)
    s_metric = c1.radio("Measure", ["% departing 15+ min late", "Average departure delay (min)"], horizontal=True)
    s_split = c2.radio("Lines", ["All flights", "By how late the plane's first flight was", "By airline"], horizontal=True)
    series = []
    if s_split == "All flights":
        g = F(D["legs"]).groupby("leg_c")[["n", "dep15", "dep_sum"]].sum()
        series.append(("All flights", g, INK))
    elif s_split.startswith("By how"):
        fo = ["On time / early", "1-14 min late", "15-59 min late", "1-3 hours late", "3+ hours late"]
        cols = [BLUE, SKY, ORANGE, VERMILLION, PINK]
        fr = F(D["first_vs_rest"])
        for b, col in zip(fo, cols):
            g = fr[fr.first_bin == b].groupby("leg_c")[["n", "dep15", "dep_sum"]].sum()
            if g.n.sum() > 0:
                series.append((f"First flight {b}", g, col))
    else:
        lgc = F(D["legs"])
        top = lgc.groupby("carrier").n.sum().sort_values(ascending=False).index[:6]
        for c, col in zip(top, OI):
            g = lgc[lgc.carrier == c].groupby("leg_c")[["n", "dep15", "dep_sum"]].sum()
            series.append((NAMES.get(c, c), g, col))
        if len(car) > 6:
            st.caption("Showing the 6 largest of the selected airlines.")
    for _, g, _c in series:
        g["y"] = g.dep15 / g.n.replace(0, np.nan) * 100 if s_metric.startswith("%") else g.dep_sum / g.n.replace(0, np.nan)
    ys = [g.y.max() for _, g, _c in series if len(g)]
    ytop = (max(ys) * 1.15) if ys and not pd.isna(max(ys)) else 100
    ylo = min([0] + [g.y.min() for _, g, _c in series if len(g)])

    def snow_fig(upto):
        fig = go.Figure()
        for name, g, col in series:
            s = g[g.index <= upto]
            if not len(s):
                continue
            fig.add_trace(go.Scatter(x=s.index, y=s.y, mode="lines+markers", name=name, line=dict(color=col, width=3),
                                     marker=dict(size=9, color=col, line=dict(color="white", width=1.5)),
                                     customdata=s.n, hovertemplate=name + "<br>flight %{x}: %{y:.1f}"
                                     + ("%" if s_metric.startswith("%") else " min") + "<br>%{customdata:,.0f} flights<extra></extra>"))
            last = s.iloc[-1]
            fig.add_trace(go.Scatter(x=[s.index[-1]], y=[last.y], mode="markers", showlegend=False, hoverinfo="skip",
                                     marker=dict(size=22, color="rgba(0,0,0,0)", line=dict(color=col, width=3))))
        style(fig, height=470, hovermode="closest", legend=dict(orientation="h", y=-0.2),
              xaxis=dict(range=[0.6, 8.4], dtick=1, title="n-th flight of the same airplane that day (8 = 8 or more)"),
              yaxis=dict(range=[ylo * 1.1 if ylo < 0 else 0, ytop], title=s_metric,
                         ticksuffix="%" if s_metric.startswith("%") else ""))
        return fig

    p1, p2 = st.columns([1, 6])
    play = p1.button("▶ Play", **_wide(st.button))
    upto = p2.slider("Show flights up to #", 1, 8, 8, key="snow_upto", label_visibility="collapsed")
    ph = st.empty()
    if play:
        for i in range(1, 9):
            ph.plotly_chart(snow_fig(i), **_wide(st.plotly_chart))
            time.sleep(0.5)
    else:
        ph.plotly_chart(snow_fig(upto), **_wide(st.plotly_chart))

    st.divider()
    question("How much of a late arrival is passed on to the plane's next departure?",
             "Rows: how late the plane landed. Columns: scheduled time on the ground before its next flight.")
    m2 = st.radio("Colour shows", ["% of next flights departing 15+ min late", "Minutes of delay absorbed on the ground"],
                  horizontal=True)
    pr = F(D["propagation"])
    order = ["On time / early", "1-14", "15-29", "30-59", "60-119", "120-239", "240+"]
    bo = ["<30", "30-44", "45-59", "60-89", "90-119", "120-179", "180+"]
    hm = pr.groupby(["prev_bin", "buffer_bin"])[["n", "dep15", "absorbed_sum"]].sum().reset_index()
    hm["v"] = hm.dep15 / hm.n.replace(0, np.nan) * 100 if m2.startswith("%") else hm.absorbed_sum / hm.n.replace(0, np.nan)
    z = hm.pivot(index="prev_bin", columns="buffer_bin", values="v").reindex(index=order, columns=bo)
    nn = hm.pivot(index="prev_bin", columns="buffer_bin", values="n").reindex(index=order, columns=bo)
    unit = "%" if m2.startswith("%") else " min"
    txt = [[("" if pd.isna(v) else f"{v:.0f}{unit}") for v in row] for row in z.values]
    fig = go.Figure(go.Heatmap(z=z.values, x=bo, y=[f"{o} min" if o[0].isdigit() else o for o in order],
                               colorscale=SEQ, reversescale=not m2.startswith("%"), xgap=2, ygap=2,
                               zmin=0 if m2.startswith("%") else None, zmax=100 if m2.startswith("%") else None,
                               text=txt, texttemplate="%{text}", customdata=nn.values,
                               hovertemplate="landed %{y} late · %{x} min on the ground<br>%{z:.1f}" + unit
                                             + "<br>%{customdata:,.0f} cases<extra></extra>",
                               colorbar=dict(title=unit.strip() or "%")))
    style(fig, height=430, xaxis=dict(title="Scheduled time on the ground before the next departure (min)", type="category",
                                      showgrid=False),
          yaxis=dict(title="Previous landing", type="category", showgrid=False, autorange="reversed"))
    show(fig, key="prop_hm")

    st.divider()
    question("One airplane, one day: schedule vs. reality",
             "Pale bars = timetable. Solid bars = what happened. Hover a bar for details.")
    ex = D["aircraft_days"]
    ex = ex[ex["carrier"].isin(car)]
    first_dep = ex.groupby(["tail", "date"])["dep_delay"].transform("first")
    g1, g2, g3 = st.columns([2, 4, 1])
    kind = g1.radio("Day type", ["Late first flight", "On-time first flight"])
    pool = ex[(first_dep >= 45) if kind.startswith("Late") else (first_dep < 45)][["tail", "date", "carrier"]].drop_duplicates()
    pool = pool.reset_index(drop=True)
    if len(pool):
        labels = [f"{pool.at[i, 'date']} · {NAMES.get(pool.at[i, 'carrier'], pool.at[i, 'carrier'])} · {pool.at[i, 'tail']}"
                  for i in range(len(pool))]
        if g3.button("🎲 Random", **_wide(st.button)):
            st.session_state["plane"] = int(np.random.randint(len(pool)))
        idx = min(int(st.session_state.get("plane", 0)), len(pool) - 1)
        sel = g2.selectbox("Date · airline · aircraft", range(len(pool)), index=idx, format_func=lambda i: labels[i])
        t_sel, d_sel = pool.at[sel, "tail"], pool.at[sel, "date"]
        day = ex[(ex["tail"] == t_sel) & (ex["date"] == d_sel)].sort_values("leg")
        fig = go.Figure()
        shown = set()
        for _, r in day.iterrows():
            yl = f"{int(r['leg'])}. {r['origin']} → {r['dest']}"
            dur = (r["crs_arr_min"] - r["crs_dep_min"]) % 1440
            fig.add_trace(go.Bar(y=[yl], x=[dur], base=[r["crs_dep_min"]], orientation="h", width=0.7,
                                 marker=dict(color="rgba(0,114,178,0.15)", line=dict(color=BLUE, width=1)),
                                 name="Scheduled", legendgroup="s", showlegend="s" not in shown,
                                 hovertemplate=f"{yl}<br>scheduled departure {int(r['crs_dep_min'] // 60):02d}:"
                                               f"{int(r['crs_dep_min'] % 60):02d}<extra></extra>"))
            shown.add("s")
            if r["cancelled"] == 1 or pd.isna(r["dep_delay"]):
                continue
            arr = r["arr_delay"] if not pd.isna(r["arr_delay"]) else r["dep_delay"]
            a0 = r["crs_dep_min"] + r["dep_delay"]
            a1 = r["crs_arr_min"] + arr
            late = r["dep_delay"] >= 15
            grp = "late" if late else "ok"
            fig.add_trace(go.Bar(y=[yl], x=[(a1 - a0) % 1440], base=[a0], orientation="h", width=0.35,
                                 marker=dict(color=VERMILLION if late else GREEN),
                                 name="Actual: left 15+ min late" if late else "Actual: on time",
                                 legendgroup=grp, showlegend=grp not in shown,
                                 hovertemplate=f"{yl}<br>left {r['dep_delay']:.0f} min late · landed {arr:.0f} min late"
                                               f"<br>delay due to late incoming plane: "
                                               f"{0 if pd.isna(r['c_late_aircraft']) else r['c_late_aircraft']:.0f} min<extra></extra>"))
            shown.add(grp)
        lo = int(max(0, (day["crs_dep_min"].min() - 60) // 60 * 60))
        hi = int(min(1560, (day["crs_arr_min"].max() + day["arr_delay"].fillna(0).max() + 90) // 60 * 60 + 60))
        ticks = list(range(lo, hi + 1, 120))
        style(fig, height=140 + 52 * len(day), barmode="overlay", legend=dict(orientation="h", y=1.12),
              xaxis=dict(range=[lo, hi], tickvals=ticks, ticktext=[f"{(v // 60) % 24:02d}:00" for v in ticks],
                         title="Local time"),
              yaxis=dict(autorange="reversed", type="category"))
        show(fig, key="gantt")

# ======================================================================= RELIABILITY
with tabs[1]:
    question("Which airline is reliable, and does the answer depend on how you measure it?",
             "Each bubble is an airline (size = number of flights). Click a bubble to highlight it in both charts.")
    cr = rates(cube.groupby("carrier")[SUMS].sum())
    cr = cr[cr.flights >= 200]
    if len(cr) == 0:
        st.info("Not enough flights for this selection.")
    else:
        XOPT = {"Average arrival delay (min)": ("avg_arr", 1), "Cancelled (%)": ("cancel", 100),
                "Minutes made up in the air": ("recovery", 1), "Flights operated": ("flights", 1)}
        COPT = {"Cancelled (%)": ("cancel", 100), "Average arrival delay (min)": ("avg_arr", 1), "One colour": (None, 1)}
        a1, a2, a3 = st.columns([3, 3, 2])
        xsel = a1.selectbox("Horizontal axis", list(XOPT))
        thr = a2.select_slider("Vertical axis: % of flights arriving at least … minutes late", [15, 30, 60, 120, 180], value=15)
        csel = a3.selectbox("Colour", list(COPT))
        xcol, xm = XOPT[xsel]
        ccol, cm = COPT[csel]
        ycol = f"arr_ge{thr}"
        hl = st.session_state.get("hl_car")
        fig = go.Figure(go.Scatter(
            x=cr[xcol] * xm, y=cr[ycol] * 100, mode="markers+text", text=[NAMES.get(c, c) for c in cr.index],
            textposition="top center", textfont=dict(color=INK),
            marker=dict(size=14 + 46 * np.sqrt(cr.flights / cr.flights.max()),
                        color=(cr[ccol] * cm) if ccol else BLUE, colorscale=SEQ if ccol else None,
                        showscale=bool(ccol), colorbar=dict(title=csel) if ccol else None,
                        line=dict(color=[VERMILLION if c == hl else "white" for c in cr.index],
                                  width=[4 if c == hl else 1.5 for c in cr.index]), opacity=0.9),
            customdata=np.c_[cr.index, cr.flights, cr.avg_arr, cr.cancel * 100, cr.arr_ge15 * 100],
            hovertemplate="<b>%{text}</b><br>%{customdata[1]:,.0f} flights<br>arrived " + str(thr)
                          + "+ min late: %{y:.1f}%<br>arrived 15+ min late: %{customdata[4]:.1f}%"
                          "<br>average arrival delay: %{customdata[2]:.1f} min<br>cancelled: %{customdata[3]:.2f}%<extra></extra>"))
        fig.add_hline(y=TOT[ycol] * 100, line=dict(color=GREY, dash="dot"), annotation_text="all selected airlines",
                      annotation_position="bottom right", annotation_font_color=INK2)
        fig.add_vline(x=TOT[xcol] * xm, line=dict(color=GREY, dash="dot"))
        style(fig, height=540, xaxis=dict(title=xsel), yaxis=dict(title=f"Arrived {thr}+ minutes late (%)", ticksuffix="%"))
        pts = show(fig, key="rel", select=True)
        if pts and pts[0].get("customdata"):
            st.session_state["hl_car"] = pts[0]["customdata"][0]
            hl = st.session_state["hl_car"]

        st.divider()
        question("Same airlines, two rankings", "1 = best. Pick two measures to compare.")
        MET = {"Average arrival delay": ("avg_arr", True), "% arriving 15+ min late": ("arr_ge15", True),
               "% arriving 60+ min late": ("arr_ge60", True), "% arriving 180+ min late": ("arr_ge180", True),
               "% cancelled": ("cancel", True), "Minutes made up in the air": ("recovery", False)}
        b1, b2 = st.columns(2)
        lm = b1.selectbox("Left ranking", list(MET), index=0)
        rm = b2.selectbox("Right ranking", list(MET), index=1)
        rl = cr[MET[lm][0]].rank(ascending=MET[lm][1], method="first").astype(int)
        rr = cr[MET[rm][0]].rank(ascending=MET[rm][1], method="first").astype(int)
        fig = go.Figure()
        for c in cr.index:
            moved = abs(rl[c] - rr[c]) >= 3
            col = VERMILLION if c == hl else (ORANGE if moved else "#c5ced8")
            w = 5 if c == hl else (3.5 if moved else 2)
            fig.add_trace(go.Scatter(x=[lm, rm], y=[rl[c], rr[c]], mode="lines+markers+text",
                                     text=[f"{NAMES.get(c, c)}  ", f"  {NAMES.get(c, c)}"],
                                     textposition=["middle left", "middle right"], line=dict(color=col, width=w),
                                     marker=dict(size=11, color=col), showlegend=False,
                                     textfont=dict(color=INK if (moved or c == hl) else INK2),
                                     hovertemplate=f"{NAMES.get(c, c)}: #{rl[c]} → #{rr[c]}<extra></extra>"))
        style(fig, height=560, margin=dict(l=40, r=40, t=30, b=40),
              yaxis=dict(range=[len(cr) + 0.6, 0.4], dtick=1, title="Rank", showgrid=False),
              xaxis=dict(showgrid=False, type="category", range=[-0.75, 1.75], side="top"))
        show(fig, key="slope")

# ======================================================================= WHEN
with tabs[2]:
    question("When is the risk of a delay highest?",
             "Darker = better, brighter = worse. Click a cell to see its numbers.")
    w1, w2 = st.columns(2)
    rows_by = w1.radio("Rows", ["Day of week", "Month", "Airline", "Airport (top 20)"], horizontal=True)
    wm = w2.radio("Measure", ["% departing 15+ min late", "% cancelled", "Average departure delay (min)"], horizontal=True)
    mk, mul = {"% departing 15+ min late": ("late", 100), "% cancelled": ("cancel", 100),
               "Average departure delay (min)": ("avg_dep", 1)}[wm]
    rk = {"Day of week": "dow", "Month": "month", "Airline": "carrier", "Airport (top 20)": "origin40"}[rows_by]
    base = cube if rk != "origin40" else cube[cube.origin40.isin(AIRPORTS[:20])]
    hm = rates(base.groupby([rk, "dep_hour"])[SUMS].sum()).reset_index()
    hm = hm[hm.flights >= 30]
    if len(hm):
        if rk == "dow":
            ridx = [d for d in DOW if d in hm[rk].unique()]
            rlab = [DOW[d] for d in ridx]
        elif rk == "month":
            ridx = sorted(hm[rk].unique())
            rlab = [MONTHS[m - 1] for m in ridx]
        else:
            ridx = rates(base.groupby(rk)[SUMS].sum()).sort_values(mk).index.tolist()
            ridx = [r for r in ridx if r in hm[rk].unique()]
            rlab = [NAMES.get(r, r) for r in ridx] if rk == "carrier" else ridx
        zz = hm.pivot(index=rk, columns="dep_hour", values=mk).reindex(index=ridx)
        nz = hm.pivot(index=rk, columns="dep_hour", values="flights").reindex(index=ridx, columns=zz.columns)
        xlab = [f"{h:02d}:00" for h in zz.columns]
        fig = go.Figure(go.Heatmap(z=zz.values * mul, x=xlab, y=rlab, colorscale=SEQ, xgap=1.5, ygap=1.5, hoverinfo="skip",
                                   colorbar=dict(title=wm.split(" (")[0].replace("% ", "%<br>"))))
        gx, gy = np.meshgrid(range(len(xlab)), range(len(rlab)))
        fig.add_trace(go.Scatter(x=[xlab[i] for i in gx.ravel()], y=[rlab[j] for j in gy.ravel()], mode="markers",
                                 marker=dict(size=22, symbol="square", color="rgba(0,0,0,0)"), showlegend=False,
                                 customdata=np.c_[(zz.values * mul).ravel(), nz.values.ravel()],
                                 hovertemplate="%{y} · %{x}<br>" + wm + ": %{customdata[0]:.1f}"
                                               "<br>%{customdata[1]:,.0f} flights<extra></extra>"))
        style(fig, height=max(380, 26 * len(ridx) + 120), xaxis=dict(title="Scheduled departure hour", showgrid=False),
              yaxis=dict(showgrid=False, autorange="reversed", type="category"))
        pts = show(fig, key="when", select=True)
        if pts:
            p = pts[0]
            try:
                ri = rlab.index(p["y"])
                hsel = int(str(p["x"])[:2])
                cell = rates(base[(base[rk] == ridx[ri]) & (base.dep_hour == hsel)][SUMS].sum().to_frame().T).iloc[0]
                m = st.columns(5)
                m[0].metric("Selected", f"{p['y']} · {hsel:02d}:00")
                m[1].metric("Flights", f"{int(cell.flights):,}")
                m[2].metric("Departed 15+ min late", pct(cell.late, 1), f"{(cell.late - TOT.late) * 100:+.1f} pts vs all",
                            delta_color="inverse")
                m[3].metric("Cancelled", pct(cell.cancel, 2), f"{(cell.cancel - TOT.cancel) * 100:+.2f} pts",
                            delta_color="inverse")
                slot = rates(base[(base[rk] == ridx[ri]) & (base.dep_hour == hsel)].groupby("carrier")[SUMS].sum())
                slot = slot[slot.flights >= 30]
                if len(slot) >= 2 and rk != "carrier":
                    m[4].metric("Best airline in this cell", NAMES.get(slot.late.idxmin(), ""), pct(slot.late.min(), 1),
                                delta_color="off")
            except (ValueError, KeyError, IndexError):
                pass

# ======================================================================= CAUSES
with tabs[3]:
    question("What are delays made of?",
             "Each bar splits the delay minutes of late flights by the official cause. Click legend items to hide a cause.")
    x1, x2 = st.columns(2)
    by = x1.radio("Split by", ["Hour of day", "Month", "Season", "Day of week", "Airline", "Airport (top 20)"], horizontal=True)
    norm = x2.radio("Bar height", ["% of delay minutes", "Delay minutes per flight", "Total delay (hours)"], horizontal=True)
    cdf = cube.copy()
    cdf["season"] = cdf.month.map(SEASON)
    key = {"Hour of day": "dep_hour", "Month": "month", "Season": "season", "Day of week": "dow", "Airline": "carrier",
           "Airport (top 20)": "origin40"}[by]
    if key == "origin40":
        cdf = cdf[cdf.origin40.isin(AIRPORTS[:20])]
    g = cdf.groupby(key)[list(CAUSES) + ["flights"]].sum()
    g = g[g.flights >= 100]
    if key == "season":
        g = g.reindex([s for s in ["Winter", "Spring", "Summer", "Fall"] if s in g.index])
    if key in ("carrier", "origin40"):
        g = g.loc[(g[list(CAUSES)].sum(axis=1) / g.flights).sort_values().index]
    lab = {"dep_hour": lambda i: f"{int(i):02d}:00", "month": lambda i: MONTHS[int(i) - 1], "season": str,
           "dow": lambda i: DOW[int(i)][:3], "carrier": lambda i: NAMES.get(i, i), "origin40": str}[key]
    xl = [lab(i) for i in g.index]
    tt = g[list(CAUSES)].sum(axis=1).replace(0, np.nan)
    fig = go.Figure()
    for c_, (nm, col) in CAUSES.items():
        if norm.startswith("%"):
            y, fmt = g[c_] / tt * 100, ": %{y:.1f}%"
        elif norm.startswith("Delay minutes"):
            y, fmt = g[c_] / g.flights, ": %{y:.1f} min per flight"
        else:
            y, fmt = g[c_] / 60, ": %{y:,.0f} hours"
        fig.add_trace(go.Bar(x=xl, y=y, name=nm, marker=dict(color=col, line=dict(color="white", width=0.8)),
                             hovertemplate="%{x} · " + nm + fmt + "<extra></extra>"))
    style(fig, barmode="stack", height=480, legend=dict(orientation="h", y=1.15, traceorder="normal"),
          yaxis=dict(title=norm, ticksuffix="%" if norm.startswith("%") else ""), xaxis=dict(type="category"))
    show(fig, key="causes")

    st.divider()
    question("Which choice changes your risk the most?",
             "For each factor: its best value (left dot) and its worst value (right dot). Hover the dots.")
    fm = st.radio("Risk measure", ["% departing 15+ min late", "% cancelled", "Average departure delay (min)"],
                  horizontal=True, key="fm")
    fk, fmul = {"% departing 15+ min late": ("late", 100), "% cancelled": ("cancel", 100),
                "Average departure delay (min)": ("avg_dep", 1)}[fm]
    rows = []
    for fname, col, fmt in [("Departure hour", "dep_hour", lambda v: f"{int(v):02d}:00"),
                            ("Month", "month", lambda v: MONTHS[int(v) - 1]),
                            ("Airline", "carrier", lambda v: NAMES.get(v, v)),
                            ("Day of week", "dow", lambda v: DOW[int(v)]),
                            ("Departure airport", "origin40", str)]:
        bb = cube[cube.origin40 != "Other"] if col == "origin40" else cube
        rr_ = rates(bb.groupby(col)[SUMS].sum())
        rr_ = rr_[rr_.flights >= max(300, rr_.flights.sum() * 0.005)]
        if len(rr_) >= 2:
            rows.append((fname, rr_[fk].min() * fmul, rr_[fk].max() * fmul, fmt(rr_[fk].idxmin()), fmt(rr_[fk].idxmax())))
    fx = pd.DataFrame(rows, columns=["f", "lo", "hi", "best", "worst"])
    if len(fx):
        fx = fx.assign(span=fx.hi - fx.lo).sort_values("span")
        fig = go.Figure()
        for r in fx.itertuples():
            fig.add_trace(go.Scatter(x=[r.lo, r.hi], y=[r.f, r.f], mode="lines", line=dict(color=LIGHT, width=10),
                                     hoverinfo="skip", showlegend=False))
        unit = "%" if fmul == 100 else " min"
        fig.add_trace(go.Scatter(x=fx.lo, y=fx.f, mode="markers+text", name="Best value", text=fx.best,
                                 textposition="bottom center", marker=dict(size=17, color=BLUE, line=dict(color="white", width=2)),
                                 hovertemplate="%{y}: best = %{text} (%{x:.1f}" + unit + ")<extra></extra>"))
        fig.add_trace(go.Scatter(x=fx.hi, y=fx.f, mode="markers+text", name="Worst value", text=fx.worst,
                                 textposition="bottom center", marker=dict(size=17, color=VERMILLION, line=dict(color="white", width=2)),
                                 hovertemplate="%{y}: worst = %{text} (%{x:.1f}" + unit + ")<extra></extra>"))
        style(fig, height=420, xaxis=dict(title=fm, ticksuffix="%" if fmul == 100 else ""),
              yaxis=dict(type="category"), legend=dict(orientation="h", y=1.12))
        show(fig, key="factors")

    st.divider()
    question("Does bad weather at the airport delay departures?",
             "10 busiest airports. Each bubble is a weather condition observed in the hour of departure (size = departures).")
    wy = st.radio("Vertical axis", ["% departing 15+ min late", "% cancelled", "Average departure delay (min)"],
                  horizontal=True, key="wy")
    wd = F(D["weather"], airport=False)
    if AP in set(wd.origin.unique()):
        wd = wd[wd.origin == AP]
    wc = wd.groupby("condition")[["flights", "cancelled", "dep_n", "dep15", "dep_sum"]].sum()
    if len(wc):
        wc["late"] = wc.dep15 / wc.dep_n.replace(0, np.nan) * 100
        wc["cancel"] = wc.cancelled / wc.flights * 100
        wc["avg"] = wc.dep_sum / wc.dep_n.replace(0, np.nan)
        wc["share"] = wc.flights / wc.flights.sum() * 100
        yk = {"% departing 15+ min late": "late", "% cancelled": "cancel", "Average departure delay (min)": "avg"}[wy]
        fig = go.Figure(go.Scatter(
            x=wc.share, y=wc[yk], mode="markers+text", text=wc.index, textposition="top center",
            marker=dict(size=16 + 50 * np.sqrt(wc.flights / wc.flights.max()), color=OI[:len(wc)],
                        line=dict(color="white", width=2), opacity=0.9),
            customdata=np.c_[wc.flights, wc.late, wc.cancel],
            hovertemplate="<b>%{text}</b><br>%{x:.2f}% of departures<br>%{customdata[0]:,.0f} departures"
                          "<br>15+ min late: %{customdata[1]:.1f}%<br>cancelled: %{customdata[2]:.2f}%<extra></extra>"))
        style(fig, height=470, showlegend=False,
              xaxis=dict(type="log", title="How often this weather occurs (% of departures, log scale)",
                         tickvals=[0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100],
                         ticktext=["0.1%", "0.2%", "0.5%", "1%", "2%", "5%", "10%", "20%", "50%", "100%"]),
              yaxis=dict(title=wy, ticksuffix="%" if yk != "avg" else "", rangemode="tozero"))
        show(fig, key="wx")

# ======================================================================= AIRPORTS & ROUTES
with tabs[4]:
    question("Where do delays start?", "40 busiest airports. Bubble size = flights, colour = selected measure. Hover for details; scroll to zoom.")
    am = st.radio("Colour shows", ["% departing 15+ min late", "% cancelled", "Average departure delay (min)"],
                  horizontal=True, key="am")
    ak, amul = {"% departing 15+ min late": ("late", 100), "% cancelled": ("cancel", 100),
                "Average departure delay (min)": ("avg_dep", 1)}[am]
    base = F(CUBE, airport=False)
    apd = rates(base[base.origin40.isin(list(COORDS))].groupby("origin40")[SUMS].sum())
    apd = apd[apd.flights >= 100]
    if len(apd):
        fig = go.Figure(go.Scattergeo(
            lat=[COORDS[a][0] for a in apd.index], lon=[COORDS[a][1] for a in apd.index], text=apd.index,
            mode="markers+text", textposition="top center", textfont=dict(size=10, color=INK),
            marker=dict(size=8 + 34 * np.sqrt(apd.flights / apd.flights.max()), color=apd[ak] * amul, colorscale=SEQ,
                        line=dict(color="white", width=1), opacity=0.9, colorbar=dict(title=am.split(" (")[0])),
            customdata=np.c_[apd.flights, apd.late * 100, apd.cancel * 100, apd.avg_dep],
            hovertemplate="<b>%{text}</b><br>%{customdata[0]:,.0f} flights<br>15+ min late: %{customdata[1]:.1f}%"
                          "<br>cancelled: %{customdata[2]:.2f}%<br>average delay: %{customdata[3]:.1f} min<extra></extra>"))
        fig.update_geos(scope="usa", showland=True, landcolor="#f3f4f6", showlakes=False, subunitcolor="#d7dbe0")
        fig.update_layout(height=520, margin=dict(l=0, r=0, t=10, b=0), font=dict(family="Inter, Arial, sans-serif"))
        show(fig, key="map")

    st.divider()
    question("Which airline should I take on my route?", "The 300 busiest routes in the US.")
    rt = F(D["routes"])
    org = rt.groupby("origin").flights.sum().sort_values(ascending=False).index.tolist()
    if org:
        r1, r2, r3 = st.columns([2, 2, 3])
        want = AP if AP in org else "ATL"
        o = r1.selectbox("From", org, index=org.index(want) if want in org else 0)
        dests = rt[rt.origin == o].groupby("dest").flights.sum().sort_values(ascending=False).index.tolist()
        dd_ = r2.selectbox("To", dests)
        rmet = r3.radio("Measure", ["% arriving 15+ min late", "% cancelled", "Average arrival delay (min)"], horizontal=True)
        rk_, rmul = {"% arriving 15+ min late": ("arr_ge15", 100), "% cancelled": ("cancel", 100),
                     "Average arrival delay (min)": ("avg_arr", 1)}[rmet]
        rd = rt[(rt.origin == o) & (rt.dest == dd_)]
        rr = rates(rd.groupby("carrier")[SUMS].sum())
        rr = rr[rr.flights >= 10].sort_values(rk_)
        allr = rates(rd[SUMS].sum().to_frame().T).iloc[0]
        if len(rr):
            fig = go.Figure(go.Bar(y=[NAMES.get(c, c) for c in rr.index], x=rr[rk_] * rmul, orientation="h",
                                   marker=dict(color=BLUE), text=[f"{v * rmul:.1f}{'%' if rmul == 100 else ' min'}" for v in rr[rk_]],
                                   textposition="outside", customdata=np.c_[rr.flights, rr.arr_ge15 * 100, rr.cancel * 100],
                                   hovertemplate="%{y}<br>%{customdata[0]:,.0f} flights<br>15+ min late: %{customdata[1]:.1f}%"
                                                 "<br>cancelled: %{customdata[2]:.2f}%<extra></extra>"))
            fig.add_vline(x=allr[rk_] * rmul, line=dict(color=GREY, dash="dot"), annotation_text="route average",
                          annotation_font_color=INK2)
            style(fig, height=max(240, 60 * len(rr) + 90), title=f"{o} → {dd_}",
                  xaxis=dict(title=rmet, ticksuffix="%" if rmul == 100 else "", rangemode="tozero"),
                  yaxis=dict(autorange="reversed"))
            show(fig, key="route")
        else:
            st.info("No flights on this route for the current filters.")

# ======================================================================= UNUSUAL DAYS
with tabs[5]:
    question("Which days of 2024 broke the system?",
             "Each square is one day (columns = weeks). Click a square to compare airlines on that day.")
    u1, u2 = st.columns(2)
    um = u1.radio("Colour shows", ["% cancelled", "% departing 15+ min late", "Unusual for this airline (std. deviations)"],
                  horizontal=True)
    who = u2.selectbox("Airlines", ["All selected airlines"] + car, format_func=lambda c: c if len(c) > 3 else NAMES.get(c, c))
    dl = D["daily"]
    dl = dl[dl.carrier.isin(car if who.startswith("All") else [who])]
    dl = dl.groupby("date")[["flights", "cancelled", "dep_n", "dep15"]].sum().reindex(pd.date_range("2024-01-01", "2024-12-31"))
    if um.startswith("Unusual"):
        r_ = dl.dep15 / dl.dep_n
        dl["v"] = (r_ - r_.mean()) / r_.std()
        cs, zmid, suf, cbt = DIV, 0, "", "std. dev."
    else:
        dl["v"] = (dl.cancelled / dl.flights if "cancel" in um else dl.dep15 / dl.dep_n) * 100
        cs, zmid, suf, cbt = SEQ, None, "%", um.split(" ")[1]
    wk = ((dl.index - pd.Timestamp("2023-12-31")).days // 7)
    dw = (dl.index.dayofweek + 1) % 7
    fig = go.Figure(go.Heatmap(x=wk, y=dw, z=dl.v, colorscale=cs, zmid=zmid, xgap=2, ygap=2, hoverinfo="skip",
                               colorbar=dict(title=cbt, ticksuffix=suf)))
    fig.add_trace(go.Scatter(x=wk, y=dw, mode="markers", marker=dict(size=14, symbol="square", color="rgba(0,0,0,0)"),
                             showlegend=False, customdata=np.c_[dl.index.strftime("%a %d %b %Y"), dl.v.round(1), dl.flights.fillna(0)],
                             hovertemplate="%{customdata[0]}<br>%{customdata[1]}" + suf + "<br>%{customdata[2]:,.0f} flights<extra></extra>"))
    mt = [((pd.Timestamp(2024, m, 1) - pd.Timestamp("2023-12-31")).days // 7) for m in range(1, 13)]
    style(fig, height=300, margin=dict(l=55, r=25, t=20, b=40),
          xaxis=dict(tickvals=mt, ticktext=MONTHS, showgrid=False),
          yaxis=dict(tickvals=list(range(7)), ticktext=["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
                     autorange="reversed", showgrid=False))
    pts = show(fig, key="cal", select=True)
    day = pd.Timestamp("2024-07-19")
    if pts:
        try:
            day = pd.Timestamp("2023-12-31") + pd.Timedelta(days=int(pts[0]["x"]) * 7 + int(pts[0]["y"]))
        except (KeyError, TypeError, ValueError):
            pass
    one = D["daily"][(D["daily"].date == day) & D["daily"].carrier.isin(car)].copy()
    if len(one):
        one["c"] = one.cancelled / one.flights * 100
        one["l"] = one.dep15 / one.dep_n.replace(0, np.nan) * 100
        one = one.sort_values("c")
        fig = go.Figure()
        fig.add_trace(go.Bar(y=[NAMES.get(c, c) for c in one.carrier], x=one.l, orientation="h", name="Departed 15+ min late",
                             marker=dict(color=BLUE), hovertemplate="%{y}: %{x:.1f}% late<extra></extra>"))
        fig.add_trace(go.Bar(y=[NAMES.get(c, c) for c in one.carrier], x=one.c, orientation="h", name="Cancelled",
                             marker=dict(color=VERMILLION), hovertemplate="%{y}: %{x:.1f}% cancelled<extra></extra>"))
        style(fig, height=max(340, 38 * len(one) + 140), barmode="group", title=f"{day:%A %d %B %Y}",
              xaxis=dict(ticksuffix="%", title="% of that airline's flights that day"),
              legend=dict(orientation="h", y=-0.12, yanchor="top"), margin=dict(l=90, r=25, t=50, b=90))
        show(fig, key="day")

# ======================================================================= DATA
with tabs[6]:
    q = D["quality"]
    st.markdown(f"""
**Sources.** U.S. DOT Bureau of Transportation Statistics, *Reporting Carrier On-Time Performance*, January–December 2024
(one row per scheduled domestic flight, with aircraft tail number and delay causes). Hourly ASOS weather observations for
ATL, DFW, ORD, DEN, CLT, LAX, PHX, LAS, MCO and LGA (Iowa Environmental Mesonet).

**Definitions.** *Late* = 15 minutes or more after the scheduled time (the US standard). *Delay causes* are reported by the
airline for flights that arrive 15+ minutes late. *n-th flight of the day* = order of the same tail number's flights on a date.
*Time on the ground* = scheduled departure minus the previous scheduled arrival of the same aircraft.

**Cleaning.** {int(q['rows']):,} flights · {int(q['cancelled']):,} cancelled (delays left empty, not 0) ·
{int(q['diverted']):,} diverted · {int(q['valid_turns']):,} valid aircraft turns (same airport, positive ground time) ·
{int(q['with_weather']):,} flights matched to departure-hour weather (local time).

**Scale.** The 7 million rows are reduced to additive tables of sums and counts (~8 MB). Every filter combination is
recomputed exactly. Code: `pipeline/build_data.py` → `pipeline/make_tables.py` → `app.py`.
""")
    st.caption(f"Streamlit {st.__version__} · selection: {st.session_state.get('sel_err', 'ok')}")
