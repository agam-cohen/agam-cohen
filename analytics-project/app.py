"""
US Flight Delays 2024 - interactive visual analytics dashboard.

Data: all 7,079,061 US domestic flights of 2024 (Bureau of Transportation Statistics, incl. aircraft
tail numbers) + hourly airport weather (ASOS) at the 10 busiest airports.
Run:  streamlit run app.py
"""
import time
import inspect

# --- compatibility: newer Streamlit replaced use_container_width with width="stretch"
def _wide(fn):
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        params = {}
    if "width" in params and "use_container_width" not in params:
        return {"width": "stretch"}
    return {"use_container_width": True}

from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

AGG = Path(__file__).parent / "data" / "agg"
st.set_page_config(page_title="US Flight Delays 2024", page_icon="✈️", layout="wide")

# ------------------------------------------------------------------ style
BLUE = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
SEQ = [[i / (len(BLUE) - 1), c] for i, c in enumerate(BLUE)]
C1, C2, C3, C4, C5, RED, GREY = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#ec4647", "#b8c2cc"
INK, INK2, GRID = "#191919", "#666666", "#ececec"
CAUSES = {"c_late_aircraft": ("Late-arriving aircraft (snowball)", C1),
          "c_carrier": ("Airline's own problems", C2),
          "c_nas": ("Air-traffic system / normal weather", C3),
          "c_weather": ("Extreme weather", C4),
          "c_security": ("Security", C5)}
NAMES = {"AA": "American", "AS": "Alaska", "B6": "JetBlue", "DL": "Delta", "F9": "Frontier",
         "G4": "Allegiant", "HA": "Hawaiian", "MQ": "Envoy", "NK": "Spirit", "OH": "PSA",
         "OO": "SkyWest", "UA": "United", "WN": "Southwest", "YX": "Republic", "9E": "Endeavor"}
DOW = {1: "Mon", 2: "Tue", 3: "Wed", 4: "Thu", 5: "Fri", 6: "Sat", 7: "Sun"}
DOW_LONG = {1: "Monday", 2: "Tuesday", 3: "Wednesday", 4: "Thursday", 5: "Friday", 6: "Saturday", 7: "Sunday"}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
SEASON = {12: "Winter", 1: "Winter", 2: "Winter", 3: "Spring", 4: "Spring", 5: "Spring",
          6: "Summer", 7: "Summer", 8: "Summer", 9: "Fall", 10: "Fall", 11: "Fall"}
LAYOUT = dict(template="plotly_white", font=dict(family="Inter, Arial, sans-serif", size=13, color=INK),
              margin=dict(l=50, r=20, t=40, b=45), hoverlabel=dict(font_size=13))

st.markdown("""
<style>
[data-testid="stMetricValue"] {font-size: 1.8rem;}
.hero {background: linear-gradient(135deg,#0e3d7e,#257de0); color: white; padding: 18px 24px;
       border-radius: 14px; margin: 4px 0 14px 0;}
.hero h3 {color: white; margin: 0 0 6px 0;} .hero p {margin: 0; opacity: .95; font-size: 1.02rem;}
.note {background:#f3f8fe; border-left: 4px solid #257de0; padding: 10px 14px; border-radius: 8px;
       margin: 2px 0 16px 0; color:#191919; font-size: 0.97rem;}
.learn {background:#fff8ec; border-left: 4px solid #f2a600; padding: 10px 14px; border-radius: 8px;
        margin: 2px 0 14px 0; color:#191919; font-size: 0.97rem;}
.card {border: 1px solid #e3e8ee; border-radius: 12px; padding: 14px 16px;}
.card h4 {margin: 0 0 6px 0;}
.used {color:#666; font-size: 0.82rem; margin: -6px 0 8px 0;}
</style>""", unsafe_allow_html=True)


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
        except TypeError:  # older Streamlit without chart selections
            pass
    st.plotly_chart(fig, key=key, **_wide(st.plotly_chart))
    return []


def note(text):
    st.markdown(f"<div class='note'>💡 {text}</div>", unsafe_allow_html=True)


def learn(text):
    st.markdown(f"<div class='learn'>📘 {text}</div>", unsafe_allow_html=True)


def used(*f):
    st.markdown(f"<div class='used'>Filters applied: {', '.join(f)}</div>", unsafe_allow_html=True)


def pct(v, d=0):
    return "–" if v is None or pd.isna(v) else f"{v * 100:.{d}f}%"


# ------------------------------------------------------------------ data
@st.cache_data(show_spinner="Loading 7 million flights (pre-aggregated)...")
def load():
    r = lambda n: pd.read_csv(AGG / f"{n}.csv.gz")
    d = {n: r(n) for n in ["cube", "routes", "daily", "legs", "propagation", "first_vs_rest", "weather",
                           "arr_hist", "cancel_codes", "aircraft_days"]}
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
ALL_CAR = sorted(CUBE.carrier.unique(), key=lambda c: NAMES.get(c, c))
AIRPORTS = CUBE[CUBE.origin40 != "Other"].groupby("origin40").flights.sum().sort_values(ascending=False).index.tolist()
SUMS = ["flights", "cancelled", "dep_n", "dep_sum", "dep15", "arr_n", "arr_sum", "arr15", "rec_n", "rec_sum"] + list(CAUSES)

# ------------------------------------------------------------------ sidebar filters
with st.sidebar:
    st.header("🎛️ Filters")
    st.caption("Every chart updates instantly. Under each chart you can see which filters it uses.")
    car = st.multiselect("Airlines", ALL_CAR, default=ALL_CAR, format_func=lambda c: f"{NAMES.get(c, c)} ({c})")
    ap = st.selectbox("Departure airport", ["All airports"] + AIRPORTS + ["Other (smaller airports)"])
    mo = st.select_slider("Months", options=list(range(1, 13)), value=(1, 12), format_func=lambda m: MONTHS[m - 1])
    dows = st.multiselect("Days of the week", list(DOW), default=list(DOW), format_func=lambda d: DOW_LONG[d])
    hrs = st.slider("Scheduled departure time", 0, 23, (0, 23), format="%d:00")
    st.divider()
    st.caption("Data: U.S. DOT Bureau of Transportation Statistics, Jan–Dec 2024 · Weather: ASOS via Iowa "
               "Environmental Mesonet")

if not car or not dows:
    st.warning("Please select at least one airline and one day of the week.")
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
    g["arr_late"] = g["arr15"] / z(g["arr_n"])
    g["cancel"] = g["cancelled"] / z(g["flights"])
    g["avg_dep"] = g["dep_sum"] / z(g["dep_n"])
    g["avg_arr"] = g["arr_sum"] / z(g["arr_n"])
    g["recovery"] = g["rec_sum"] / z(g["rec_n"])
    return g


cube = F(CUBE)
TOT = rates(cube[SUMS].sum().to_frame().T).iloc[0]
ALL_FILTERS = ("airline", "airport", "months", "days", "departure time")

st.title("✈️ US Flight Delays 2024: when, from where, and with which airline?")
st.caption(f"Every domestic US flight of 2024 · **{int(TOT.flights):,} flights** match your filters")
if TOT.flights < 2000:
    st.warning("Very few flights match these filters, so the percentages below may be noisy. Try widening the filters.")

tabs = st.tabs(["🏠 Start here", "❄️ The snowball effect", "🏆 Which airline is reliable?", "🕐 When to fly",
                "🔍 What causes delays?", "🛫 Airports & routes", "📅 Unusual days", "🧪 Data & method"])

