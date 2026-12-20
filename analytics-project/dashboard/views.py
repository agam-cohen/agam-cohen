"""One function per analytical view. Every control is keyed so that it is stored in the URL (see state.py)."""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from . import state
from .data import CAUSES, COORDS, DOW, MONTHS, NAMES, SEASON, SUMS, Slice, describe, rates, total
from .theme import (CONFIG, A_COL, B_COL, BLUE, DIV, GREEN, GREY, INK, INK2, LIGHT, OI, ORANGE, PINK, SEQ, SKY, VERMILLION,
                    badges, cbar, clicked_index, fmt_n, hint, place_labels, selected_points, show_pick, pct, question,
                    show, style, task, wide)

CAUSE_COL = {"c_late_aircraft": BLUE, "c_carrier": ORANGE, "c_nas": GREEN, "c_weather": SKY, "c_security": PINK}
MEASURES = {"late": ("% departing 15+ min late", 100, "%"), "cancel": ("% cancelled", 100, "%"),
            "avg_dep": ("Average departure delay (min)", 1, " min")}


def x10_tag() -> str:
    return "×10 synthetic counts (stress test)" if st.session_state.get("x10") else ""


def n_badges(df: pd.DataFrame, unit: str, note: str = "") -> None:
    """Sample size, exclusions, aggregation unit and filter caveats shown in every chart header."""
    t = df[["flights", "cancelled", "dep_n", "arr_n"]].sum()
    badges(f"n = {fmt_n(t.flights)} flights",
           f"{fmt_n(t.flights - t.dep_n)} cancelled (no departure) excluded from delay measures",
           f"{fmt_n(t.dep_n - t.arr_n)} diverted (no arrival) excluded from arrival measures"
           if t.dep_n > t.arr_n else "",
           unit, note, x10_tag())


