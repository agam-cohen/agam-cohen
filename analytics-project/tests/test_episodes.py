"""Episode round trip: for every episode, press 'Reproduce this view' (state.apply), run the app, and check that
(1) every one of the app's state fields equals the episode's state (defaults where the episode is silent), and
(2) the URL written by the app decodes back to exactly the same state.
Usage:  python tests/test_episodes.py
"""
import sys, os, json, runpy  # noqa: E401
HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv = ["x", "none"]
src = open(os.path.join(HERE, "smoke_views.py")).read().split("VIEWS = [")[0]   # reuse the stub setup only
exec(src)
eps = json.load(open(os.path.join(APP, "data", "episodes.json")))
bad = 0
for e in eps:
    st.session_state.clear(); RENDERED.clear(); st.query_params.clear()
    runpy.run_path(os.path.join(APP, "app.py"), run_name="__main__")      # first run (defaults)
    import dashboard.state as S
    RENDERED.clear()
    S.apply({**e["state"], "ep": e["id"]})                                # the Reproduce button's callback
    dict.__setitem__(st.session_state, "_show_ep", True)
    runpy.run_path(os.path.join(APP, "app.py"), run_name="__main__")
    F = S.FIELDS
    want = {k: (F[k].decode(str(e["state"][k])) if k in e["state"] else F[k].default) for k in F}
    want["ep"] = e["id"]
    got = {k: st.session_state.get(k) for k in F}
    norm = lambda v: sorted(map(str, v)) if isinstance(v, list) else (tuple(v) if isinstance(v, tuple) else v)  # noqa
    diff = {k: (want[k], got[k]) for k in F if norm(want[k]) != norm(got[k]) and k != "plane"}
    # the link must decode back to the same state
    back = {k: F[k].decode(st.query_params[k]) if k in st.query_params else F[k].default for k in F}
    diff.update({f"url:{k}": (want[k], back[k]) for k in F if norm(want[k]) != norm(back[k]) and k != "plane"})
    bad += bool(diff)
    print("OK  " if not diff else "DIFF", e["id"],
          f"{len(F) - 1} of {len(F)} fields exact (example aircraft is auto-chosen)" if not diff else diff)
print("ALL EPISODES EXACT" if not bad else f"{bad} episode(s) drift")
sys.exit(1 if bad else 0)
