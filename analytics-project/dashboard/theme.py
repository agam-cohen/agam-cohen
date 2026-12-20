"""Colour-blind-safe palette, chart styling and small UI helpers."""
from __future__ import annotations

import inspect
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# Okabe-Ito categorical palette (validated for deutan/protan/tritan separation) + Cividis sequential scale.
BLUE, ORANGE, GREEN, VERMILLION, SKY, PINK = "#0072B2", "#E69F00", "#009E73", "#D55E00", "#56B4E9", "#CC79A7"
OI = [BLUE, ORANGE, GREEN, VERMILLION, SKY, PINK]
GREY, LIGHT, INK, INK2, GRID = "#AAAAAA", "#E4E8EE", "#1a1a1a", "#5f6b7a", "#ececec"
SEQ = "Cividis"
DIV = [[0, BLUE], [0.5, "#f4f4f4"], [1, VERMILLION]]
A_COL, B_COL = BLUE, ORANGE  # slice A / slice B in the comparator

LAYOUT = dict(template="plotly_white", font=dict(family="Inter, Arial, sans-serif", size=13, color=INK),
              margin=dict(l=55, r=25, t=50, b=50), hoverlabel=dict(font_size=13), title_font=dict(size=16))

CSS = """<style>
[data-testid="stMetricValue"] {font-size: 1.6rem;}
.q {font-size: 1.3rem; font-weight: 650; margin: 8px 0 2px 0;}
.meta {color:#5f6b7a; font-size: 0.82rem; margin: 0 0 2px 0;}
.badge {display:inline-block; background:#eef2f6; color:#1a1a1a; border-radius: 10px; padding: 1px 8px;
        margin: 0 4px 2px 0; font-size: 0.78rem;}
.task {color:#5f6b7a; font-size: 0.82rem; margin: 0 0 8px 0;}
</style>"""


def wide(fn: Any) -> dict:
    """Newer Streamlit uses width='stretch', older uses use_container_width=True."""
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        params = {}
    if "width" in params and "use_container_width" not in params:
        return {"width": "stretch"}
    return {"use_container_width": True}


def style(fig: go.Figure, **kw) -> go.Figure:
    fig.update_layout(**LAYOUT)
    fig.update_layout(**kw)
    fig.update_xaxes(gridcolor=GRID, zeroline=False)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    return fig


CONFIG = {"scrollZoom": False, "displaylogo": False}


def selected_points(key: str) -> list[dict]:
    """Points currently selected on chart `key` (usable inside an on_select callback)."""
    ev = st.session_state.get(key)
    sel = ev.get("selection", {}) if hasattr(ev, "get") else getattr(ev, "selection", {})
    pts = sel.get("points", []) if hasattr(sel, "get") else getattr(sel, "points", [])
    return [dict(p) for p in (pts or []) if hasattr(p, "get")]


def show(fig: go.Figure, key: str | None = None, select: bool = False, on_select=None) -> list[dict]:
    """Draw a chart. With select=True return clicked points as dicts (curve_number, point_index, x, y).
    on_select: optional callback run before the rerun (may change widget state)."""
    if select:
        try:
            ev = st.plotly_chart(fig, key=key, on_select=on_select or "rerun", selection_mode=("points",), config=CONFIG,
                                 **wide(st.plotly_chart))
            sel = ev.get("selection", {}) if hasattr(ev, "get") else getattr(ev, "selection", {})
            pts = sel.get("points", []) if hasattr(sel, "get") else getattr(sel, "points", [])
            return [dict(p) for p in (pts or []) if hasattr(p, "get")]
        except Exception:  # noqa: BLE001 - selection unsupported on this Streamlit build; draw a plain chart
            pass
    st.plotly_chart(fig, key=key, config=CONFIG, **wide(st.plotly_chart))
    return []


def show_pick(fig: go.Figure, key: str, handler, curve: int = 0) -> None:
    """Clickable chart: handler(point_index) runs in a callback before the rerun. After each handled click the chart
    is remounted under a new key, so it never keeps a stale selection and every click counts."""
    gen_key = f"_gen_{key}"
    full = f"{key}_{st.session_state.get(gen_key, 0)}"

    def _cb() -> None:
        i = clicked_index(selected_points(full), curve)
        if i is not None:
            handler(i)
            st.session_state[gen_key] = st.session_state.get(gen_key, 0) + 1

    show(fig, key=full, select=True, on_select=_cb)


def clicked_index(points: list[dict], curve: int = 0) -> int | None:
    """Index of the first clicked point on a given trace (robust across Streamlit versions)."""
    for p in points:
        if int(p.get("curve_number", 0)) == curve:
            idx = p.get("point_index", p.get("point_number"))
            if idx is not None:
                return int(idx)
    return None


def question(text: str) -> None:
    st.markdown(f"<div class='q'>{text}</div>", unsafe_allow_html=True)


def task(action: str, target: str, why: str) -> None:
    st.markdown(f"<div class='task'><b>Task:</b> {action} → {target} · <b>Why a chart:</b> {why}</div>",
                unsafe_allow_html=True)


def badges(*items: str) -> None:
    st.markdown("<div class='meta'>" + "".join(f"<span class='badge'>{i}</span>" for i in items if i) + "</div>",
                unsafe_allow_html=True)


def pct(v: float | None, d: int = 0) -> str:
    return "–" if v is None or pd.isna(v) else f"{v * 100:.{d}f}%"


def fmt_n(n: float) -> str:
    return f"{int(n):,}"