# ======================================================================= 0. START
with tabs[0]:
    k = st.columns(4)
    k[0].metric("Flights", f"{int(TOT.flights):,}")
    k[1].metric("Departed 15+ min late", pct(TOT.late, 1))
    k[2].metric("Cancelled", pct(TOT.cancel, 2))
    k[3].metric("Average departure delay", f"{TOT.avg_dep:.1f} min")
    learn("""<b>New to flight delays? Four terms used everywhere in this dashboard:</b><br>
    • <b>Late</b> = departed (or arrived) <b>15 minutes or more</b> after the scheduled time. This is the official US
    standard; a few minutes late does not count.<br>
    • <b>Average delay</b> can be negative: many flights leave or land <i>early</i>, which cancels out a few very long delays.<br>
    • <b>Tail number</b> = the registration of one physical airplane. One plane flies several flights a day, so we can
    follow it from flight to flight.<br>
    • <b>Turn time</b> = the time scheduled on the ground between landing and the next departure of the same plane.""")

    by_car = rates(cube.groupby("carrier")[SUMS].sum())
    by_car = by_car[by_car.flights >= 500]
    by_hr = rates(cube.groupby("dep_hour")[SUMS].sum())
    by_hr = by_hr[by_hr.flights >= 500]
    by_ap = rates(cube[cube.origin40 != "Other"].groupby("origin40")[SUMS].sum())
    by_ap = by_ap[by_ap.flights >= 500]
    lg0 = F(D["legs"]).groupby("leg_c")[["n", "dep15"]].sum()
    lg0["r"] = lg0.dep15 / lg0.n
    cs = cube[list(CAUSES)].sum()
    st.subheader("The questions this dashboard answers")
    items = [
        ("❄️ Does one delay snowball?",
         f"Yes. A plane's 1st flight of the day leaves late {pct(lg0.r.get(1))} of the time; by its "
         f"{int(lg0.r.idxmax())}th flight it is {pct(lg0.r.max())}." if len(lg0) else "Not enough flights.",
         "The snowball effect"),
        ("🏆 Which airline is reliable?",
         f"Most on time: <b>{NAMES.get(by_car.late.idxmin(), '')}</b> ({pct(by_car.late.min())} late). Least: "
         f"<b>{NAMES.get(by_car.late.idxmax(), '')}</b> ({pct(by_car.late.max())})." if len(by_car) else "Not enough flights.",
         "Which airline is reliable?"),
        ("🕐 When should I fly?",
         f"Safest hour: <b>{int(by_hr.late.idxmin()):02d}:00</b> ({pct(by_hr.late.min())} late). Riskiest: "
         f"<b>{int(by_hr.late.idxmax()):02d}:00</b> ({pct(by_hr.late.max())})." if len(by_hr) else "Not enough flights.",
         "When to fly"),
        ("🔍 What causes delays?",
         f"<b>{CAUSES[cs.idxmax()][0]}</b> causes the most delay minutes ({pct(cs.max() / cs.sum())})."
         if cs.sum() else "Not enough flights.", "What causes delays?"),
        ("🛫 From where?",
         f"Best big airport: <b>{by_ap.late.idxmin()}</b> ({pct(by_ap.late.min())} late). Worst: "
         f"<b>{by_ap.late.idxmax()}</b> ({pct(by_ap.late.max())})." if len(by_ap) else "Not enough flights.",
         "Airports & routes"),
        ("📅 Were there unusual days?",
         "Yes: winter storms in January, hurricanes, and the 19 July 2024 global IT outage that grounded Delta.",
         "Unusual days")]
    cards = st.columns(3)
    for i, (h, body, tab) in enumerate(items):
        with cards[i % 3]:
            st.markdown(f"<div class='card'><h4>{h}</h4>{body}<br><span class='used'>→ tab “{tab}”</span></div>",
                        unsafe_allow_html=True)
            st.write("")
    note("These answers recalculate when you change the filters on the left. Try a single airline or a single day of the week.")

