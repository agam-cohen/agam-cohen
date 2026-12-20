"""Offline smoke test: runs app.py for every view with a stateful Streamlit/Plotly stub (no browser, no server).

The stub mimics Streamlit's keyed-widget / session-state rules strictly enough to catch the bugs that broke the
live app before (state changed after its widget was drawn, duplicate keys, values outside a widget's options).
Usage:  python tests/smoke_views.py [mode]      mode: default | click | narrow | x10 | url | episodes | all
"""
import os, sys, types, runpy, traceback  # noqa: E401
from unittest.mock import MagicMock

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODE = sys.argv[1] if len(sys.argv) > 1 else "default"
if MODE == "all":
    import subprocess
    bad = sum(subprocess.call([sys.executable, "-W", "ignore", __file__, m]) for m in
              ["default", "click", "narrow", "x10", "url", "episodes"])
    sys.exit(1 if bad else 0)


class SS(dict):
    def __getattr__(self, k):
        try:
            return self[k]
        except KeyError as e:
            raise AttributeError(k) from e

    def __setattr__(self, k, v):
        if k in RENDERED:
            raise RuntimeError(f"session_state[{k}] modified after widget created")
        self[k] = v


class QP(dict):
    pass


RENDERED = set()


class Ctx(MagicMock):
    def __enter__(self): return self
    def __exit__(self, *a): return False


st = Ctx()
st.session_state = SS()
st.query_params = QP()
st.context = types.SimpleNamespace(url="https://analytics-project.streamlit.app/")
st.cache_data = lambda *a, **k: (a[0] if a and callable(a[0]) else (lambda f: f))
st.cache_resource = st.cache_data
st.columns = lambda spec, **k: [st for _ in range(spec if isinstance(spec, int) else len(spec))]
st.sidebar = st
st.popover = lambda *a, **k: st
st.container = lambda *a, **k: st
st.empty = lambda: st
st.rerun = lambda: None
st.__version__ = "1.68.0"


def widget(default_fn):
    def w(label, *a, key=None, value=None, options=None, on_click=None, args=(), **k):
        opts = list(options) if options is not None else (list(a[0]) if a and not isinstance(a[0], (int, float)) else None)
        if key is None:
            if value is not None:
                return value
            return opts[0] if opts else default_fn(a, value)
        if key in RENDERED:
            raise RuntimeError(f"duplicate widget key {key}")
        RENDERED.add(key)
        if key not in st.session_state:
            dict.__setitem__(st.session_state, key, value if value is not None else (opts[0] if opts else default_fn(a, value)))
        v = st.session_state[key]
        if opts is not None and not isinstance(v, (list, tuple)) and label not in ("Months", "B · months") and v not in opts:
            raise RuntimeError(f"widget {key}: value {v!r} not in options")
        return v
    return w


st.multiselect = widget(lambda a, v: [])
st.selectbox = widget(lambda a, v: None)
st.radio = widget(lambda a, v: None)
st.select_slider = widget(lambda a, v: None)
st.slider = widget(lambda a, v: a[1] if len(a) > 1 else 0)
st.toggle = widget(lambda a, v: False)
st.button = lambda label, *a, on_click=None, args=(), **k: (on_click(*args) if (on_click and MODE == "episodes" and "Reproduce" in label) else False) or False


class Stop(Exception):
    pass


def stop(): raise Stop()


st.stop = stop
CLICK_PTS = {"rel": [{"curve_number": 0, "point_index": 2}], "when": [{"curve_number": 1, "point_index": 30}],
             "cal": [{"curve_number": 1, "point_index": 200}]}


PENDING = []


def pc(fig=None, key=None, on_select=None, **k):
    if MODE == "click" and callable(on_select):
        base = key.rsplit("_", 1)[0]
        if base in CLICK_PTS:
            dict.__setitem__(st.session_state, key, {"selection": {"points": CLICK_PTS[base]}})
            PENDING.append(on_select)
        return {"selection": {"points": []}}
    if MODE == "click" and on_select:
        return {"selection": {"points": CLICK_PTS.get(key, [])}}
    return {"selection": {"points": []}}


st.plotly_chart = pc
st.dataframe = lambda df, **k: print("   table:", df.to_dict("records")[:3]) if MODE == "verbose" else None
sys.modules["streamlit"] = st
go = types.ModuleType("plotly.graph_objects")


class Fig:
    def __init__(self, *a, **k): pass
    def __getattr__(self, n): return lambda *a, **k: self


go.Figure = Fig
for n in ["Scatter", "Bar", "Heatmap", "Scattergeo"]:
    setattr(go, n, lambda *a, **k: k)
pl = types.ModuleType("plotly"); pl.graph_objects = go
sys.modules["plotly"] = pl; sys.modules["plotly.graph_objects"] = go
os.chdir(APP); sys.path.insert(0, APP)

VIEWS = ["snowball", "reliability", "when", "causes", "airports", "calendar", "compare"]
if MODE == "url":
    st.query_params.update({"view": "airports", "m": "5-8", "r_o": "ATL", "r_d": "LGA", "car": "DL,WN,ZZ"})
ok = True
for run, view in enumerate(VIEWS * (2 if MODE in ("click", "default") else 1)):
    RENDERED.clear()
    while PENDING:
        PENDING.pop()()
    if run > 0 or MODE != "url":
        st.session_state["view"] = view if MODE != "url" or run else st.session_state.get("view")
    if MODE == "narrow":
        dict.__setitem__(st.session_state, "car", ["DL"]); dict.__setitem__(st.session_state, "dow", [5])
    if MODE == "x10":
        st.session_state["x10"] = True
    if MODE == "episodes":
        st.session_state["_show_ep"] = True
        st.session_state["ep"] = f"E{run % 9 + 1}"
    try:
        runpy.run_path(os.path.join(APP, "app.py"), run_name="__main__")
        if MODE == "default":  # an untouched view must not write anything but its own name into the link
            want = {} if view == "snowball" else {"view": view}
            if dict(st.query_params) != want:
                raise AssertionError(f"URL drift on untouched view: {dict(st.query_params)} != {want}")
        print("OK  ", MODE, view, "| url:", dict(st.query_params))
    except Stop:
        print("STOP", MODE, view)
    except Exception:
        ok = False
        print("FAIL", MODE, view); traceback.print_exc(limit=6)
print(f"[{MODE}] ALL OK" if ok else f"[{MODE}] FAILURES")
sys.exit(0 if ok else 1)