# ============================================================================ SNOWBALL
def snowball(D: dict, A: Slice) -> None:
    question("Does one late flight make the same airplane's next flights late too?")
    task("Discover", "trend of delay along each aircraft's sequence of flights in a day",
         "≈7 M departures ordered by aircraft and day; a sequence pattern is invisible in a table")
    legs_a = A.apply(D["legs"])
    base = total(A.apply(D["cube"], airport=False, hour=False))
    badges(f"n = {fmt_n(legs_a.n.sum())} operated departures, ordered by tail number and day",
           f"{fmt_n(base.flights - legs_a.n.sum())} cancelled flights excluded (no departure; all flights without a "
           "tail number are cancelled ones)",
           "airport & hour filters not applied: a rotation spans airports and hours",
           "unit: share / mean per flight position (8 = 8th or later)", x10_tag())
    c1, c2 = st.columns(2)
    c1.radio("Measure", ["late", "avg"], key="s_metric", horizontal=True,
             format_func={"late": "% departing 15+ min late", "avg": "Average departure delay (min)"}.get)
    c2.radio("Lines", ["all", "first", "airline"], key="s_split", horizontal=True,
             format_func={"all": "All flights", "first": "By how late the plane's first flight was",
                          "airline": "By airline"}.get)
    is_pct = st.session_state.s_metric == "late"
    series = []
    if st.session_state.s_split == "all":
        series.append(("All flights", legs_a.groupby("leg_c")[["n", "dep15", "dep_sum"]].sum(), INK))
    elif st.session_state.s_split == "first":
        fr = A.apply(D["first_vs_rest"])
        for b, col in zip(["On time / early", "1-14 min late", "15-59 min late", "1-3 hours late", "3+ hours late"],
                          [BLUE, SKY, ORANGE, VERMILLION, PINK]):
            g = fr[fr.first_bin == b].groupby("leg_c")[["n", "dep15", "dep_sum"]].sum()
            if g.n.sum() > 0:
                series.append((f"First flight: {b.lower()}", g, col))
    else:
        top = legs_a.groupby("carrier").n.sum().sort_values(ascending=False).index[:6]
        for c, col in zip(top, OI):
            series.append((NAMES.get(c, c), legs_a[legs_a.carrier == c].groupby("leg_c")[["n", "dep15", "dep_sum"]].sum(), col))
    for _, g, _c in series:
        g["y"] = g.dep15 / g.n.replace(0, np.nan) * 100 if is_pct else g.dep_sum / g.n.replace(0, np.nan)
    ys = [g.y.max() for _, g, _c in series if len(g)]
    ytop = max(ys) * 1.15 if ys else 100
    ylo = min([0.0] + [float(g.y.min()) for _, g, _c in series if len(g)])

    def fig_upto(k: int) -> go.Figure:
        fig = go.Figure()
        for name, g, col in series:
            s = g[g.index <= k]
            if not len(s):
                continue
            fig.add_trace(go.Scatter(x=s.index, y=s.y, mode="lines+markers", name=name, line=dict(color=col, width=3),
                                     marker=dict(size=9, color=col, line=dict(color="white", width=1.5)), customdata=s.n,
                                     hovertemplate=name + "<br>flight %{x}: %{y:.1f}" + ("%" if is_pct else " min")
                                                   + "<br>n = %{customdata:,.0f} flights<extra></extra>"))
            fig.add_trace(go.Scatter(x=[s.index[-1]], y=[s.y.iloc[-1]], mode="markers", showlegend=False, hoverinfo="skip",
                                     marker=dict(size=22, color="rgba(0,0,0,0)", line=dict(color=col, width=3))))
        style(fig, height=460, legend=dict(orientation="h", y=-0.24, x=0),
              xaxis=dict(range=[1.6 if st.session_state.s_split == "first" else 0.6, 8.4], dtick=1,
                         title="n-th flight of the same airplane that day (8 = 8 or more)"
                         + (" · lines start at flight 2: flight 1 defines the line" if st.session_state.s_split == "first" else "")),
              yaxis=dict(range=[ylo * 1.1 if ylo < 0 else 0, ytop], title="% departing 15+ min late" if is_pct
                         else "Average departure delay (min)", ticksuffix="%" if is_pct else ""))
        return fig

    hint("Play builds the lines flight by flight; the slider shows the first k flights; hover a point for its n.")
    p1, p2 = st.columns([1, 6])
    play = p1.button("▶ Play", **wide(st.button))
    p2.slider("Show flights up to #", 1, 8, key="s_upto", label_visibility="collapsed")
    ph = st.empty()
    if play:
        for i in range(1, 9):
            ph.plotly_chart(fig_upto(i), config=CONFIG, **wide(st.plotly_chart))
            time.sleep(0.5)
    else:
        ph.plotly_chart(fig_upto(st.session_state.s_upto), config=CONFIG, **wide(st.plotly_chart))

    st.divider()
    question("How much of a late arrival is passed on to the plane's next departure?")
    task("Identify", "relationship between arrival delay, scheduled ground time and the next departure",
         "two binned variables × outcome = a matrix")
    pr = A.apply(D["propagation"])
    badges(f"n = {fmt_n(pr.n.sum())} aircraft turns",
           "turn = previous flight of the plane landed at this airport the same day, positive scheduled ground time",
           "turns where either flight has no delay time (cancelled / diverted) excluded: 52,384 of 5,156,478 in 2024",
           "airport & hour filters not applied", "unit: share of next departures / mean minutes per turn", x10_tag())
    st.radio("Colour shows", ["late", "absorbed"], key="p_metric", horizontal=True,
             format_func={"late": "% of next flights departing 15+ min late",
                          "absorbed": "Minutes of delay absorbed on the ground"}.get)
    late_mode = st.session_state.p_metric == "late"
    order = ["On time / early", "1-14", "15-29", "30-59", "60-119", "120-239", "240+"]
    bo = ["<30", "30-44", "45-59", "60-89", "90-119", "120-179", "180+"]
    hm = pr.groupby(["prev_bin", "buffer_bin"])[["n", "dep15", "absorbed_sum"]].sum().reset_index()
    hm["v"] = hm.dep15 / hm.n.replace(0, np.nan) * 100 if late_mode else hm.absorbed_sum / hm.n.replace(0, np.nan)
    z = hm.pivot(index="prev_bin", columns="buffer_bin", values="v").reindex(index=order, columns=bo)
    nn = hm.pivot(index="prev_bin", columns="buffer_bin", values="n").reindex(index=order, columns=bo)
    unit = "%" if late_mode else " min"
    txt = [[("" if pd.isna(v) else f"{v:.0f}{unit}") for v in row] for row in z.values]
    fig = go.Figure(go.Heatmap(z=z.values, x=bo, y=[f"{o} min late" if o[0].isdigit() else o for o in order],
                               colorscale=SEQ, reversescale=not late_mode, xgap=2, ygap=2,
                               zmin=0 if late_mode else None, zmax=100 if late_mode else None,
                               text=txt, texttemplate="%{text}", customdata=nn.values,
                               hovertemplate="landed %{y} · %{x} min on the ground<br>%{z:.1f}" + unit
                                             + "<br>n = %{customdata:,.0f} turns<extra></extra>",
                               colorbar=cbar("% next flights<br>15+ min late" if late_mode else "minutes absorbed<br>per turn",
                                             "%" if late_mode else "")))
    style(fig, height=430, xaxis=dict(title="Scheduled time on the ground before the next departure (min)", type="category",
                                      showgrid=False),
          yaxis=dict(title="Previous landing", type="category", showgrid=False, autorange="reversed"))
    hint("Hover a cell for its value and number of turns.")
    show(fig, key="prop_hm")

    st.divider()
    question("One airplane, one day: schedule vs. reality")
    task("Lookup", "a single aircraft's day", "concrete example of the aggregate pattern above")
    ex = D["aircraft_days"]
    ex = ex[ex["carrier"].isin(A.car)]
    first_dep = ex.groupby(["tail", "date"])["dep_delay"].transform("first")
    g1, g2, g3 = st.columns([2, 4, 1])
    g1.radio("Day type", ["late", "ontime"], key="g_kind",
             format_func={"late": "First flight left 45+ min late", "ontime": "First flight left on time (≤ 5 min late)"}.get)
    late_k = st.session_state.g_kind == "late"
    pool = ex[(first_dep >= 45) if late_k else (first_dep <= 5)][["tail", "date", "carrier"]]
    pool = pool.drop_duplicates().reset_index(drop=True)
    badges(f"{len(pool)} example aircraft-days for the selected airlines (fixed random sample of 500 aircraft-days "
           "with 4+ flights, stored in the repo; not scaled in the stress test)", "pale = timetable, solid = actual",
           "airport, month, day & hour filters not applied")
    if not len(pool):
        st.info("No example aircraft for the selected airlines.")
        return
    keys = [f"{pool.at[i, 'tail']}|{pool.at[i, 'date']}" for i in range(len(pool))]
    lab = {k: f"{pool.at[i, 'date']} · {NAMES.get(pool.at[i, 'carrier'], pool.at[i, 'carrier'])} · {pool.at[i, 'tail']}"
           for i, k in enumerate(keys)}
    if st.session_state.get("plane") not in lab:
        st.session_state["plane"] = keys[0]
    state.mark_auto("plane", keys[0])  # an automatically chosen aircraft is not written into the link

    def _random() -> None:
        st.session_state["plane"] = keys[int(np.random.randint(len(keys)))]

    g3.button("🎲 Random", on_click=_random, **wide(st.button))
    g2.selectbox("Date · airline · aircraft", keys, key="plane", format_func=lab.get)
    tail_, date_ = st.session_state.plane.split("|")
    day = ex[(ex["tail"] == tail_) & (ex["date"].astype(str) == date_)].sort_values("leg")
    fig, shown = go.Figure(), set()
    for _, r in day.iterrows():
        yl = f"{int(r['leg'])}. {r['origin']} → {r['dest']}"
        fig.add_trace(go.Bar(y=[yl], x=[(r["crs_arr_min"] - r["crs_dep_min"]) % 1440], base=[r["crs_dep_min"]],
                             orientation="h", width=0.7, marker=dict(color="rgba(0,114,178,0.15)", line=dict(color=BLUE, width=1)),
                             name="Scheduled", legendgroup="s", showlegend="s" not in shown,
                             hovertemplate=f"{yl}<br>scheduled departure {int(r['crs_dep_min'] // 60):02d}:"
                                           f"{int(r['crs_dep_min'] % 60):02d}<extra></extra>"))
        shown.add("s")
        if r["cancelled"] == 1 or pd.isna(r["dep_delay"]):
            continue
        arr = r["arr_delay"] if not pd.isna(r["arr_delay"]) else r["dep_delay"]
        a0, a1 = r["crs_dep_min"] + r["dep_delay"], r["crs_arr_min"] + arr
        late = r["dep_delay"] >= 15
        grp = "late" if late else "ok"
        fig.add_trace(go.Bar(y=[yl], x=[(a1 - a0) % 1440], base=[a0], orientation="h", width=0.35,
                             marker=dict(color=VERMILLION if late else GREEN),
                             name="Actual: left 15+ min late" if late else "Actual: on time", legendgroup=grp,
                             showlegend=grp not in shown,
                             hovertemplate=f"{yl}<br>left {r['dep_delay']:.0f} min late · landed {arr:.0f} min late"
                                           f"<br>delay due to late incoming plane: "
                                           f"{0 if pd.isna(r['c_late_aircraft']) else r['c_late_aircraft']:.0f} min<extra></extra>"))
        shown.add(grp)
    lo = int(max(0, (day["crs_dep_min"].min() - 60) // 60 * 60))
    hi = int(min(1560, (day["crs_arr_min"].max() + day["arr_delay"].fillna(0).max() + 90) // 60 * 60 + 60))
    ticks = list(range(lo, hi + 1, 120))
    style(fig, height=140 + 52 * len(day), barmode="overlay", legend=dict(orientation="h", y=1.12),
          xaxis=dict(range=[lo, hi], tickvals=ticks, ticktext=[f"{(v // 60) % 24:02d}:00" for v in ticks], title="Local time"),
          yaxis=dict(autorange="reversed", type="category"))
    show(fig, key="gantt")


# ============================================================================ RELIABILITY
XOPT = {"avg_arr": ("Average arrival delay (min)", 1), "cancel": ("Cancelled (%)", 100),
        "recovery": ("Minutes made up in the air", 1), "flights": ("Flights operated", 1)}
COPT = {"cancel": ("Cancelled (%)", 100), "avg_arr": ("Average arrival delay (min)", 1), "none": ("One colour", 1)}
RANKS = {"avg_arr": ("Average arrival delay", True), "arr_ge15": ("% arriving 15+ min late", True),
         "arr_ge60": ("% arriving 60+ min late", True), "arr_ge180": ("% arriving 180+ min late", True),
         "cancel": ("% cancelled", True), "recovery": ("Minutes made up in the air", False)}


def reliability(cube: pd.DataFrame, TOT: pd.Series) -> None:
    question("Which airline is reliable, and does the answer depend on how you measure it?")
    task("Compare", "airlines on delay, lateness-threshold and cancellation measures",
         "4 quantitative + 1 categorical attribute at once; outliers pop out")
    cr = rates(cube.groupby("carrier")[SUMS].sum())
    cr = cr[cr.flights >= 200]
    n_badges(cube, "unit: share of arriving flights per airline")
    if len(cr) == 0:
        st.info("Not enough flights for this selection.")
        return
    a1, a2, a3 = st.columns([3, 3, 2])
    a1.selectbox("Horizontal axis", list(XOPT), key="rel_x", format_func=lambda k: XOPT[k][0])
    a2.select_slider("Vertical axis: % of flights arriving at least … minutes late", [15, 30, 60, 120, 180], key="rel_thr")
    a3.selectbox("Colour", list(COPT), key="rel_c", format_func=lambda k: COPT[k][0])
    xcol = st.session_state.rel_x
    xm = XOPT[xcol][1]
    ccol, cm = st.session_state.rel_c, COPT[st.session_state.rel_c][1]
    thr = st.session_state.rel_thr
    ycol = f"arr_ge{thr}"
    opts = [""] + list(cr.index)
    if st.session_state.get("hl") not in opts:
        st.session_state["hl"] = ""
    st.selectbox("Highlight airline (or click a bubble)", opts, key="hl",
                 format_func=lambda c: "None" if not c else NAMES.get(c, c))
    hl = st.session_state.hl
    order = list(cr.index)

    def _pick(i: int) -> None:
        if i < len(order):
            st.session_state["hl"] = order[i]

    xs, ys = (cr[xcol] * xm).to_numpy(float), (cr[ycol] * 100).to_numpy(float)
    size = 14 + 46 * np.sqrt(cr.flights / cr.flights.max()).to_numpy(float)
    xspan = max(xs.max() - xs.min(), 1e-9)
    x0, x1 = xs.min() - 0.12 * xspan, xs.max() + 0.12 * xspan
    y1 = ys.max() * 1.18 if ys.max() > 0 else 1
    # label placement in screen pixels of the plot area (assumed ~820 x 440 px at the default layout)
    W, H = 820.0, 440.0
    pxs, pys = (xs - x0) / (x1 - x0) * W, H - ys / y1 * H
    names = [NAMES.get(c, c) for c in cr.index]
    offs = place_labels(list(pxs), list(pys), list(size / 2), names, W, H)
    fig = go.Figure(go.Scatter(
        x=xs, y=ys, mode="markers", text=names,
        marker=dict(size=size,
                    color=(cr[ccol] * cm) if ccol != "none" else BLUE, colorscale=SEQ if ccol != "none" else None,
                    showscale=ccol != "none",
                    colorbar=cbar(COPT[ccol][0].replace(" (", "<br>("), "%" if cm == 100 else "") if ccol != "none" else None,
                    line=dict(color=[VERMILLION if c == hl else "white" for c in cr.index],
                              width=[4 if c == hl else 1.5 for c in cr.index]), opacity=0.9),
        customdata=np.c_[cr.flights, cr.avg_arr, cr.cancel * 100, cr.arr_ge15 * 100],
        hovertemplate="<b>%{text}</b><br>n = %{customdata[0]:,.0f} flights<br>arrived " + str(thr)
                      + "+ min late: %{y:.1f}%<br>arrived 15+ min late: %{customdata[3]:.1f}%"
                      "<br>average arrival delay: %{customdata[1]:.1f} min<br>cancelled: %{customdata[2]:.2f}%<extra></extra>"))
    for i, (dx, dy) in enumerate(offs):
        far = (dx * dx + dy * dy) ** 0.5 > size[i] / 2 + 20
        fig.add_annotation(x=xs[i], y=ys[i], text=f"<b>{names[i]}</b>" if cr.index[i] == hl else names[i],
                           ax=dx, ay=dy, showarrow=True, arrowhead=0, arrowwidth=1,
                           arrowcolor=GREY if far else "rgba(0,0,0,0)", standoff=size[i] / 2,
                           font=dict(size=12, color=VERMILLION if cr.index[i] == hl else INK),
                           bgcolor="rgba(255,255,255,0.75)")
    fig.add_hline(y=TOT[ycol] * 100, line=dict(color=GREY, dash="dot"), annotation_text="all selected airlines",
                  annotation_position="top left", annotation_font_color=INK2)
    fig.add_vline(x=TOT[xcol] * xm, line=dict(color=GREY, dash="dot"))
    style(fig, height=540, xaxis=dict(title=XOPT[xcol][0], range=[x0, x1]),
          yaxis=dict(title=f"Arrived {thr}+ minutes late (%)", ticksuffix="%", range=[0, y1]))
    hint("Click a bubble (or use the list) to highlight an airline in both charts · bubble area = flights operated · "
         "dotted lines = all selected airlines.")
    show_pick(fig, "rel", _pick)

    st.divider()
    question("Same airlines, two rankings")
    task("Compare", "rank order of airlines under two measures", "rank changes are visible as crossing lines")
    badges(f"{len(cr)} airlines with 200+ flights in the selection", "rank 1 = best on that measure", x10_tag())
    b1, b2 = st.columns(2)
    b1.selectbox("Left ranking (1 = best)", list(RANKS), key="rk_l", format_func=lambda k: RANKS[k][0])
    b2.selectbox("Right ranking (1 = best)", list(RANKS), key="rk_r", format_func=lambda k: RANKS[k][0])
    lm, rm = st.session_state.rk_l, st.session_state.rk_r
    rl = cr[lm].rank(ascending=RANKS[lm][1], method="first").astype(int)
    rr = cr[rm].rank(ascending=RANKS[rm][1], method="first").astype(int)
    fig = go.Figure()
    for c in cr.index:
        moved = abs(rl[c] - rr[c]) >= 3
        col = VERMILLION if c == hl else (ORANGE if moved else "#c5ced8")
        fig.add_trace(go.Scatter(x=[RANKS[lm][0], RANKS[rm][0] + " "], y=[rl[c], rr[c]], mode="lines+markers+text",
                                 text=[f"{NAMES.get(c, c)}  ", f"  {NAMES.get(c, c)}"],
                                 textposition=["middle left", "middle right"],
                                 line=dict(color=col, width=5 if c == hl else (3.5 if moved else 2)),
                                 marker=dict(size=11, color=col), showlegend=False,
                                 textfont=dict(color=INK if (moved or c == hl) else INK2),
                                 hovertemplate=f"{NAMES.get(c, c)}: #{rl[c]} → #{rr[c]}<extra></extra>"))
    hint("Light-orange line = airline moves 3+ ranks between the two measures · thick dark-orange line = highlighted "
         "airline · hover a line.")
    style(fig, height=max(320, 34 * len(cr) + 70), margin=dict(l=40, r=40, t=30, b=20),
          yaxis=dict(range=[len(cr) + 0.6, 0.4], dtick=1, title="Rank", showgrid=False),
          xaxis=dict(showgrid=False, type="category", range=[-0.75, 1.75], side="top"))
    show(fig, key="slope")


# ============================================================================ WHEN
def when(cube: pd.DataFrame, TOT: pd.Series, AIRPORTS: list) -> None:
    question("When is the risk of a delay highest?")
    task("Locate", "extremes over departure hour × a second dimension", "24 × N values; a colour matrix shows the pattern at once")
    n_badges(cube, "unit: 1-hour departure bins (cells with < 30 flights hidden)")
    w1, w2 = st.columns(2)
    w1.radio("Rows", ["dow", "month", "carrier", "origin40"], key="w_rows", horizontal=True,
             format_func={"dow": "Day of week", "month": "Month", "carrier": "Airline", "origin40": "Airport (top 20)"}.get)
    w2.radio("Measure", list(MEASURES), key="w_m", horizontal=True, format_func=lambda k: MEASURES[k][0])
    rk, mk = st.session_state.w_rows, st.session_state.w_m
    lab_m, mul, unit = MEASURES[mk]
    base = cube if rk != "origin40" else cube[cube.origin40.isin(AIRPORTS[:20])]
    hm = rates(base.groupby([rk, "dep_hour"])[SUMS].sum()).reset_index()
    hm = hm[hm.flights >= 30]
    if not len(hm):
        st.info("Not enough flights for this selection.")
        return
    if rk == "dow":
        ridx = [d for d in DOW if d in set(hm[rk])]
        rlab = [DOW[d] for d in ridx]
    elif rk == "month":
        ridx = sorted(hm[rk].unique())
        rlab = [MONTHS[m - 1] for m in ridx]
    else:
        ridx = [r for r in rates(base.groupby(rk)[SUMS].sum()).sort_values(mk).index if r in set(hm[rk])]
        rlab = [NAMES.get(r, r) for r in ridx] if rk == "carrier" else list(ridx)
    zz = hm.pivot(index=rk, columns="dep_hour", values=mk).reindex(index=ridx)
    nz = hm.pivot(index=rk, columns="dep_hour", values="flights").reindex(index=ridx, columns=zz.columns)
    xlab = [f"{h:02d}:00" for h in zz.columns]
    fig = go.Figure(go.Heatmap(z=zz.values * mul, x=xlab, y=rlab, colorscale=SEQ, xgap=1.5, ygap=1.5, hoverinfo="skip",
                               colorbar=cbar({"late": "% departing<br>15+ min late", "cancel": "% cancelled",
                                              "avg_dep": "average departure<br>delay (min)"}[mk],
                                             "%" if mul == 100 else "")))
    gx, gy = np.meshgrid(range(len(xlab)), range(len(rlab)))
    fig.add_trace(go.Scatter(x=[xlab[i] for i in gx.ravel()], y=[rlab[j] for j in gy.ravel()], mode="markers",
                             marker=dict(size=22, symbol="square", color="rgba(0,0,0,0)"), showlegend=False,
                             customdata=np.c_[(zz.values * mul).ravel(), nz.values.ravel()],
                             hovertemplate="%{y} · %{x}<br>" + lab_m + ": %{customdata[0]:.1f}"
                                           "<br>n = %{customdata[1]:,.0f} flights<extra></extra>"))
    hint("Click a cell for its numbers and the best airline in that slot · hover for n.")
    style(fig, height=max(380, 26 * len(ridx) + 120), xaxis=dict(title="Scheduled departure hour", showgrid=False),
          yaxis=dict(showgrid=False, autorange="reversed", type="category"))
    cols_ = list(zz.columns)
    cur = st.session_state.get("w_cell") or ""
    if "|" in cur:
        cr_, ch_ = cur.split("|")
        rmatch = [i for i, r in enumerate(ridx) if str(r) == cr_]
        if rmatch and ch_.isdigit() and int(ch_) in cols_:
            fig.add_trace(go.Scatter(x=[f"{int(ch_):02d}:00"], y=[rlab[rmatch[0]]], mode="markers", hoverinfo="skip",
                                     showlegend=False, marker=dict(symbol="square-open", size=26, color=VERMILLION,
                                                                   line=dict(width=3, color=VERMILLION))))

    def _cell(k: int) -> None:
        if k < len(ridx) * len(xlab):
            st.session_state["w_cell"] = f"{ridx[k // len(xlab)]}|{cols_[k % len(xlab)]}"

    show_pick(fig, "when", _cell, curve=1)
    cell = st.session_state.get("w_cell") or ""
    if "|" in cell:
        r_raw, h_raw = cell.split("|")
        try:
            r_val = type(ridx[0])(r_raw) if not isinstance(ridx[0], str) else r_raw
            sub = base[(base[rk] == r_val) & (base.dep_hour == int(h_raw))]
            c = total(sub)
            if c.flights > 0:
                name = DOW.get(r_val) if rk == "dow" else (MONTHS[int(r_val) - 1] if rk == "month" else NAMES.get(r_val, r_val))
                m = st.columns(5)
                m[0].metric("Selected cell", f"{name} · {int(h_raw):02d}:00")
                m[1].metric("Flights (n)", fmt_n(c.flights))
                m[2].metric("Departed 15+ min late", pct(c.late, 1), f"{(c.late - TOT.late) * 100:+.1f} pts vs all",
                            delta_color="inverse")
                m[3].metric("Cancelled", pct(c.cancel, 2), f"{(c.cancel - TOT.cancel) * 100:+.2f} pts", delta_color="inverse")
                sl = rates(sub.groupby("carrier")[SUMS].sum())
                sl = sl[sl.flights >= 30]
                if len(sl) >= 2 and rk != "carrier":
                    m[4].metric("Lowest % late airline here (30+ flights)",
                                f"{NAMES.get(sl.late.idxmin(), '')} · {pct(sl.late.min(), 1)}")
        except (ValueError, IndexError, KeyError):
            pass


# ============================================================================ CAUSES
def causes(cube: pd.DataFrame, D: dict, A: Slice, AIRPORTS: list) -> None:
    question("What are delays made of?")
    task("Summarize", "part-to-whole composition of delay minutes by cause", "5 parts × up to 24 groups")
    n_badges(cube, "unit: delay minutes of flights arriving 15+ min late (BTS reports causes only for these)")
    x1, x2 = st.columns(2)
    x1.radio("Split by", ["dep_hour", "month", "season", "dow", "carrier", "origin40"], key="c_by", horizontal=True,
             format_func={"dep_hour": "Hour of day", "month": "Month", "season": "Season", "dow": "Day of week",
                          "carrier": "Airline", "origin40": "Airport (top 20)"}.get)
    x2.radio("Bar height", ["share", "per_flight", "hours"], key="c_norm", horizontal=True,
             format_func={"share": "% of delay minutes", "per_flight": "Delay minutes per flight",
                          "hours": "Total delay (hours)"}.get)
    key, norm = st.session_state.c_by, st.session_state.c_norm
    badges({"share": "bar = 100% of the group's cause minutes",
            "per_flight": "bar = cause minutes ÷ all scheduled flights in the group (on-time and cancelled included)",
            "hours": "bar = sum of cause minutes ÷ 60"}[norm],
           "groups with < 100 flights hidden")
    cdf = cube.copy()
    cdf["season"] = cdf.month.map(SEASON)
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
    for c_, nm in CAUSES.items():
        if norm == "share":
            y, fmt = g[c_] / tt * 100, ": %{y:.1f}%"
        elif norm == "per_flight":
            y, fmt = g[c_] / g.flights, ": %{y:.1f} min per flight"
        else:
            y, fmt = g[c_] / 60, ": %{y:,.0f} hours"
        fig.add_trace(go.Bar(x=xl, y=y, name=nm, marker=dict(color=CAUSE_COL[c_], line=dict(color="white", width=0.8)),
                             hovertemplate="%{x} · " + nm + fmt + "<extra></extra>"))
    hint("Click a cause in the legend to hide it · hover a segment for its value.")
    style(fig, barmode="stack", height=480, legend=dict(orientation="h", y=1.15),
          yaxis=dict(title={"share": "% of delay minutes", "per_flight": "Delay minutes per flight",
                            "hours": "Total delay (hours)"}[norm], ticksuffix="%" if norm == "share" else ""),
          xaxis=dict(type="category"))
    show(fig, key="causes")

    st.divider()
    question("Which choice changes your risk the most?")
    task("Compare", "range (best → worst value) of five factors", "a dumbbell shows spread per factor on one scale")
    st.radio("Risk measure", list(MEASURES), key="f_m", horizontal=True, format_func=lambda k: MEASURES[k][0])
    fk = st.session_state.f_m
    lab_m, fmul, unit = MEASURES[fk]
    n_badges(cube, "unit: " + lab_m, "values with < max(300 flights, 0.5% of the selection) excluded")
    rows = []
    for fname, col, fmt in [("Departure hour", "dep_hour", lambda v: f"{int(v):02d}:00"),
                            ("Month", "month", lambda v: MONTHS[int(v) - 1]),
                            ("Airline", "carrier", lambda v: NAMES.get(v, v)),
                            ("Day of week", "dow", lambda v: DOW[int(v)]),
                            ("Departure airport", "origin40", str)]:
        bb = cube[cube.origin40 != "Other"] if col == "origin40" else cube
        r_ = rates(bb.groupby(col)[SUMS].sum())
        r_ = r_[r_.flights >= max(300, r_.flights.sum() * 0.005)]
        if len(r_) >= 2:
            rows.append((fname, r_[fk].min() * fmul, r_[fk].max() * fmul, fmt(r_[fk].idxmin()), fmt(r_[fk].idxmax())))
    fx = pd.DataFrame(rows, columns=["f", "lo", "hi", "best", "worst"])
    if len(fx):
        fx = fx.assign(span=fx.hi - fx.lo).sort_values("span")
        fig = go.Figure()
        for r in fx.itertuples():
            fig.add_trace(go.Scatter(x=[r.lo, r.hi], y=[r.f, r.f], mode="lines", line=dict(color=LIGHT, width=10),
                                     hoverinfo="skip", showlegend=False))
        vfmt = (lambda v: f"{v:.1f}%") if fmul == 100 else (lambda v: f"{v:.1f} min")
        fig.add_trace(go.Scatter(x=fx.lo, y=fx.f, mode="markers+text", name="Best value",
                                 text=[f"{b} · {vfmt(v)}" for b, v in zip(fx.best, fx.lo)],
                                 textposition="bottom center", marker=dict(size=17, color=BLUE, line=dict(color="white", width=2)),
                                 hovertemplate="%{y}: best = %{text}<extra></extra>"))
        fig.add_trace(go.Scatter(x=fx.hi, y=fx.f, mode="markers+text", name="Worst value",
                                 text=[f"{w} · {vfmt(v)}" for w, v in zip(fx.worst, fx.hi)],
                                 textposition="bottom center", marker=dict(size=17, color=VERMILLION, line=dict(color="white", width=2)),
                                 hovertemplate="%{y}: worst = %{text}<extra></extra>"))
        style(fig, height=420, xaxis=dict(title=lab_m, ticksuffix="%" if fmul == 100 else "",
                                          range=[0, fx.hi.max() * 1.12]),
              yaxis=dict(type="category"), legend=dict(orientation="h", y=1.12))
        show(fig, key="factors")

    st.divider()
    question("Does bad weather at the airport delay departures?")
    task("Correlate", "weather condition at departure hour with delay/cancellation", "frequency vs. severity trade-off")
    st.radio("Vertical axis", list(MEASURES), key="wx_y", horizontal=True, format_func=lambda k: MEASURES[k][0])
    wd = A.apply(D["weather"], airport=False)
    if A.ap in set(wd.origin.unique()):
        wd = wd[wd.origin == A.ap]
    wc = wd.groupby("condition")[["flights", "cancelled", "dep_n", "dep15", "dep_sum"]].sum()
    badges(f"n = {fmt_n(wc.flights.sum())} flights from ATL DFW ORD DEN CLT LAX PHX LAS MCO LGA"
           + (f" (only {A.ap})" if A.ap in set(D["weather"].origin.unique()) else ""),
           "weather = most severe ASOS observation in the departure hour (local time)",
           "hour filter not applied (table has no hour dimension); airport filter applies only to these 10",
           "cancelled flights counted in % cancelled, excluded from delay measures", x10_tag())
    if not len(wc):
        return
    wc["late"] = wc.dep15 / wc.dep_n.replace(0, np.nan) * 100
    wc["cancel"] = wc.cancelled / wc.flights * 100
    wc["avg_dep"] = wc.dep_sum / wc.dep_n.replace(0, np.nan)
    wc["share"] = wc.flights / wc.flights.sum() * 100
    yk = st.session_state.wx_y
    fig = go.Figure(go.Scatter(
        x=wc.share, y=wc[yk], mode="markers+text", text=wc.index, textposition="top center",
        marker=dict(size=16 + 50 * np.sqrt(wc.flights / wc.flights.max()), color=OI[:len(wc)],
                    line=dict(color="white", width=2), opacity=0.9),
        customdata=np.c_[wc.flights, wc.late, wc.cancel],
        hovertemplate="<b>%{text}</b><br>%{x:.2f}% of departures<br>n = %{customdata[0]:,.0f} departures"
                      "<br>15+ min late: %{customdata[1]:.1f}%<br>cancelled: %{customdata[2]:.2f}%<extra></extra>"))
    style(fig, height=470, showlegend=False,
          xaxis=dict(type="log", title="How often this weather occurs (% of departures, log scale)",
                     tickvals=[0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100],
                     ticktext=["0.1%", "0.2%", "0.5%", "1%", "2%", "5%", "10%", "20%", "50%", "100%"]),
          yaxis=dict(title=MEASURES[yk][0], ticksuffix="%" if yk != "avg_dep" else "", rangemode="tozero"))
    hint("Bubble area = flights · horizontal axis is logarithmic · hover for n.")
    show(fig, key="wx")


# ============================================================================ AIRPORTS & ROUTES
def airports(D: dict, A: Slice, CUBE: pd.DataFrame) -> None:
    question("Where do delays start?")
    task("Locate", "spatial distribution of delay over the 40 busiest airports", "geography is the natural key for airports")
    st.radio("Colour shows", list(MEASURES), key="map_m", horizontal=True, format_func=lambda k: MEASURES[k][0])
    ak = st.session_state.map_m
    lab_m, amul, unit = MEASURES[ak]
    base = A.apply(CUBE, airport=False)
    apd = rates(base[base.origin40.isin(list(COORDS))].groupby("origin40")[SUMS].sum())
    apd = apd[apd.flights >= 100]
    n_badges(base[base.origin40.isin(list(COORDS))], "unit: departing flights per airport",
             "40 busiest airports; airport filter not applied here (all 40 shown)")
    if len(apd):
        # label an airport only if no busier labelled airport is within ~2.2 degrees (avoids NYC / DC clusters)
        labelled = []
        for a in apd.sort_values("flights", ascending=False).index:
            la, lo = COORDS[a]
            if all((la - COORDS[b][0]) ** 2 + (lo - COORDS[b][1]) ** 2 > 2.2 ** 2 for b in labelled):
                labelled.append(a)
        # put each label on the side that has no neighbouring airport within ~2.5 degrees
        def side(a: str) -> str:
            la, lo = COORDS[a]
            near = [COORDS[b] for b in apd.index if b != a and (COORDS[b][0] - la) ** 2 + (COORDS[b][1] - lo) ** 2 < 2.5 ** 2]
            for pos, ok in (("top center", lambda q: q[0] <= la), ("bottom center", lambda q: q[0] >= la),
                            ("middle left", lambda q: q[1] >= lo), ("middle right", lambda q: q[1] <= lo)):
                if all(ok(q) for q in near):
                    return pos
            return "top center"

        fig = go.Figure(go.Scattergeo(
            lat=[COORDS[a][0] for a in apd.index], lon=[COORDS[a][1] for a in apd.index],
            text=[a if a in labelled else "" for a in apd.index], hovertext=list(apd.index),
            mode="markers+text", textposition=[side(a) for a in apd.index], textfont=dict(size=10, color=INK),
            marker=dict(size=8 + 34 * np.sqrt(apd.flights / apd.flights.max()), color=apd[ak] * amul, colorscale=SEQ,
                        line=dict(color="white", width=1), opacity=0.9,
                        colorbar=cbar({"late": "% departing<br>15+ min late", "cancel": "% cancelled",
                                       "avg_dep": "average departure<br>delay (min)"}[ak], "%" if amul == 100 else "")),
            customdata=np.c_[apd.flights, apd.late * 100, apd.cancel * 100, apd.avg_dep],
            hovertemplate="<b>%{hovertext}</b><br>n = %{customdata[0]:,.0f} flights<br>15+ min late: %{customdata[1]:.1f}%"
                          "<br>cancelled: %{customdata[2]:.2f}%<br>average delay: %{customdata[3]:.1f} min<extra></extra>"))
        fig.update_geos(scope="usa", showland=True, landcolor="#f3f4f6", showlakes=False, subunitcolor="#d7dbe0")
        fig.update_layout(height=520, margin=dict(l=0, r=0, t=10, b=0), font=dict(family="Inter, Arial, sans-serif"))
        hint("Hover any airport for its numbers (labels hidden where airports overlap, e.g. NYC, DC) · "
             "bubble area = flights · map zoom by scrolling is off.")
        show(fig, key="map")

    st.divider()
    question("Which airline should I take on my route?")
    task("Lookup + Compare", "airlines on one origin → destination route", "direct comparison with a route-average reference")
    rt = A.apply(D["routes"])
    org = rt.groupby("origin").flights.sum().sort_values(ascending=False).index.tolist()
    if not org:
        st.info("No routes for the current filters.")
        return
    if st.session_state.r_o not in org:
        st.session_state.r_o = org[0]
        state.mark_auto("r_o", org[0])
    r1, r2, r3 = st.columns([2, 2, 3])
    r1.selectbox("From", org, key="r_o")
    dests = rt[rt.origin == st.session_state.r_o].groupby("dest").flights.sum().sort_values(ascending=False).index.tolist()
    if st.session_state.r_d not in dests:
        st.session_state.r_d = dests[0]
        state.mark_auto("r_d", dests[0])
    r2.selectbox("To", dests, key="r_d")
    RM = {"arr_ge15": ("% arriving 15+ min late", 100), "cancel": ("% cancelled", 100),
          "avg_arr": ("Average arrival delay (min)", 1)}
    r3.radio("Measure", list(RM), key="r_m", horizontal=True, format_func=lambda k: RM[k][0])
    o, d_, rk_ = st.session_state.r_o, st.session_state.r_d, st.session_state.r_m
    rmul = RM[rk_][1]
    rd = rt[(rt.origin == o) & (rt.dest == d_)]
    rr = rates(rd.groupby("carrier")[SUMS].sum())
    rr = rr[rr.flights >= 10].sort_values(rk_)
    n_badges(rd, "unit: flights on this route per airline",
             "routes = 300 busiest origin–destination pairs; airlines with < 10 flights hidden; "
             "airport & hour filters not applied")
    if not len(rr):
        st.info("No flights on this route for the current filters.")
        return
    allr = total(rd)
    fig = go.Figure(go.Bar(y=[NAMES.get(c, c) for c in rr.index], x=rr[rk_] * rmul, orientation="h", marker=dict(color=BLUE),
                           text=[f"{v * rmul:.1f}{'%' if rmul == 100 else ' min'}  (n = {int(n):,})"
                                 for v, n in zip(rr[rk_], rr.flights)], textposition="auto", cliponaxis=False,
                           insidetextanchor="end", insidetextfont=dict(color="white"), outsidetextfont=dict(color=INK),
                           customdata=np.c_[rr.flights, rr.arr_ge15 * 100, rr.cancel * 100],
                           hovertemplate="%{y}<br>n = %{customdata[0]:,.0f} flights<br>15+ min late: %{customdata[1]:.1f}%"
                                         "<br>cancelled: %{customdata[2]:.2f}%<extra></extra>"))
    fig.add_vline(x=allr[rk_] * rmul, line=dict(color=GREY, dash="dot"), layer="below",
                  annotation_text=f"route average {allr[rk_] * rmul:.1f}{'%' if rmul == 100 else ' min'}",
                  annotation_position="top", annotation_font_color=INK2)
    style(fig, height=max(240, 60 * len(rr) + 90), title=f"{o} → {d_}",
          xaxis=dict(title=RM[rk_][0], ticksuffix="%" if rmul == 100 else "",
                     range=[min(0, float(rr[rk_].min() * rmul) * 1.3), float(rr[rk_].max() * rmul) * 1.3]),
          yaxis=dict(autorange="reversed"), margin=dict(l=90, r=40, t=50, b=50))
    show(fig, key="route")


# ============================================================================ CALENDAR
def calendar(D: dict, A: Slice) -> None:
    question("Which days of 2024 broke the system?")
    task("Identify", "temporal outliers (single days) per airline", "366 days at once; a calendar keeps weekday rhythm")
    u1, u2 = st.columns(2)
    u1.radio("Colour shows", ["cancel", "late", "z"], key="cal_m", horizontal=True,
             format_func={"cancel": "% cancelled", "late": "% departing 15+ min late",
                          "z": "Unusual for this airline (std. deviations)"}.get)
    opts = ["all"] + list(A.car)
    if st.session_state.cal_who not in opts:
        st.session_state.cal_who = "all"
    u2.selectbox("Airlines", opts, key="cal_who", format_func=lambda c: "All selected airlines" if c == "all" else NAMES.get(c, c))
    who = st.session_state.cal_who
    dl0 = D["daily"][D["daily"].carrier.isin(A.car if who == "all" else [who])]
    badges(f"n = {fmt_n(dl0.flights.sum())} flights", "only the airline filter applies (whole year shown)",
           "unit: one day", x10_tag())
    dl = dl0.groupby("date")[["flights", "cancelled", "dep_n", "dep15"]].sum().reindex(pd.date_range("2024-01-01", "2024-12-31"))
    um = st.session_state.cal_m
    if um == "z":
        r_ = dl.dep15 / dl.dep_n
        dl["v"] = (r_ - r_.mean()) / r_.std()
        cs, zmid, suf, cbt = DIV, 0, "", "% late vs this<br>selection's mean<br>(std. dev.)"
    else:
        dl["v"] = (dl.cancelled / dl.flights if um == "cancel" else dl.dep15 / dl.dep_n) * 100
        cs, zmid, suf, cbt = SEQ, None, "%", "% cancelled" if um == "cancel" else "% departing<br>15+ min late"
    wk = ((dl.index - pd.Timestamp("2023-12-31")).days // 7)
    dw = (dl.index.dayofweek + 1) % 7
    fig = go.Figure(go.Heatmap(x=wk, y=dw, z=dl.v, colorscale=cs, zmid=zmid, xgap=2, ygap=2, hoverinfo="skip",
                               colorbar=cbar(cbt, suf)))
    fig.add_trace(go.Scatter(x=wk, y=dw, mode="markers", marker=dict(size=14, symbol="square", color="rgba(0,0,0,0)"),
                             showlegend=False, customdata=np.c_[dl.index.strftime("%a %d %b %Y"), dl.v.round(1), dl.flights.fillna(0)],
                             hovertemplate="%{customdata[0]}<br>%{customdata[1]}" + suf + "<br>n = %{customdata[2]:,.0f} flights<extra></extra>"))
    mt = [((pd.Timestamp(2024, m, 1) - pd.Timestamp("2023-12-31")).days // 7) for m in range(1, 13)]
    hint("Click a day to compare airlines on that day (below) · hover for the date and n.")
    style(fig, height=300, margin=dict(l=55, r=25, t=20, b=40), xaxis=dict(tickvals=mt, ticktext=MONTHS, showgrid=False),
          yaxis=dict(tickvals=list(range(7)), ticktext=["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
                     autorange="reversed", showgrid=False))
    days_ = list(dl.index.strftime("%Y-%m-%d"))
    if st.session_state.cal_day in days_:
        k0 = days_.index(st.session_state.cal_day)
        fig.add_trace(go.Scatter(x=[wk[k0]], y=[dw[k0]], mode="markers", hoverinfo="skip", showlegend=False,
                                 marker=dict(symbol="square-open", size=17, color=VERMILLION, line=dict(width=3, color=VERMILLION))))

    def _day(k: int) -> None:
        if k < len(days_):
            st.session_state["cal_day"] = days_[k]

    show_pick(fig, "cal", _day, curve=1)
    day = pd.Timestamp(st.session_state.cal_day)
    one = D["daily"][(D["daily"].date == day) & D["daily"].carrier.isin(A.car)].copy()
    if len(one):
        one["c"] = one.cancelled / one.flights * 100
        one["l"] = one.dep15 / one.dep_n.replace(0, np.nan) * 100
        one = one.sort_values("c", ascending=False)
        fig = go.Figure()
        fig.add_trace(go.Bar(y=[NAMES.get(c, c) for c in one.carrier], x=one.l, orientation="h", name="Departed 15+ min late",
                             marker=dict(color=BLUE), customdata=one.flights, text=[f"{v:.0f}%" for v in one.l],
                             textposition="outside", cliponaxis=False,
                             hovertemplate="%{y}: %{x:.1f}% late<br>n = %{customdata:,.0f} flights<extra></extra>"))
        fig.add_trace(go.Bar(y=[NAMES.get(c, c) for c in one.carrier], x=one.c, orientation="h", name="Cancelled",
                             marker=dict(color=VERMILLION), customdata=one.flights, text=[f"{v:.0f}%" for v in one.c],
                             textposition="outside", cliponaxis=False,
                             hovertemplate="%{y}: %{x:.1f}% cancelled<br>n = %{customdata:,.0f} flights<extra></extra>"))
        badges(f"n = {fmt_n(one.flights.sum())} flights on {day:%d %b %Y}", "unit: % of each airline's flights that day",
               "all airlines of slice A (the calendar's airline choice does not filter this chart)",
               "% late excludes that day's cancelled flights", x10_tag())
        style(fig, height=max(340, 38 * len(one) + 140), barmode="group", title=f"{day:%A %d %B %Y}",
              xaxis=dict(ticksuffix="%", title="% of that airline's flights that day", range=[0, 108], side="top"),
              yaxis=dict(autorange="reversed"), legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0.35),
              margin=dict(l=90, r=25, t=90, b=20))
        show(fig, key="day")


# ============================================================================ COMPARATOR (A vs B)
def compare(D: dict, A: Slice, B: Slice, CUBE: pd.DataFrame) -> None:
    question("Slice comparator: A vs. B")
    task("Compare", "two filter slices on the same scales", "verification: any claim can be re-checked against another period or cohort")
    st.caption("A = the filters in the sidebar. B = the filters below. Both are stored in the link.")
    with st.container(border=True):
        b1, b2, b3 = st.columns(3)
        b1.multiselect("B · airlines", sorted(NAMES, key=NAMES.get), key="b_car", format_func=lambda c: f"{NAMES[c]} ({c})")
        b2.selectbox("B · departure airport", st.session_state["_airport_opts"], key="b_ap")
        with b3:
            state.range_widget(st.select_slider, "B · months", "b_m", options=list(range(1, 13)), format_func=lambda m: MONTHS[m - 1])
        b4, b5 = st.columns([2, 1])
        b4.multiselect("B · days of the week", list(DOW), key="b_dow", format_func=lambda d: DOW[d])
        with b5:
            state.range_widget(st.slider, "B · departure hour", "b_h", min_value=0, max_value=23, format="%d:00")
    if not B.car or not B.dows:
        st.warning("Slice B needs at least one airline and one day.")
        return
    ca, cb = A.apply(CUBE), B.apply(CUBE)
    ta, tb = total(ca), total(cb)
    st.markdown(f"<div class='filters'><b style='color:{A_COL}'>A</b> = {describe(A)} · n = {fmt_n(ta.flights)}<br>"
                f"<b style='color:{B_COL}'>B</b> = {describe(B)} · n = {fmt_n(tb.flights)}</div>", unsafe_allow_html=True)
    badges("delay measures exclude cancelled flights; arrival measures also exclude diverted flights",
           "hour curve: hours with < 30 flights hidden", "snowball curve: airport & hour filters not applied",
           "causes: share of delay minutes of flights arriving 15+ min late", x10_tag())
    rows = [("Flights (n)", ta.flights, tb.flights, "n"), ("Departed 15+ min late", ta.late, tb.late, "p"),
            ("Arrived 15+ min late", ta.arr_ge15, tb.arr_ge15, "p"), ("Arrived 60+ min late", ta.arr_ge60, tb.arr_ge60, "p"),
            ("Cancelled", ta.cancel, tb.cancel, "p2"), ("Average departure delay (min)", ta.avg_dep, tb.avg_dep, "m")]

    def f(v, k):
        return fmt_n(v) if k == "n" else (pct(v, 2 if k == "p2" else 1) if k.startswith("p") else f"{v:.1f}")

    def dlt(a, b, k):
        if k == "n":
            return f"{(b / a - 1) * 100:+.0f}%" if a else "–"
        return f"{(b - a) * 100:+.{2 if k == 'p2' else 1}f} pts" if k.startswith("p") else f"{b - a:+.1f}"

    st.dataframe(pd.DataFrame({"Measure": [r[0] for r in rows], "A": [f(r[1], r[3]) for r in rows],
                               "B": [f(r[2], r[3]) for r in rows], "B − A": [dlt(r[1], r[2], r[3]) for r in rows]}),
                 hide_index=True, **wide(st.dataframe))
    c1, c2 = st.columns(2)
    with c1:
        fig = go.Figure()
        for nm, cc, col in [("A", ca, A_COL), ("B", cb, B_COL)]:
            h = rates(cc.groupby("dep_hour")[SUMS].sum())
            h = h[h.flights >= 30]
            fig.add_trace(go.Scatter(x=h.index, y=h.late * 100, name=nm, mode="lines+markers", line=dict(color=col, width=3),
                                     customdata=h.flights, hovertemplate=nm + " %{x}:00 · %{y:.1f}%<br>n = %{customdata:,.0f}<extra></extra>"))
        style(fig, height=380, title="% departing 15+ min late by hour", xaxis=dict(title="Departure hour", dtick=2),
              yaxis=dict(ticksuffix="%", rangemode="tozero"), legend=dict(orientation="h", y=-0.22, x=0),
              margin=dict(l=55, r=25, t=50, b=80))
        show(fig, key="cmp_hour")
    with c2:
        fig = go.Figure()
        for nm, cc, col in [("A", A.apply(D["legs"]), A_COL), ("B", B.apply(D["legs"]), B_COL)]:
            g = cc.groupby("leg_c")[["n", "dep15"]].sum()
            fig.add_trace(go.Scatter(x=g.index, y=g.dep15 / g.n * 100, name=nm, mode="lines+markers", line=dict(color=col, width=3),
                                     customdata=g.n, hovertemplate=nm + " flight %{x}: %{y:.1f}%<br>n = %{customdata:,.0f}<extra></extra>"))
        style(fig, height=380, title="% late by the aircraft's n-th flight of the day",
              xaxis=dict(title="n-th flight of the day (8 = 8 or more)", dtick=1),
              yaxis=dict(ticksuffix="%", rangemode="tozero"), legend=dict(orientation="h", y=-0.22, x=0),
              margin=dict(l=55, r=25, t=50, b=80))
        show(fig, key="cmp_legs")
    fig = go.Figure()
    for c_, nm in CAUSES.items():
        sa, sb = ca[list(CAUSES)].sum(), cb[list(CAUSES)].sum()
        fig.add_trace(go.Bar(y=["A", "B"], x=[sa[c_] / max(sa.sum(), 1) * 100, sb[c_] / max(sb.sum(), 1) * 100], name=nm,
                             orientation="h", marker=dict(color=CAUSE_COL[c_], line=dict(color="white", width=1)),
                             hovertemplate="%{y} · " + nm + ": %{x:.1f}%<extra></extra>"))
    style(fig, barmode="stack", height=260, title="Delay minutes by cause", xaxis=dict(ticksuffix="%", range=[0, 100]),
          yaxis=dict(autorange="reversed"), legend=dict(orientation="h", y=-0.35))
    show(fig, key="cmp_causes")