# ======================================================================= 1. SNOWBALL
with tabs[1]:
    lg = F(D["legs"]).groupby("leg_c")[["n", "dep15", "dep_sum"]].sum().reindex(range(1, 9)).fillna(0)
    lg["r"] = lg.dep15 / lg.n.replace(0, np.nan)
    lg["avg"] = lg.dep_sum / lg.n.replace(0, np.nan)
    pr = F(D["propagation"])
    late_prev = pr[~pr.prev_bin.isin(["On time / early", "1-14"])]
    ok_prev = pr[pr.prev_bin.isin(["On time / early", "1-14"])]
    r_late = late_prev.dep15.sum() / max(late_prev.n.sum(), 1)
    r_ok = ok_prev.dep15.sum() / max(ok_prev.n.sum(), 1)

    st.markdown(f"""<div class="hero"><h3>❄️ One late flight rolls into the next, and the next</h3>
    <p>An airplane flies several trips a day. We followed every one of them by its tail number. When a plane
    <b>lands 15+ minutes late</b>, its next flight leaves late <b>{pct(r_late)}</b> of the time, compared with
    <b>{pct(r_ok)}</b> after an on-time landing.</p></div>""", unsafe_allow_html=True)
    used("airline", "months", "days")

    st.subheader("1 · Watch the snowball grow through one airplane's day")
    learn("Each bar is the <b>n-th flight that the same airplane operates that day</b> (1st flight, 2nd flight, …). "
          "Bar height = share of those flights that left 15+ minutes late. The white ball grows with the "
          "<b>average delay in minutes</b>. Press <b>▶ Play</b>, or drag the slider.")
    LBL = [f"Flight {i}" if i < 8 else "Flight 8+" for i in range(1, 9)]
    ymax = max(float(np.nanmax(lg.r.values)) * 100 * 1.45, 10) if lg.n.sum() else 50

    def snow_fig(upto):
        cols = [C1 if i < upto else "#e8eef5" for i in range(8)]
        fig = go.Figure(go.Bar(x=LBL, y=(lg.r * 100).fillna(0), marker=dict(color=cols, line=dict(color="white", width=2)),
                               text=[pct(v) if i < upto else "" for i, v in enumerate(lg.r)], textposition="inside",
                               insidetextanchor="end", textfont=dict(color="white", size=14),
                               customdata=np.c_[lg.n, lg.avg.fillna(0)],
                               hovertemplate="%{x}<br>%{y:.1f}% left 15+ min late<br>avg delay %{customdata[1]:.1f} min"
                                             "<br>%{customdata[0]:,.0f} flights<extra></extra>"))
        i = upto - 1
        a = float(lg.avg.iloc[i]) if not pd.isna(lg.avg.iloc[i]) else 0.0
        y = float(lg.r.iloc[i] * 100) if not pd.isna(lg.r.iloc[i]) else 0.0
        fig.add_trace(go.Scatter(x=[LBL[i]], y=[y + ymax * 0.1], mode="markers+text", text=[f"{a:.0f} min"],
                                 textposition="middle center", textfont=dict(size=12, color=BLUE[6]),
                                 marker=dict(size=34 + 2.2 * max(a, 0), color="white", line=dict(color=BLUE[5], width=4)),
                                 hoverinfo="skip"))
        style(fig, height=430, showlegend=False,
              yaxis=dict(range=[0, ymax], title="Share of flights 15+ min late", ticksuffix="%"),
              xaxis=dict(title="Which flight of the day for the same airplane", categoryorder="array", categoryarray=LBL))
        return fig

    c1, c2 = st.columns([1, 5])
    play = c1.button("▶ Play", **_wide(st.button))
    upto = c2.slider("Show the airplane's day up to flight #", 1, 8, 8, key="snow_upto")
    ph = st.empty()
    if play:
        for i in range(1, 9):
            ph.plotly_chart(snow_fig(i), **_wide(st.plotly_chart))
            time.sleep(0.55)
    else:
        ph.plotly_chart(snow_fig(upto), **_wide(st.plotly_chart))
    if lg.n.sum():
        note(f"The first flight of the day leaves late {pct(lg.r.iloc[0])} of the time (planes start fresh in the "
             f"morning). By flight {int(lg.r.idxmax())}, {pct(lg.r.max())} leave late, and the average delay grows from "
             f"{lg.avg.iloc[0]:.0f} to {lg.avg.max():.0f} minutes. Delays pile up as the day goes on.")

    st.subheader("2 · How much of a late arrival is passed on to the next flight?")
    learn("<b>Click any bar</b> on the left to see, on the right, how the time on the ground changes the outcome for that group.")
    order = ["On time / early", "1-14", "15-29", "30-59", "60-119", "120-239", "240+"]
    bo = ["<30", "30-44", "45-59", "60-89", "90-119", "120-179", "180+"]
    pb = pr.groupby("prev_bin")[["n", "dep15"]].sum().reindex(order).fillna(0)
    pb["r"] = pb.dep15 / pb.n.replace(0, np.nan)
    a, b = st.columns(2)
    with a:
        fig = go.Figure(go.Bar(x=order, y=pb.r * 100, marker=dict(color=[GREY, GREY] + [C2] * 5, line=dict(color="white", width=2)),
                               text=[pct(v) for v in pb.r], textposition="outside", customdata=pb.n,
                               hovertemplate="Previous flight landed %{x} min late<br>→ %{y:.1f}% of next flights left late"
                                             "<br>%{customdata:,.0f} cases<extra></extra>"))
        style(fig, height=400, yaxis=dict(range=[0, 108], title="Next flight leaves 15+ min late", ticksuffix="%"),
              xaxis=dict(title="How late the same plane landed before (min)", type="category"))
        pts = show(fig, key="prop", select=True)
    pick = pts[0]["x"] if pts and pts[0].get("x") in order else "30-59"
    with b:
        sub = pr[pr.prev_bin == pick].groupby("buffer_bin")[["n", "dep15", "absorbed_sum"]].sum().reindex(bo).fillna(0)
        sub["r"] = sub.dep15 / sub.n.replace(0, np.nan)
        sub["abs"] = sub.absorbed_sum / sub.n.replace(0, np.nan)
        fig = go.Figure(go.Bar(x=bo, y=sub.r * 100, marker=dict(color=BLUE[4], line=dict(color="white", width=2)),
                               text=[pct(v) for v in sub.r], textposition="outside",
                               customdata=np.c_[sub.n, sub["abs"].fillna(0)],
                               hovertemplate="%{x} min on the ground<br>%{y:.1f}% still left late"
                                             "<br>delay absorbed: %{customdata[1]:.0f} min on average"
                                             "<br>%{customdata[0]:,.0f} cases<extra></extra>"))
        style(fig, height=400, title=f"Planes that landed {pick} min late: does ground time help?",
              yaxis=dict(range=[0, 108], title="Still leaves 15+ min late", ticksuffix="%"),
              xaxis=dict(title="Scheduled time on the ground before next departure (min)", type="category"))
        show(fig, key="buffer")
    note("A short turn time (under 45 minutes) passes almost the entire delay on. Only with 90+ minutes on the "
         "ground can the crew absorb most of it. Airline schedules with tight turns are snowball machines.")

    st.subheader("3 · Late arrival × ground time: the full picture")
    hm = pr.groupby(["prev_bin", "buffer_bin"])[["n", "dep15"]].sum().reset_index()
    hm["r"] = hm.dep15 / hm.n.replace(0, np.nan)
    z = hm.pivot(index="prev_bin", columns="buffer_bin", values="r").reindex(index=order, columns=bo)
    nn = hm.pivot(index="prev_bin", columns="buffer_bin", values="n").reindex(index=order, columns=bo)
    txt = [[("" if pd.isna(v) else f"{v:.0%}") for v in row] for row in z.values]
    fig = go.Figure(go.Heatmap(z=z.values * 100, x=bo, y=order, colorscale=SEQ, zmin=0, zmax=100, xgap=2, ygap=2,
                               text=txt, texttemplate="%{text}", customdata=nn.values,
                               hovertemplate="Landed %{y} min late · %{x} min on ground<br>%{z:.1f}% next flight late"
                                             "<br>%{customdata:,.0f} cases<extra></extra>",
                               colorbar=dict(title="Next flight late", ticksuffix="%")))
    style(fig, height=420, xaxis=dict(title="Scheduled time on the ground (min)", showgrid=False, type="category"),
          yaxis=dict(title="Previous landing delay (min)", showgrid=False, type="category"))
    show(fig, key="prop_hm")
    note("Read it row by row. In each row the colour fades to the right: more ground time, less snowball. "
         "Down the rows it darkens: a bigger arrival delay is harder to absorb.")

    st.subheader("4 · If the plane's first flight of the day is late, what happens later?")
    learn("Each line is a group of planes, split by how late their <b>first</b> flight of the day was. "
          "Click legend items to hide or show lines.")
    fr = F(D["first_vs_rest"])
    fo = ["On time / early", "1-14 min late", "15-59 min late", "1-3 hours late", "3+ hours late"]
    fc = {fo[0]: BLUE[2], fo[1]: BLUE[4], fo[2]: C4, fo[3]: C2, fo[4]: RED}
    fig = go.Figure()
    for bn in fo:
        s = fr[fr.first_bin == bn].groupby("leg_c")[["n", "dep15"]].sum()
        if s.n.sum() == 0:
            continue
        s["r"] = s.dep15 / s.n
        fig.add_trace(go.Scatter(x=s.index, y=s.r * 100, mode="lines+markers", name=f"1st flight {bn}",
                                 line=dict(color=fc[bn], width=3), marker=dict(size=9, line=dict(color="white", width=2)),
                                 customdata=s.n, hovertemplate=f"1st flight {bn}<br>flight #%{{x}}: %{{y:.1f}}% late"
                                                                "<br>%{customdata:,.0f} flights<extra></extra>"))
    style(fig, height=430, yaxis=dict(title="Later flights leaving 15+ min late", ticksuffix="%", range=[0, 100]),
          xaxis=dict(title="Which flight of the day (same airplane)", dtick=1), legend=dict(orientation="h", y=-0.22))
    show(fig, key="first_rest")
    fs = fr.groupby("first_bin")[["n", "dep15"]].sum()
    fs["r"] = fs.dep15 / fs.n.replace(0, np.nan)
    if "On time / early" in fs.index and "1-3 hours late" in fs.index:
        note(f"When the morning flight leaves on time, only {pct(fs.r['On time / early'])} of the plane's later flights are "
             f"late. When it leaves 1–3 hours late, {pct(fs.r['1-3 hours late'])} of them are. The lines slowly come "
             "together during the day as planes recover during longer stops.")

    st.subheader("5 · A day in the life of one airplane")
    learn("Pick a real airplane and day from 2024. Light bars = the published schedule. Coloured bars = what really "
          "happened (red = left 15+ min late). Watch the red bars get pushed to the right.")
    ex = D["aircraft_days"]
    ex = ex[ex.carrier.isin(car)]
    first_dep = ex.groupby(["tail", "date"]).dep_delay.transform("first")
    kind = st.radio("Type of day", ["Snowball day (late morning start)", "Normal day (on-time start)"], horizontal=True)
    pool = ex[(first_dep >= 45) if kind.startswith("Snowball") else (first_dep < 45)][["tail", "date", "carrier"]].drop_duplicates()
    if len(pool):
        opts = [f"{r.date} · {NAMES.get(r.carrier, r.carrier)} · plane {r.tail}" for r in pool.itertuples()]
        if st.button("🎲 Show me a random airplane"):
            st.session_state["plane"] = int(np.random.randint(len(opts)))
        idx = min(int(st.session_state.get("plane", 0)), len(opts) - 1)
        sel = st.selectbox("Airplane and day", range(len(opts)), index=idx, format_func=lambda i: opts[i])
        t, dte = pool.iloc[sel].tail, pool.iloc[sel].date
        day = ex[(ex.tail == t) & (ex.date == dte)].sort_values("leg")
        fig = go.Figure()
        for r in day.itertuples():
            yl = f"{int(r.leg)}. {r.origin}→{r.dest}"
            fig.add_trace(go.Bar(y=[yl], x=[(r.crs_arr_min - r.crs_dep_min) % 1440], base=[r.crs_dep_min], orientation="h",
                                 marker=dict(color="rgba(37,125,224,0.18)", line=dict(color=C1, width=1)),
                                 name="Scheduled", showlegend=bool(r.leg == 1),
                                 hovertemplate=f"{yl}<br>scheduled {int(r.crs_dep_min // 60):02d}:{int(r.crs_dep_min % 60):02d}"
                                               "<extra></extra>"))
            if r.cancelled == 1 or pd.isna(r.dep_delay):
                continue
            a0 = r.crs_dep_min + r.dep_delay
            arr = r.arr_delay if not pd.isna(r.arr_delay) else r.dep_delay
            a1 = r.crs_arr_min + arr
            fig.add_trace(go.Bar(y=[yl], x=[(a1 - a0) % 1440], base=[a0], orientation="h", width=0.38,
                                 marker=dict(color=RED if r.dep_delay >= 15 else C3), name="Actual",
                                 showlegend=bool(r.leg == 1),
                                 hovertemplate=f"{yl}<br>left {r.dep_delay:.0f} min late · landed {arr:.0f} min late"
                                               f"<br>caused by the late incoming plane: "
                                               f"{0 if pd.isna(r.c_late_aircraft) else r.c_late_aircraft:.0f} min<extra></extra>"))
        ticks = list(range(0, 1441, 120))
        style(fig, height=130 + 55 * len(day), barmode="overlay", legend=dict(orientation="h", y=1.15),
              xaxis=dict(tickvals=ticks, ticktext=[f"{v // 60:02d}:00" for v in ticks], title="Local time"),
              yaxis=dict(autorange="reversed"))
        show(fig, key="gantt")
        st.dataframe(day[["leg", "origin", "dest", "dep_delay", "arr_delay", "turn_buffer", "c_late_aircraft"]].rename(
            columns={"leg": "Flight #", "origin": "From", "dest": "To", "dep_delay": "Departure delay (min)",
                     "arr_delay": "Arrival delay (min)", "turn_buffer": "Scheduled ground time (min)",
                     "c_late_aircraft": "Caused by late incoming plane (min)"}),
            hide_index=True, **_wide(st.dataframe))
    else:
        st.info("No example airplanes for the selected airlines.")

