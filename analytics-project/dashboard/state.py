"""Deterministic, bookmarkable view state.

Every filter and view control lives in st.session_state under a fixed key and is mirrored into the URL
query string (only values that differ from the default). Opening the URL restores the exact view.
"""
from __future__ import annotations

from typing import Any, Callable
from urllib.parse import urlencode

import streamlit as st

APP_URL = "https://analytics-project.streamlit.app/"


class Field:
    def __init__(self, kind: str, default: Any, valid: Callable[[Any], bool] | None = None):
        self.kind, self.default, self.valid = kind, default, valid

    def encode(self, v: Any) -> str:
        if self.kind in ("list_str", "list_int"):
            return ",".join(str(x) for x in v)
        if self.kind == "range":
            return f"{v[0]}-{v[1]}"
        return str(v)

    def decode(self, s: str) -> Any:
        try:
            if self.kind == "list_str":
                v = [x for x in s.split(",") if x]
            elif self.kind == "list_int":
                v = [int(x) for x in s.split(",") if x]
            elif self.kind == "range":
                a, b = s.split("-")
                v = (int(a), int(b))
            elif self.kind == "int":
                v = int(s)
            elif self.kind == "bool":
                v = s in ("1", "true", "True")
            else:
                v = s
        except (ValueError, TypeError):
            return self.default
        if self.valid and not self.valid(v):
            return self.default
        return v


FIELDS: dict[str, Field] = {}


def register(fields: dict[str, Field]) -> None:
    FIELDS.clear()
    FIELDS.update(fields)


def init() -> None:
    """Load the URL into session state once per browser session."""
    if not st.session_state.get("_state_init"):
        qp = st.query_params
        for k, f in FIELDS.items():
            st.session_state[k] = f.decode(qp[k]) if k in qp else f.default
        st.session_state["_state_init"] = True
    # Streamlit drops widget keys whose widget was not drawn in the last run (e.g. controls of another view).
    # Re-assigning every key keeps the full state alive, so the URL and the A/B comparator never lose values.
    for k, f in FIELDS.items():
        v = st.session_state.get(k, f.default)
        if v is None or (f.kind == "range" and not (isinstance(v, (list, tuple)) and len(v) == 2)):
            v = f.default
        st.session_state[k] = v


def mark_auto(key: str, value: Any) -> None:
    """Record a value a view chose automatically (e.g. the first example aircraft); it is treated as the default
    and therefore not written into the URL, so an untouched view never gains extra parameters."""
    st.session_state.setdefault("_auto", {})[key] = value


def params() -> dict[str, str]:
    out = {}
    auto = st.session_state.get("_auto", {})
    for k, f in FIELDS.items():
        v = st.session_state.get(k, f.default)
        if k in auto and v == auto[k]:
            continue
        if isinstance(v, list) and isinstance(f.default, list) and sorted(map(str, v)) == sorted(map(str, f.default)):
            continue
        if v != f.default:
            out[k] = f.encode(v)
    return out


def sync_url() -> None:
    p = params()
    if dict(st.query_params) != p:
        st.query_params.clear()
        for k, v in p.items():
            st.query_params[k] = v


def share_url() -> str:
    base = APP_URL
    try:
        u = st.context.url  # Streamlit >= 1.45
        if u:
            base = u.split("?")[0]
    except Exception:  # noqa: BLE001
        pass
    p = params()
    return base + ("?" + urlencode(p, safe=",-") if p else "")


def range_widget(fn, label: str, key: str, **kw):
    """Range sliders must get value= (Streamlit infers 'range' from it). The canonical value lives in `key`;
    the widget uses a generation-suffixed key so Reset / Reproduce can replace it."""
    cur = st.session_state.get(key)
    if not (isinstance(cur, (list, tuple)) and len(cur) == 2):
        cur = FIELDS[key].default
    v = fn(label, value=tuple(cur), key=f"_{key}_{st.session_state.get('_gen', 0)}", **kw)
    st.session_state[key] = tuple(v) if isinstance(v, (list, tuple)) else (v, v)
    return st.session_state[key]


def _bump() -> None:
    st.session_state["_gen"] = st.session_state.get("_gen", 0) + 1


def reset() -> None:
    """on_click callback: every control back to its default."""
    _bump()
    for k, f in FIELDS.items():
        st.session_state[k] = f.default
    st.query_params.clear()


def apply(encoded: dict[str, str]) -> None:
    """on_click callback: load a saved state (episode) - unspecified keys return to defaults."""
    _bump()
    for k, f in FIELDS.items():
        st.session_state[k] = f.decode(encoded[k]) if k in encoded else f.default
