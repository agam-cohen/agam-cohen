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
.hint {color:#5f6b7a; font-size: 0.78rem; margin: 2px 0 0 0;}
.filters {color:#1a1a1a; font-size: 0.8rem; margin: 0 0 6px 0;}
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


def cbar(title: str, suffix: str = "") -> dict:
    """Colour-bar with an explicit unit in the title and on the ticks."""
    # tick labels sit just below their ticks, so the top label never collides with the title above the bar
    return dict(title=dict(text=title, side="top", font=dict(size=12)), ticksuffix=suffix, thickness=14,
                len=0.68, y=0.40, yanchor="middle", ticklabelposition="outside bottom")


def hint(text: str) -> None:
    """Short interaction hint above a chart (kept to one line)."""
    st.markdown(f"<div class='hint'><b>How to use:</b> {text}</div>", unsafe_allow_html=True)


def place_labels(px: list[float], py: list[float], rad: list[float], texts: list[str], width: float, height: float,
                 char_w: float = 7.4, box_h: float = 17.0) -> list[tuple[float, float]]:
    """Greedy, deterministic label placement in screen pixels (y grows downwards).

    Each label tries positions around its marker at growing distance; it takes the first one that overlaps no
    marker (other than its own), no earlier label and stays inside the plot. Returns the label-centre offset
    (dx, dy) from each marker. Large markers are placed first.
    """
    boxes: list[tuple[float, float, float, float]] = []
    out: list[tuple[float, float]] = [(0.0, 0.0)] * len(px)
    dirs = [(0, -1), (1, 0), (0, 1), (-1, 0), (0.75, -0.75), (-0.75, -0.75), (0.75, 0.75), (-0.75, 0.75)]

    def hits_circle(b, skip):
        x0, y0, x1, y1 = b
        for j, (cx, cy, rr) in enumerate(zip(px, py, rad)):
            if j == skip:
                continue
            nx, ny = min(max(cx, x0), x1), min(max(cy, y0), y1)
            if (nx - cx) ** 2 + (ny - cy) ** 2 < (rr + 2) ** 2:
                return True
        return False

    def line_hits(i, cx, cy):
        x0, y0 = px[i], py[i]
        dx, dy = cx - x0, cy - y0
        L = dx * dx + dy * dy or 1.0
        for j, (qx, qy, rr) in enumerate(zip(px, py, rad)):
            if j == i:
                continue
            t = max(0.0, min(1.0, ((qx - x0) * dx + (qy - y0) * dy) / L))
            if (x0 + t * dx - qx) ** 2 + (y0 + t * dy - qy) ** 2 < (rr + 1) ** 2:
                return True
        return False

    for i in sorted(range(len(px)), key=lambda k: -rad[k]):
        w, chosen = len(texts[i]) * char_w + 6, None
        for strict in (True, False):  # 2nd pass may cover a marker, never another label
            for gap in (4, 18, 34, 52, 74, 100):
                for ux, uy in dirs:
                    cx = px[i] + ux * (rad[i] + gap + (w / 2 if ux and not uy else 0))
                    cy = py[i] + uy * (rad[i] + gap + box_h / 2)
                    b = (cx - w / 2, cy - box_h / 2, cx + w / 2, cy + box_h / 2)
                    if b[0] < 0 or b[2] > width or b[1] < 0 or b[3] > height:
                        continue
                    if any(not (b[2] < o[0] or b[0] > o[2] or b[3] < o[1] or b[1] > o[3]) for o in boxes):
                        continue
                    if strict and (hits_circle(b, i) or (gap > 4 and line_hits(i, cx, cy))):
                        continue
                    chosen = (cx, cy, b)
                    break
                if chosen:
                    break
            if chosen:
                break
        if chosen is None:  # fall back: straight above
            cx, cy = px[i], py[i] - rad[i] - 12
            chosen = (cx, cy, (cx - w / 2, cy - box_h / 2, cx + w / 2, cy + box_h / 2))
        boxes.append(chosen[2])
        out[i] = (chosen[0] - px[i], chosen[1] - py[i])
    return out