# ======================================================================= 2. RELIABILITY
with tabs[2]:
    st.markdown("""<div class="hero"><h3>🏆 Which airline is really reliable, and which only looks reliable?</h3>
    <p>A low <b>average</b> delay can hide many late flights, because early flights cancel out late ones.
    What a traveller actually feels is the <b>chance of being late</b> and the <b>chance of being cancelled</b>.</p></div>""",
                unsafe_allow_html=True)
    used(*ALL_FILTERS)
    cr = rates(cube.groupby("carrier")[SUMS].sum()).reset_index()
    cr = cr[cr.flights >= 200].reset_index(drop=True)
    cr["name"] = cr.carrier.map(NAMES)
    if len(cr) == 0:
        st.info("Not enough flights for this selection.")
    else:
        xm = st.radio("Horizontal axis", ["Average arrival delay (min)", "Cancelled (%)", "Minutes made up in the air"],
                      horizontal=True)
        xc = {"Average arrival delay (min)": "avg_arr", "Cancelled (%)": "cancel", "Minutes made up in the air": "recovery"}[xm]
        xs = cr[xc] * (100 if xc == "cancel" else 1)
        learn("Each bubble is an airline. <b>Lower = more reliable</b> (fewer late arrivals). Bubble size = number of flights, "
              "darker colour = more cancellations. <b>Click a bubble</b> to see that airline's profile below.")
        fig = go.Figure(go.Scatter(
            x=xs, y=cr.arr_late * 100, mode="markers+text", text=cr.carrier, textposition="top center",
            marker=dict(size=12 + 45 * np.sqrt(cr.flights / cr.flights.max()), color=cr.cancel * 100, colorscale=SEQ, cmin=0,
                        showscale=True, colorbar=dict(title="Cancelled %"), line=dict(color="white", width=2)),
            customdata=np.c_[cr.name, cr.flights, cr.avg_arr, cr.cancel * 100, cr.carrier],
            hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]:,.0f} flights<br>%{y:.1f}% arrived 15+ min late"
                          "<br>average arrival delay %{customdata[2]:.1f} min<br>%{customdata[3]:.2f}% cancelled<extra></extra>"))
        fig.add_hline(y=TOT.arr_late * 100, line=dict(color=INK2, dash="dot", width=1),
                      annotation_text="all airlines", annotation_position="top left")
        style(fig, height=520, xaxis=dict(title=xm), yaxis=dict(title="Arrived 15+ min late", ticksuffix="%"))
        pts = show(fig, key="rel_scatter", select=True)
        clicked = None
        if pts and pts[0].get("customdata"):
            clicked = pts[0]["customdata"][-1]
        elif pts and pts[0].get("text"):
            clicked = pts[0]["text"]
        order_c = cr.sort_values("arr_late").carrier.tolist()
        cc = st.selectbox("Airline profile (or click a bubble above)", order_c,
                          index=order_c.index(clicked) if clicked in order_c else 0,
                          format_func=lambda c: f"{NAMES.get(c, c)} ({c})")
        row = cr.set_index("carrier").loc[cc]
        mm_ = st.columns(5)
        mm_[0].metric("Arrived 15+ min late", pct(row.arr_late, 1), f"{(row.arr_late - TOT.arr_late) * 100:+.1f} pts vs all",
                      delta_color="inverse")
        mm_[1].metric("Cancelled", pct(row.cancel, 2), f"{(row.cancel - TOT.cancel) * 100:+.2f} pts", delta_color="inverse")
        mm_[2].metric("Average arrival delay", f"{row.avg_arr:.1f} min")
        mm_[3].metric("Rank (1 = best of these)", f"{order_c.index(cc) + 1} / {len(order_c)}")
        mm_[4].metric("Flights", f"{int(row.flights):,}")

        hh = F(D["arr_hist"])
        hc = hh[hh.carrier == cc].groupby("bin_lo").n.sum()
        ha = hh.groupby("bin_lo").n.sum()
        a, b = st.columns(2)
        with a:
            fig = go.Figure()
            fig.add_trace(go.Bar(x=ha.index, y=ha / max(ha.sum(), 1) * 100, name="All selected airlines", marker=dict(color=GREY)))
            fig.add_trace(go.Bar(x=hc.index, y=hc / max(hc.sum(), 1) * 100, name=NAMES.get(cc, cc), marker=dict(color=C1)))
            fig.add_vline(x=15, line=dict(color=RED, dash="dot"))
            style(fig, height=380, barmode="group", title=f"How late does {NAMES.get(cc, cc)} arrive?",
                  xaxis=dict(title="Arrival delay in minutes (start of range; negative = early)"),
                  yaxis=dict(title="Share of flights", ticksuffix="%"), legend=dict(orientation="h", y=1.12))
            show(fig, key="dist_one")
        with b:
            hr1 = rates(cube[cube.carrier == cc].groupby("dep_hour")[SUMS].sum())
            hra = rates(cube.groupby("dep_hour")[SUMS].sum())
            hr1, hra = hr1[hr1.flights >= 30], hra[hra.flights >= 30]
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=hra.index, y=hra.late * 100, name="All selected airlines", line=dict(color=GREY, width=3)))
            fig.add_trace(go.Scatter(x=hr1.index, y=hr1.late * 100, name=NAMES.get(cc, cc), line=dict(color=C1, width=3)))
            style(fig, height=380, title="…and at which time of day?", xaxis=dict(title="Departure hour", dtick=2),
                  yaxis=dict(title="Departed 15+ min late", ticksuffix="%"), legend=dict(orientation="h", y=1.12))
            show(fig, key="hour_one")

        st.subheader("Change the definition of “late” and watch the ranking change")
        learn("Drag the slider. A traveller with a tight connection may care about 15 minutes; someone driving home may only "
              "care about delays of 2+ hours. The best airline depends on the question you ask.")
        thr = st.select_slider("Count a flight as a problem if it arrives at least … minutes late",
                               options=[15, 30, 45, 60, 90, 120, 180, 240, 360], value=60)
        hx = hh.groupby(["carrier", "bin_lo"]).n.sum().reset_index()
        tot = hx.groupby("carrier").n.sum()
        over = (hx[hx.bin_lo >= thr].groupby("carrier").n.sum().reindex(tot.index).fillna(0) / tot)
        over = over[tot >= 200].sort_values()
        fig = go.Figure(go.Bar(y=[NAMES.get(c, c) for c in over.index], x=over * 100, orientation="h",
                               marker=dict(color=[C2 if c == cc else C1 for c in over.index]),
                               text=[pct(v, 1) for v in over], textposition="outside",
                               hovertemplate="%{y}: %{x:.2f}% of flights arrived " + str(thr) + "+ min late<extra></extra>"))
        style(fig, height=470, xaxis=dict(title=f"Share of flights arriving {thr}+ minutes late", ticksuffix="%"))
        show(fig, key="thr_rank")
        used("airline", "months", "days")

        st.subheader("Average vs. chance of being late: who moves?")
        learn("Left: airlines ranked by <b>average</b> delay. Right: ranked by the <b>chance of arriving 15+ min late</b>. "
              "Orange lines = airlines that move 3 or more places. Their average tells a different story than their risk.")
        cr["r_avg"] = cr.avg_arr.rank(method="first").astype(int)
        cr["r_late"] = cr.arr_late.rank(method="first").astype(int)
        fig = go.Figure()
        for r in cr.itertuples():
            moved = abs(r.r_avg - r.r_late) >= 3
            col = C2 if moved else "#c9d8ea"
            fig.add_trace(go.Scatter(x=["Ranked by average delay", "Ranked by % late"], y=[r.r_avg, r.r_late],
                                     mode="lines+markers+text", text=[f"{r.name} ", f" {r.name}"],
                                     textposition=["middle left", "middle right"], line=dict(color=col, width=4 if moved else 2),
                                     marker=dict(size=10, color=col), showlegend=False,
                                     hovertemplate=f"{r.name}: #{r.r_avg} by average, #{r.r_late} by % late<extra></extra>"))
        style(fig, height=520, yaxis=dict(autorange="reversed", title="Rank (1 = best)", dtick=1),
              margin=dict(l=120, r=120, t=30, b=40))
        show(fig, key="slope")

        st.subheader("Why were flights cancelled?")
        cxl = F(D["cancel_codes"], hour=False).groupby(["carrier", "cancel_code"]).n.sum().unstack(fill_value=0)
        codes = {"A": ("Airline", C2), "B": ("Weather", C4), "C": ("Air-traffic system", C3), "D": ("Security", C5)}
        fl = F(CUBE, hour=False).groupby("carrier").flights.sum()
        if len(cxl):
            cxl = cxl.loc[cxl.sum(axis=1).div(fl.reindex(cxl.index)).sort_values().index]
            fig = go.Figure()
            for code, (nm, col) in codes.items():
                if code in cxl:
                    fig.add_trace(go.Bar(y=[NAMES.get(c, c) for c in cxl.index], x=cxl[code] / fl.reindex(cxl.index) * 100,
                                         name=nm, orientation="h", marker=dict(color=col, line=dict(color="white", width=1)),
                                         hovertemplate="%{y} · " + nm + ": %{x:.2f}% of flights<extra></extra>"))
            style(fig, barmode="stack", height=480, xaxis=dict(title="Share of flights cancelled", ticksuffix="%"),
                  legend=dict(orientation="h", y=1.08))
            show(fig, key="cancel")
        used("airline", "airport", "months", "days")

# ======================================================================= 3. WHEN
with tabs[3]:
    st.markdown("""<div class="hero"><h3>🕐 When is the best time to fly?</h3>
    <p>The time of day is the strongest single predictor of a delay: early-morning planes start fresh,
    and evening planes carry the day's accumulated delays.</p></div>""", unsafe_allow_html=True)
    used(*ALL_FILTERS)
    metric = st.radio("Show", ["% departing 15+ min late", "% cancelled", "Average departure delay (min)"], horizontal=True)
    mk = {"% departing 15+ min late": "late", "% cancelled": "cancel", "Average departure delay (min)": "avg_dep"}[metric]
    mul = 1 if mk == "avg_dep" else 100
    hm = rates(cube.groupby(["dow", "dep_hour"])[SUMS].sum()).reset_index()
    hm = hm[hm.flights >= 30]
    learn("Rows = days of the week, columns = scheduled departure hour. Darker = worse. "
          "<b>Click a cell</b> to see which airlines are best and worst on that day and hour.")
    if len(hm):
        zz = hm.pivot(index="dow", columns="dep_hour", values=mk).reindex(index=[d for d in DOW if d in dows])
        nz = hm.pivot(index="dow", columns="dep_hour", values="flights").reindex(index=zz.index, columns=zz.columns)
        fig = go.Figure(go.Heatmap(z=zz.values * mul, x=list(zz.columns), y=[DOW_LONG[d] for d in zz.index], colorscale=SEQ,
                                   xgap=2, ygap=2, customdata=nz.values,
                                   hovertemplate="%{y} %{x}:00<br>" + metric + ": %{z:.1f}<br>%{customdata:,.0f} flights<extra></extra>",
                                   colorbar=dict(title=metric.split(" (")[0])))
        style(fig, height=360, xaxis=dict(title="Scheduled departure hour", dtick=1, showgrid=False),
              yaxis=dict(showgrid=False, autorange="reversed"))
        pts = show(fig, key="when_hm", select=True)
    else:
        pts = []
    inv = {v: k for k, v in DOW_LONG.items()}
    if pts and pts[0].get("y") in inv:
        dsel, hsel = inv[pts[0]["y"]], int(pts[0]["x"])
        st.caption(f"Selected: {DOW_LONG[dsel]} {hsel:02d}:00 (click elsewhere to change)")
    else:
        c1, c2 = st.columns(2)
        dsel = c1.selectbox("Day", [d for d in DOW if d in dows], format_func=lambda d: DOW_LONG[d])
        hsel = c2.slider("Hour", 0, 23, 18)
    slot = rates(F(CUBE, hour=False)[lambda d: (d.dow == dsel) & (d.dep_hour == hsel)].groupby("carrier")[SUMS].sum())
    slot = slot[slot.flights >= 30].sort_values("late")
    if len(slot):
        fig = go.Figure(go.Bar(y=[NAMES.get(c, c) for c in slot.index], x=slot.late * 100, orientation="h",
                               marker=dict(color=C1), text=[pct(v) for v in slot.late], textposition="outside",
                               customdata=slot.flights,
                               hovertemplate="%{y}: %{x:.1f}% late<br>%{customdata:,.0f} flights<extra></extra>"))
        fig.add_vline(x=slot.dep15.sum() / slot.dep_n.sum() * 100, line=dict(color=INK2, dash="dot"))
        style(fig, height=max(260, 34 * len(slot)), title=f"{DOW_LONG[dsel]}s at {hsel:02d}:00: airlines compared",
              xaxis=dict(title="Departed 15+ min late", ticksuffix="%"))
        show(fig, key="slot_car")

    a, b = st.columns(2)
    with a:
        hr = rates(cube.groupby("dep_hour")[SUMS].sum())
        hr = hr[hr.flights >= 50]
        fig = go.Figure(go.Bar(x=hr.index, y=hr[mk] * mul, marker=dict(color=hr[mk] * mul, colorscale=SEQ),
                               customdata=hr.flights, hovertemplate="%{x}:00 · %{y:.1f}<br>%{customdata:,.0f} flights<extra></extra>"))
        style(fig, height=360, title="By hour of the day", xaxis=dict(title="Departure hour", dtick=2), yaxis=dict(title=metric))
        show(fig, key="hr_bar")
    with b:
        mm = rates(F(CUBE, month=False).groupby("month")[SUMS].sum())
        fig = go.Figure(go.Bar(x=[MONTHS[i - 1] for i in mm.index], y=mm[mk] * mul,
                               marker=dict(color=[C1 if mo[0] <= i <= mo[1] else GREY for i in mm.index]),
                               customdata=mm.flights, hovertemplate="%{x} · %{y:.1f}<br>%{customdata:,.0f} flights<extra></extra>"))
        style(fig, height=360, title="By month (grey = outside your month filter)", yaxis=dict(title=metric))
        show(fig, key="mo_bar")
    note("Summer (May–August) and the holiday peaks are the worst months; September–November are the calmest. "
         "In every month, the evening is worse than the morning.")

    st.subheader("🎯 Your flight: what's the risk?")
    learn("Describe a flight. We look up every 2024 flight that matches it (within one hour of your time) and show what happened to them.")
    c = st.columns(5)
    p_car = c[0].selectbox("Airline", ["Any"] + ALL_CAR, format_func=lambda x: x if x == "Any" else NAMES.get(x, x))
    p_ap = c[1].selectbox("From", ["Any"] + AIRPORTS)
    p_mo = c[2].selectbox("Month", list(range(1, 13)), index=6, format_func=lambda m: MONTHS[m - 1])
    p_dw = c[3].selectbox("Day", list(DOW), index=4, format_func=lambda d: DOW_LONG[d])
    p_hr = c[4].slider("Departure hour", 5, 23, 18)

    def match(h0, h1):
        q = CUBE[(CUBE.month == p_mo) & (CUBE.dow == p_dw) & CUBE.dep_hour.between(h0, h1)]
        if p_car != "Any":
            q = q[q.carrier == p_car]
        if p_ap != "Any":
            q = q[q.origin40 == p_ap]
        return rates(q[SUMS].sum().to_frame().T).iloc[0]

    qq = match(p_hr - 1, p_hr + 1)
    if qq.flights >= 20:
        x1, x2, x3, x4 = st.columns(4)
        x1.metric("Similar flights in 2024", f"{int(qq.flights):,}")
        x2.metric("Left 15+ min late", pct(qq.late), f"{(qq.late - TOT.late) * 100:+.0f} pts vs average", delta_color="inverse")
        x3.metric("Cancelled", pct(qq.cancel, 1))
        x4.metric("Average delay", f"{qq.avg_dep:.0f} min")
        st.progress(float(min(max(qq.late, 0), 1)), text=f"Risk of a 15+ minute delay: {pct(qq.late)}")
        aa = match(5, 8)
        if p_hr > 9 and aa.flights >= 20:
            note(f"Tip: the same kind of flight between 05:00 and 08:59 was late only {pct(aa.late)} of the time.")
    else:
        st.info("Too few matching flights. Try 'Any' airline or airport.")

# ======================================================================= 4. CAUSES
with tabs[4]:
    st.markdown("""<div class="hero"><h3>🔍 What causes delays, and which factor matters most?</h3>
    <p>For every flight that arrived 15+ minutes late, the airline reports how many minutes came from each of
    five causes. We add them up, and also check the actual weather at the airport.</p></div>""",
                unsafe_allow_html=True)
    learn("<b>The five official causes:</b> "
          "<b style='color:#257de0'>Late-arriving aircraft</b> = the plane came in late from its previous flight (the snowball) · "
          "<b style='color:#f47230'>Airline</b> = crew, maintenance, cleaning, fuelling, baggage · "
          "<b style='color:#00a383'>Air-traffic system (NAS)</b> = congestion, air-traffic control, and normal bad weather · "
          "<b style='color:#c48a00'>Extreme weather</b> = storms, blizzards, hurricanes · "
          "<b style='color:#d6558b'>Security</b> = evacuations, screening problems.")
    used(*ALL_FILTERS)
    x1, x2 = st.columns(2)
    by = x1.radio("Break down by", ["Month", "Season", "Hour of day", "Day of week", "Airline", "Airport"], horizontal=True)
    norm = x2.radio("Show", ["Share of delay minutes (%)", "Total delay (hours)"], horizontal=True)
    cdf = cube.copy()
    cdf["Season"] = cdf.month.map(SEASON)
    key = {"Month": "month", "Season": "Season", "Hour of day": "dep_hour", "Day of week": "dow", "Airline": "carrier",
           "Airport": "origin40"}[by]
    g = cdf.groupby(key)[list(CAUSES)].sum()
    if key == "Season":
        g = g.reindex([s for s in ["Winter", "Spring", "Summer", "Fall"] if s in g.index])
    if key in ("carrier", "origin40"):
        g = g[g.sum(axis=1) > 0]
        g = g.loc[(g.c_late_aircraft / g.sum(axis=1)).sort_values().index]
    lab = {"month": lambda i: MONTHS[int(i) - 1], "Season": str, "dep_hour": lambda i: f"{int(i):02d}:00",
           "dow": lambda i: DOW[int(i)], "carrier": lambda i: NAMES.get(i, i), "origin40": str}[key]
    xl = [lab(i) for i in g.index]
    tt = g.sum(axis=1).replace(0, np.nan)
    learn("Click the coloured names in the legend to hide a cause and compare the rest.")
    fig = go.Figure()
    for c_, (nm, col) in CAUSES.items():
        y = g[c_] / tt * 100 if norm.startswith("Share") else g[c_] / 60
        fig.add_trace(go.Bar(x=xl, y=y, name=nm, marker=dict(color=col, line=dict(color="white", width=1)),
                             hovertemplate="%{x} · " + nm + (": %{y:.1f}%" if norm.startswith("Share") else ": %{y:,.0f} h")
                                           + "<extra></extra>"))
    style(fig, barmode="stack", height=470, legend=dict(orientation="h", y=1.14),
          yaxis=dict(title=norm, ticksuffix="%" if norm.startswith("Share") else ""), xaxis=dict(type="category"))
    show(fig, key="causes")
    cs = cube[list(CAUSES)].sum()
    if cs.sum():
        note(f"In your selection: late-arriving aircraft = {pct(cs.c_late_aircraft / cs.sum())}, the airline itself = "
             f"{pct(cs.c_carrier / cs.sum())}, the air-traffic system = {pct(cs.c_nas / cs.sum())}, extreme weather = only "
             f"{pct(cs.c_weather / cs.sum())}. Break it down by hour to watch the snowball (blue) take over during the day.")

    st.subheader("Which factor changes your risk the most?")
    learn("For each factor we find its best and worst value. The longer the line, the more that choice matters. "
          "Hover over the dots for details.")
    rows = []
    for fname, col, fmt in [("Time of day", "dep_hour", lambda v: f"{int(v):02d}:00"),
                            ("Month", "month", lambda v: MONTHS[int(v) - 1]),
                            ("Airline", "carrier", lambda v: NAMES.get(v, v)),
                            ("Day of week", "dow", lambda v: DOW_LONG[int(v)]),
                            ("Departure airport", "origin40", str)]:
        base = cube[cube.origin40 != "Other"] if col == "origin40" else cube
        rr = rates(base.groupby(col)[SUMS].sum())
        rr = rr[rr.flights >= max(300, rr.flights.sum() * 0.005)]
        if len(rr) >= 2:
            rows.append((fname, rr.late.min(), rr.late.max(), fmt(rr.late.idxmin()), fmt(rr.late.idxmax())))
    fx = pd.DataFrame(rows, columns=["f", "lo", "hi", "best", "worst"])
    if len(fx):
        fx["span"] = fx.hi - fx.lo
        fx = fx.sort_values("span")
        fig = go.Figure()
        for r in fx.itertuples():
            fig.add_trace(go.Scatter(x=[r.lo * 100, r.hi * 100], y=[r.f, r.f], mode="lines",
                                     line=dict(color="#c9d8ea", width=8), hoverinfo="skip", showlegend=False))
        fig.add_trace(go.Scatter(x=fx.lo * 100, y=fx.f, mode="markers+text", name="Best choice", text=fx.best,
                                 textposition="bottom center", marker=dict(size=16, color=C3, line=dict(color="white", width=2)),
                                 hovertemplate="%{y}: best = %{text} (%{x:.1f}% late)<extra></extra>"))
        fig.add_trace(go.Scatter(x=fx.hi * 100, y=fx.f, mode="markers+text", name="Worst choice", text=fx.worst,
                                 textposition="bottom center", marker=dict(size=16, color=RED, line=dict(color="white", width=2)),
                                 hovertemplate="%{y}: worst = %{text} (%{x:.1f}% late)<extra></extra>"))
        style(fig, height=400, xaxis=dict(title="Departed 15+ min late", ticksuffix="%"), legend=dict(orientation="h", y=1.12))
        show(fig, key="factors")
        top = fx.iloc[-1]
        note(f"<b>{top.f}</b> moves the risk the most: from {pct(top.lo)} ({top.best}) to {pct(top.hi)} ({top.worst}). "
             "Which factor wins can change with your filters.")

    st.subheader("🌦️ Does bad weather really delay flights?")
    learn("We matched every departure from the 10 busiest airports with the weather observed at that airport in that hour.")
    wd = F(D["weather"], airport=False)
    if AP in set(wd.origin.unique()):
        wd = wd[wd.origin == AP]
    wc = wd.groupby("condition")[["flights", "cancelled", "dep_n", "dep15"]].sum()
    if len(wc):
        wc["late"] = wc.dep15 / wc.dep_n.replace(0, np.nan)
        wc["cancel"] = wc.cancelled / wc.flights
        wc["share"] = wc.flights / wc.flights.sum()
        wc = wc.sort_values("late")
        a, b, c_ = st.columns(3)
        for col, ycol, title, color, d in [(a, "late", "Departed 15+ min late", C1, 0), (b, "cancel", "Cancelled", C2, 1),
                                           (c_, "share", "How often this weather happens", GREY, 1)]:
            with col:
                fig = go.Figure(go.Bar(y=wc.index, x=wc[ycol] * 100, orientation="h", marker=dict(color=color),
                                       text=[pct(v, d) for v in wc[ycol]], textposition="outside", customdata=wc.flights,
                                       hovertemplate="%{y}: %{x:.1f}%<br>%{customdata:,.0f} departures<extra></extra>"))
                style(fig, height=340, title=title, xaxis=dict(ticksuffix="%", range=[0, float(wc[ycol].max()) * 130]),
                      margin=dict(l=150, r=20, t=40, b=30))
                show(fig, key=f"wx_{ycol}")
        used("airline", "airport (10 largest only)", "months", "days")
        if "Thunderstorm" in wc.index and "Clear" in wc.index:
            note(f"A thunderstorm makes a delay {wc.loc['Thunderstorm', 'late'] / wc.loc['Clear', 'late']:.1f}× more likely and a "
                 f"cancellation {wc.loc['Thunderstorm', 'cancel'] / max(wc.loc['Clear', 'cancel'], 1e-9):.0f}× more likely. "
                 f"But {pct(wc.loc['Clear', 'share'])} of departures happen in clear weather, so weather explains only a small "
                 "part of all delays across the year.")

    st.subheader("✈️ Can planes make up time in the air?")
    learn("Minutes made up = departure delay minus arrival delay. A positive number means the flight landed less late than "
          "it took off (pilots fly a bit faster, or the schedule has extra padding).")
    rc = rates(cube.groupby("carrier")[SUMS].sum())
    rc = rc[rc.flights >= 200].sort_values("recovery")
    fig = go.Figure(go.Bar(y=[NAMES.get(c, c) for c in rc.index], x=rc.recovery, orientation="h", marker=dict(color=C3),
                           text=[f"{v:.1f} min" for v in rc.recovery], textposition="outside",
                           hovertemplate="%{y}: %{x:.1f} min made up per flight<extra></extra>"))
    style(fig, height=460, xaxis=dict(title="Average minutes made up between departure and arrival"))
    show(fig, key="recovery")
    note(f"On average a flight makes up {TOT.recovery:.1f} minutes in the air. That helps a little, but it cannot cancel "
         "a 30–60 minute delay from the ground. This is why the snowball keeps rolling.")

# ======================================================================= 5. AIRPORTS
with tabs[5]:
    st.markdown("""<div class="hero"><h3>🛫 From where? Airports and routes</h3>
    <p>Some airports are congested hubs where delays spread to the whole country. Pick an airport,
    or plan a specific route and compare the airlines that fly it.</p></div>""", unsafe_allow_html=True)
    used("airline", "months", "days", "departure time")
    base = F(CUBE, airport=False)
    apd = rates(base[base.origin40 != "Other"].groupby("origin40")[SUMS].sum())
    apd = apd[apd.flights >= 200].sort_values("late")
    if len(apd):
        learn("<b>Click an airport's bar</b> to compare it with the national average hour by hour and see its best airlines.")
        fig = go.Figure(go.Bar(y=apd.index, x=apd.late * 100, orientation="h",
                               marker=dict(color=apd.late * 100, colorscale=SEQ),
                               customdata=np.c_[apd.flights, apd.cancel * 100],
                               hovertemplate="%{y}: %{x:.1f}% departed late<br>%{customdata[0]:,.0f} flights"
                                             "<br>%{customdata[1]:.2f}% cancelled<extra></extra>"))
        fig.add_vline(x=TOT.late * 100, line=dict(color=INK2, dash="dot"))
        style(fig, height=900, xaxis=dict(title="Departed 15+ min late", ticksuffix="%"), yaxis=dict(dtick=1))
        a, b = st.columns([2, 3])
        with a:
            pts = show(fig, key="ap_bar", select=True)
        clicked = pts[0].get("y") if pts else None
        aps = apd.index.tolist()
        default = clicked if clicked in aps else (AP if AP in aps else aps[-1])
        with b:
            sel_ap = st.selectbox("Airport details (or click a bar)", aps, index=aps.index(default))
            h1 = rates(base[base.origin40 == sel_ap].groupby("dep_hour")[SUMS].sum())
            h0 = rates(base.groupby("dep_hour")[SUMS].sum())
            h1, h0 = h1[h1.flights >= 20], h0[h0.flights >= 20]
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=h0.index, y=h0.late * 100, name="All airports", line=dict(color=GREY, width=3)))
            fig.add_trace(go.Scatter(x=h1.index, y=h1.late * 100, name=sel_ap, line=dict(color=C1, width=3)))
            style(fig, height=360, title=f"{sel_ap} hour by hour", xaxis=dict(title="Departure hour", dtick=2),
                  yaxis=dict(title="Departed 15+ min late", ticksuffix="%"), legend=dict(orientation="h", y=1.12))
            show(fig, key="ap_hour")
            ca = rates(base[base.origin40 == sel_ap].groupby("carrier")[SUMS].sum())
            ca = ca[ca.flights >= 100].sort_values("late")
            fig = go.Figure(go.Bar(y=[NAMES.get(c, c) for c in ca.index], x=ca.late * 100, orientation="h",
                                   marker=dict(color=C1), text=[pct(v) for v in ca.late], textposition="outside",
                                   customdata=ca.flights,
                                   hovertemplate="%{y}: %{x:.1f}% late · %{customdata:,.0f} flights<extra></extra>"))
            style(fig, height=max(240, 34 * len(ca)), title=f"Airlines departing {sel_ap}",
                  xaxis=dict(title="Departed 15+ min late", ticksuffix="%"))
            show(fig, key="ap_car")

    st.subheader("🧭 Route planner: which airline should I take on my route?")
    learn("Choose one of the 300 busiest routes in the US. We compare every airline flying it, using your month and day "
          "filters. Example: Atlanta (ATL) → New York LaGuardia (LGA) in May–August.")
    rt = F(D["routes"])
    org = rt.groupby("origin").flights.sum().sort_values(ascending=False).index.tolist()
    if org:
        c1, c2 = st.columns(2)
        o = c1.selectbox("From", org, index=org.index("ATL") if "ATL" in org else 0)
        dests = rt[rt.origin == o].groupby("dest").flights.sum().sort_values(ascending=False).index.tolist()
        dd_ = c2.selectbox("To", dests)
        rr = rates(rt[(rt.origin == o) & (rt.dest == dd_)].groupby("carrier")[SUMS].sum())
        rr = rr[rr.flights >= 10].sort_values("arr_late")
        if len(rr):
            a, b = st.columns(2)
            with a:
                fig = go.Figure(go.Bar(x=[NAMES.get(c, c) for c in rr.index], y=rr.arr_late * 100, marker=dict(color=C1),
                                       text=[pct(v) for v in rr.arr_late], textposition="outside", customdata=rr.flights,
                                       hovertemplate="%{x}: %{y:.1f}% arrived late · %{customdata:,.0f} flights<extra></extra>"))
                style(fig, height=360, title=f"{o} → {dd_}: arrived 15+ min late", yaxis=dict(ticksuffix="%"))
                show(fig, key="route_late")
            with b:
                fig = go.Figure(go.Bar(x=[NAMES.get(c, c) for c in rr.index], y=rr.cancel * 100, marker=dict(color=C2),
                                       text=[pct(v, 1) for v in rr.cancel], textposition="outside",
                                       hovertemplate="%{x}: %{y:.2f}% cancelled<extra></extra>"))
                style(fig, height=360, title=f"{o} → {dd_}: cancelled", yaxis=dict(ticksuffix="%"))
                show(fig, key="route_cxl")
            st.dataframe(pd.DataFrame({"Airline": [NAMES.get(c, c) for c in rr.index], "Flights": rr.flights.astype(int).values,
                                       "Arrived 15+ min late": [pct(v, 1) for v in rr.arr_late],
                                       "Average arrival delay (min)": rr.avg_arr.round(1).values,
                                       "Cancelled": [pct(v, 2) for v in rr.cancel]}), hide_index=True, **_wide(st.dataframe))
            if len(rr) == 1:
                st.info("Only one airline flies this route in your selection.")
        else:
            st.info("No flights on this route for your filters.")
        used("airline", "months", "days")

# ======================================================================= 6. UNUSUAL DAYS
with tabs[6]:
    st.markdown("""<div class="hero"><h3>📅 Unusual days: when did the system break?</h3>
    <p>Most days look alike, but a handful of days (storms, hurricanes, an IT failure) produce a large share of the
    year's cancellations.</p></div>""", unsafe_allow_html=True)
    used("airline")
    met = st.radio("Colour by", ["% cancelled", "% departing 15+ min late"], horizontal=True)
    dl = D["daily"]
    dl = dl[dl.carrier.isin(car)].groupby("date")[["flights", "cancelled", "dep_n", "dep15"]].sum()
    dl["v"] = dl.cancelled / dl.flights if "cancel" in met else dl.dep15 / dl.dep_n
    dl = dl.reindex(pd.date_range("2024-01-01", "2024-12-31"))
    wk = ((dl.index - pd.Timestamp("2023-12-31")).days // 7)
    dw = (dl.index.dayofweek + 1) % 7
    learn("Each square is one day of 2024 (columns = weeks, rows = days of the week). <b>Click a square</b> to see what "
          "happened that day.")
    fig = go.Figure(go.Heatmap(x=wk, y=dw, z=dl.v * 100, colorscale=SEQ, xgap=2, ygap=2,
                               customdata=np.c_[dl.index.strftime("%Y-%m-%d"), dl.flights.fillna(0)],
                               hovertemplate="%{customdata[0]}<br>" + met + ": %{z:.1f}%<br>%{customdata[1]:,.0f} flights<extra></extra>",
                               colorbar=dict(ticksuffix="%")))
    mt = [((pd.Timestamp(2024, m, 1) - pd.Timestamp("2023-12-31")).days // 7) for m in range(1, 13)]
    style(fig, height=300, xaxis=dict(tickvals=mt, ticktext=MONTHS, showgrid=False),
          yaxis=dict(tickvals=list(range(7)), ticktext=["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
                     autorange="reversed", showgrid=False))
    pts = show(fig, key="cal", select=True)
    worst = dl.v.nlargest(8)
    default_day = pd.Timestamp("2024-07-19")
    if pts:
        try:
            default_day = pd.Timestamp(pts[0]["customdata"][0])
        except Exception:
            try:
                default_day = pd.Timestamp("2023-12-31") + pd.Timedelta(days=int(pts[0]["x"]) * 7 + int(pts[0]["y"]))
            except Exception:
                pass
    dsel = st.date_input("Day details (or click a square above)", value=default_day.date(),
                         min_value=pd.Timestamp("2024-01-01").date(), max_value=pd.Timestamp("2024-12-31").date())
    one = D["daily"][(D["daily"].date == pd.Timestamp(dsel)) & D["daily"].carrier.isin(car)].copy()
    if len(one):
        one["c"] = one.cancelled / one.flights
        one["l"] = one.dep15 / one.dep_n.replace(0, np.nan)
        one = one.sort_values("c")
        fig = go.Figure()
        fig.add_trace(go.Bar(y=[NAMES.get(c, c) for c in one.carrier], x=one.c * 100, orientation="h", name="Cancelled",
                             marker=dict(color=C2), hovertemplate="%{y}: %{x:.1f}% cancelled<extra></extra>"))
        fig.add_trace(go.Bar(y=[NAMES.get(c, c) for c in one.carrier], x=one.l * 100, orientation="h",
                             name="Departed 15+ min late", marker=dict(color=C1),
                             hovertemplate="%{y}: %{x:.1f}% late<extra></extra>"))
        style(fig, height=max(300, 40 * len(one)), barmode="group", title=f"{pd.Timestamp(dsel):%A %d %B %Y} by airline",
              xaxis=dict(ticksuffix="%"), legend=dict(orientation="h", y=1.1))
        show(fig, key="day_car")
    st.markdown("**The worst days of 2024 for your airlines:** " + " · ".join(f"{d:%d %b} ({pct(v)})" for d, v in worst.items()))
    note("15–16 January: a winter storm across the Midwest and East. 19–22 July: the CrowdStrike IT outage (Delta and its "
         "regional partner Endeavor cancelled 40–50% of flights for four days). 4–5 August: Hurricane Debby. "
         "October: Hurricane Milton in Florida.")

    st.subheader("Which airline had an unusually bad week?")
    learn("Each dot is one week of 2024 for the chosen airline. Red dots are weeks far worse than that airline's own normal "
          "(more than 2.5 standard deviations above its average).")
    dw_ = D["daily"][D["daily"].carrier.isin(car)].copy()
    dw_["week"] = dw_.date.dt.isocalendar().week.astype(int)
    wkly = dw_.groupby(["carrier", "week"])[["flights", "cancelled", "dep_n", "dep15"]].sum().reset_index()
    wkly["late"] = wkly.dep15 / wkly.dep_n.replace(0, np.nan)
    wkly["z"] = wkly.groupby("carrier").late.transform(lambda s: (s - s.mean()) / s.std())
    an = wkly[wkly.z >= 2.5].sort_values("z", ascending=False)
    default = an.carrier.iloc[0] if len(an) else car[0]
    pc = st.selectbox("Airline", car, index=car.index(default) if default in car else 0, format_func=lambda c: NAMES.get(c, c))
    s = wkly[wkly.carrier == pc]
    hi = s[s.z >= 2.5]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=s.week, y=s.late * 100, mode="lines+markers", line=dict(color=C1, width=2), name="Week",
                             marker=dict(size=7), hovertemplate="Week %{x}: %{y:.1f}% late<extra></extra>"))
    fig.add_trace(go.Scatter(x=hi.week, y=hi.late * 100, mode="markers+text", text=[f"week {w}" for w in hi.week],
                             textposition="top center", marker=dict(size=16, color=RED, line=dict(color="white", width=2)),
                             name="Unusual week", hovertemplate="Week %{x}: %{y:.1f}% late (unusual)<extra></extra>"))
    fig.add_hline(y=s.late.mean() * 100, line=dict(color=INK2, dash="dot"), annotation_text="this airline's normal")
    style(fig, height=380, xaxis=dict(title="Week of 2024"), yaxis=dict(title="Departed 15+ min late", ticksuffix="%"),
          legend=dict(orientation="h", y=1.12))
    show(fig, key="weeks")
    if len(an):
        st.dataframe(pd.DataFrame({"Airline": an.carrier.map(NAMES).values, "Week": an.week.values,
                                   "Late that week": [pct(v) for v in an.late], "How unusual (z)": an.z.round(1).values,
                                   "Cancelled that week": [pct(c / f, 1) for c, f in zip(an.cancelled, an.flights)]}).head(10),
                     hide_index=True, **_wide(st.dataframe))

# ======================================================================= 7. DATA
with tabs[7]:
    q = D["quality"]
    st.subheader("Where the data comes from")
    st.markdown("""
- **U.S. DOT Bureau of Transportation Statistics (BTS)**, *Reporting Carrier On-Time Performance*, all 12 months of 2024.
  One row per scheduled domestic flight, including the airplane's **tail number**, scheduled and actual times, and delay causes.
- **Hourly airport weather** (ASOS stations at ATL, DFW, ORD, DEN, CLT, LAX, PHX, LAS, MCO, LGA) from the Iowa Environmental
  Mesonet. These are the same stations that feed NOAA.
""")
    m = st.columns(4)
    m[0].metric("Flights", f"{int(q['rows']):,}")
    m[1].metric("Cancelled", f"{int(q['cancelled']):,}")
    m[2].metric("Diverted", f"{int(q['diverted']):,}")
    m[3].metric("Plane-to-next-flight links", f"{int(q['valid_turns']):,}")
    st.subheader("How the data was cleaned")
    st.markdown(f"""
- **Cancelled flights** keep an empty delay, not 0, so they don't make averages look better. **Diverted flights** are flagged separately.
- **Delay causes** are only reported by BTS when a flight arrives 15+ minutes late. For other flights they stay empty
  ("no breakdown"), not 0.
- **Following each airplane:** for every tail number and day, flights are sorted by scheduled departure. A link to the previous
  flight counts only if the plane landed at the airport it now departs from, with positive scheduled ground time. This gives
  {int(q['valid_turns']):,} links. {int(q['no_tail']):,} flights without a tail number are still used everywhere else.
- **Weather:** observations were converted to each airport's local time. For each hour the most severe condition was kept and
  matched to the departure airport and hour ({int(q['with_weather']):,} flights).
- **Scalability:** the 7 million rows are reduced to additive tables of sums and counts (about 8 MB). Every filter combination
  is recalculated exactly and instantly.
- **Limits:** US domestic flights only. Airlines report the delay causes themselves. Weather was matched for 10 airports only.
""")
    st.caption("Code: pipeline/build_data.py (cleaning) → pipeline/make_tables.py (aggregation) → app.py (this dashboard).")
