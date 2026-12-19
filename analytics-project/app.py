"""
עיכובי טיסות בארה"ב 2024 - דשבורד אנליטיקה חזותית
נתונים: BTS (כל 7.08 מיליון הטיסות של 2024, כולל מספרי זנב) + מזג אוויר שעתי (ASOS) ל-10 השדות הגדולים.
הרצה:  streamlit run app.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

AGG = Path(__file__).parent / "data" / "agg"

# ---------------- עיצוב ----------------
BLUE = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
SEQ = [[i / (len(BLUE) - 1), c] for i, c in enumerate(BLUE)]
C1, C2, C3, C4, C5 = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"
INK, INK2, GRID = "#191919", "#666666", "#ececec"
CAUSES = {"c_late_aircraft": ("מטוס קודם מאחר (כדור שלג)", C1), "c_carrier": ("חברת התעופה", C2),
          "c_nas": ("עומס מערכת / מזג אוויר רגיל (NAS)", C3), "c_weather": ("מזג אוויר קיצוני", C4),
          "c_security": ("ביטחון", C5)}
NAMES = {"AA": "American", "AS": "Alaska", "B6": "JetBlue", "DL": "Delta", "F9": "Frontier",
         "G4": "Allegiant", "HA": "Hawaiian", "MQ": "Envoy", "NK": "Spirit", "OH": "PSA",
         "OO": "SkyWest", "UA": "United", "WN": "Southwest", "YX": "Republic", "9E": "Endeavor"}
DOW = {1: "שני", 2: "שלישי", 3: "רביעי", 4: "חמישי", 5: "שישי", 6: "שבת", 7: "ראשון"}
DOW_ORDER = [7, 1, 2, 3, 4, 5, 6]
MONTHS = ["ינו", "פבר", "מרץ", "אפר", "מאי", "יונ", "יול", "אוג", "ספט", "אוק", "נוב", "דצמ"]
LAYOUT = dict(template="plotly_white", font=dict(family="Rubik, Arial", size=13, color=INK),
              margin=dict(l=40, r=20, t=50, b=40), hoverlabel=dict(font_size=13))


def style(fig, **kw):
    fig.update_layout(**LAYOUT)
    fig.update_layout(**kw)
    fig.update_xaxes(gridcolor=GRID, zeroline=False)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    return fig


def plot(fig):
    st.plotly_chart(fig, use_container_width=True)


def note(text):
    st.markdown(f"<div class='note'>💡 {text}</div>", unsafe_allow_html=True)


st.set_page_config(page_title="עיכובי טיסות 2024", page_icon="✈️", layout="wide")
st.markdown("""
<style>
.block-container, [data-testid="stSidebar"] {direction: rtl; text-align: right;}
.stPlotlyChart, [data-testid="stDataFrame"] {direction: ltr;}
[data-testid="stMetricValue"] {font-size: 1.9rem;}
.hero {background: linear-gradient(135deg,#0e3d7e,#257de0); color: white; padding: 18px 24px;
       border-radius: 14px; margin-bottom: 12px;}
.hero h2 {color: white; margin: 0 0 6px 0;} .hero p {margin: 0; opacity: .93; font-size: 1.05rem;}
.note {background:#f3f8fe; border-right: 4px solid #257de0; padding: 10px 14px; border-radius: 8px;
       margin: 4px 0 14px 0; color:#191919;}
</style>""", unsafe_allow_html=True)


# ---------------- נתונים ----------------
@st.cache_data
def load():
    r = lambda n: pd.read_csv(AGG / f"{n}.csv.gz", keep_default_na=False, na_values=[""])
    d = {n: r(n) for n in ["cube_time", "cube_airport", "airport_hour", "daily", "legs", "propagation",
                           "first_vs_rest", "weather", "arr_hist", "cancel_codes", "aircraft_days"]}
    for k, v in d.items():
        if "carrier" in v:
            v["carrier"] = v["carrier"].astype(str)
    d["daily"]["date"] = pd.to_datetime(d["daily"]["date"])
    d["daily"]["month"] = d["daily"]["date"].dt.month
    d["quality"] = pd.read_csv(AGG / "quality.csv", index_col=0)["value"]
    return d


D = load()
ALL_CARRIERS = sorted(D["cube_time"].carrier.unique(), key=lambda c: NAMES.get(c, c))

with st.sidebar:
    st.header("✈️ סינון גלובלי")
    carriers = st.multiselect("חברות תעופה", ALL_CARRIERS, default=ALL_CARRIERS,
                              format_func=lambda c: f"{NAMES.get(c, c)} ({c})")
    months = st.slider("חודשים", 1, 12, (1, 12))
    st.caption("הסינון חל על כל הלשוניות. סינון לפי שדה תעופה נמצא בלשוניות 'שדות' ו'מזג אוויר'.")
    st.divider()
    st.caption(f"מקור: BTS · {int(D['quality']['rows']):,} טיסות · 2024")

if not carriers:
    st.warning("בחרי לפחות חברת תעופה אחת.")
    st.stop()


def F(df, month_col="month"):
    m = df[month_col].between(*months)
    if "carrier" in df:
        m &= df["carrier"].isin(carriers)
    return df[m]


def rates(g):
    g = g.copy()
    g["dep15_rate"] = g["dep15"] / g["dep_n"].replace(0, np.nan)
    g["arr15_rate"] = g["arr15"] / g["arr_n"].replace(0, np.nan)
    g["cancel_rate"] = g["cancelled"] / g["flights"].replace(0, np.nan)
    g["dep_mean"] = g["dep_sum"] / g["dep_n"].replace(0, np.nan)
    g["arr_mean"] = g["arr_sum"] / g["arr_n"].replace(0, np.nan)
    return g


SUMS = ["flights", "cancelled", "diverted", "dep_n", "dep_sum", "dep15", "arr_n", "arr_sum", "arr15"] + list(CAUSES)
ct = F(D["cube_time"])
tot = rates(ct[SUMS].sum().to_frame().T).iloc[0]

st.title("עיכובי טיסות בארה\"ב 2024 · מתי, מאיפה ועם מי הכי בטוח לטוס?")
st.caption(f"{int(tot.flights):,} טיסות בסינון הנוכחי · נתונים מלאים של משרד התחבורה האמריקאי (BTS) + מזג אוויר שעתי")

k1, k2, k3, k4 = st.columns(4)
k1.metric("טיסות", f"{int(tot.flights):,}")
k2.metric("המריאו באיחור 15+ דק'", f"{tot.dep15_rate:.1%}")
k3.metric("בוטלו", f"{tot.cancel_rate:.2%}")
late_share = ct["c_late_aircraft"].sum() / ct[list(CAUSES)].sum().sum()
k4.metric("מדקות העיכוב - ממטוס קודם מאחר", f"{late_share:.0%}")

tabs = st.tabs(["❄️ אפקט כדור השלג", "🏆 אמינות חברות", "🌦️ מזג אוויר וסיבות", "📅 לוח שנה ואירועים",
                "🛫 שדות תעופה", "📋 מסקנות", "🧪 נתונים ושיטה"])

# =====================================================================
# 1. כדור השלג
# =====================================================================
with tabs[0]:
    lg = F(D["legs"]).groupby("leg_c")[["n", "dep15", "dep_sum", "late_ac"]].sum()
    lg["rate"] = lg.dep15 / lg.n
    lg["mean"] = lg.dep_sum / lg.n
    pr = F(D["propagation"])
    p_late = pr[~pr.prev_bin.isin(["early", "0-14"])]
    p_ok = pr[pr.prev_bin.isin(["early", "0-14"])]
    r_late = p_late.dep15.sum() / p_late.n.sum()
    r_ok = p_ok.dep15.sum() / p_ok.n.sum()

    st.markdown(f"""<div class="hero"><h2>❄️ איחור אחד מתגלגל לאורך כל היום של המטוס</h2>
    <p>עקבנו אחרי כל מטוס לפי מספר הזנב שלו. הטיסה הראשונה של המטוס ביום מאחרת ב-{lg.rate.iloc[0]:.0%} מהמקרים,
    ובהמשך היום הסיכון מגיע ל-{lg.rate.max():.0%} (טיסה מס' {int(lg.rate.idxmax())}). כשהמטוס נחת באיחור של 15+ דקות,
    הטיסה הבאה שלו המריאה באיחור ב-{r_late:.0%} מהמקרים, לעומת {r_ok:.0%} בלבד כשנחת בזמן.</p></div>""",
                unsafe_allow_html=True)

    # --- אנימציה: הכדור מתגלגל מטיסה לטיסה ---
    st.subheader("הכדור מתגלגל: לחצו ▶ וצפו במטוס עובר מטיסה לטיסה במהלך היום")
    st.caption("ציר X = מספר הטיסה של המטוס באותו יום · עמודה = % טיסות שהמריאו באיחור 15+ · "
               "גודל הכדור = העיכוב הממוצע בהמראה (דקות)")
    lgr = lg.reset_index()
    ymax = lgr.rate.max() * 100 * 1.35
    labels = [f"טיסה {int(x)}" + ("+" if x == 8 else "") for x in lgr.leg_c]

    def frame(i):
        s = lgr.iloc[: i + 1]
        last = s.iloc[-1]
        return [
            go.Bar(x=labels[: i + 1], y=s.rate * 100, marker=dict(color=BLUE[2], line=dict(color="white", width=2)),
                   customdata=np.c_[s.n, s["mean"]],
                   hovertemplate="%{x}<br>%{y:.1f}% באיחור<br>%{customdata[0]:,.0f} טיסות"
                                 "<br>עיכוב ממוצע: %{customdata[1]:.1f} דק'<extra></extra>", showlegend=False),
            go.Scatter(x=[labels[i]], y=[last.rate * 100 + ymax * 0.08], mode="markers+text",
                       marker=dict(size=18 + 3.2 * max(last["mean"], 0), color="white",
                                   line=dict(color=BLUE[5], width=4)),
                       text=[f"{last['mean']:.0f}′"], textfont=dict(size=15, color=BLUE[6]),
                       hoverinfo="skip", showlegend=False)]

    frames = [go.Frame(data=frame(i), name=str(i)) for i in range(len(lgr))]
    fig = go.Figure(data=frame(0), frames=frames)
    style(fig, height=470, yaxis=dict(range=[0, ymax], title="% שהמריאו באיחור 15+ דק'", ticksuffix="%"),
          xaxis=dict(categoryorder="array", categoryarray=labels, title="מספר הטיסה של המטוס באותו יום"),
          updatemenus=[dict(type="buttons", direction="left", x=0, y=1.14, showactive=False, buttons=[
              dict(label="▶ גלגל", method="animate",
                   args=[None, dict(frame=dict(duration=650, redraw=True), transition=dict(duration=300),
                                    fromcurrent=False, mode="immediate")]),
              dict(label="⏸", method="animate", args=[[None], dict(frame=dict(duration=0), mode="immediate")])])],
          sliders=[dict(active=0, x=0.1, len=0.9, y=-0.12, currentvalue=dict(prefix="עד ", suffix=""),
                        steps=[dict(label=labels[i], method="animate",
                                    args=[[str(i)], dict(mode="immediate", frame=dict(duration=0, redraw=True))])
                               for i in range(len(lgr))])])
    plot(fig)
    note("זה ההבדל מהדגימה הקטנה: שם לא יכולנו לזהות מטוסים ולכן לא מצאנו קשר בין הבוקר לערב. "
         "כשעוקבים אחרי אותו מטוס, ההתגלגלות ברורה וחזקה.")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("כמה איחור בנחיתה הקודמת 'עובר' לטיסה הבאה?")
        order = ["early", "0-14", "15-29", "30-59", "60-119", "120-239", "240+"]
        lab = {"early": "הקדים/בזמן", "0-14": "1-14", "15-29": "15-29", "30-59": "30-59",
               "60-119": "60-119", "120-239": "120-239", "240+": "240+"}
        pb = pr.groupby("prev_bin")[["n", "dep15"]].sum().reindex(order)
        pb["rate"] = pb.dep15 / pb.n
        fig = go.Figure(go.Bar(x=[lab[o] for o in order], y=pb.rate * 100,
                               marker=dict(color=[BLUE[2] if i < 2 else C2 for i in range(len(order))],
                                           line=dict(color="white", width=2)),
                               text=[f"{v:.0%}" for v in pb.rate], textposition="outside", customdata=pb.n,
                               hovertemplate="נחיתה קודמת באיחור %{x} דק'<br>%{y:.1f}% מהטיסות הבאות המריאו "
                                             "באיחור<br>%{customdata:,.0f} מקרים<extra></extra>"))
        style(fig, height=400, yaxis=dict(range=[0, 105], title="% טיסה הבאה באיחור 15+", ticksuffix="%"),
              xaxis=dict(title="איחור בנחיתה הקודמת של אותו מטוס (דק')"))
        plot(fig)
    with c2:
        st.subheader("מה עוצר את הכדור? זמן ההמתנה על הקרקע")
        tl = pr[~pr.prev_bin.isin(["early", "0-14"])]
        bo = ["<30", "30-44", "45-59", "60-89", "90-119", "120-179", "180+"]
        bb = tl.groupby("buffer_bin")[["n", "dep15", "absorbed_sum"]].sum().reindex(bo)
        bb["rate"] = bb.dep15 / bb.n
        bb["abs"] = bb.absorbed_sum / bb.n
        fig = go.Figure(go.Bar(x=bo, y=bb.rate * 100, marker=dict(color=BLUE[4], line=dict(color="white", width=2)),
                               text=[f"{v:.0%}" for v in bb.rate], textposition="outside",
                               customdata=np.c_[bb.n, bb["abs"]],
                               hovertemplate="זמן מתוכנן על הקרקע: %{x} דק'<br>%{y:.1f}% המשיכו באיחור"
                                             "<br>נבלעו בממוצע %{customdata[1]:.0f} דק' מהאיחור"
                                             "<br>%{customdata[0]:,.0f} מקרים<extra></extra>"))
        style(fig, height=400, yaxis=dict(range=[0, 105], title="% שהמשיכו באיחור", ticksuffix="%"),
              xaxis=dict(title="זמן מתוכנן בין נחיתה להמראה (דק')"))
        plot(fig)
    note("רק מטוסים שנחתו באיחור של 15+ דקות. כשהמטוס מתוכנן להמריא שוב תוך פחות מ-45 דקות, "
         "כמעט כל האיחור עובר הלאה. רק מרווח של 90 דקות ומעלה 'בולע' את רוב האיחור.")

    st.subheader("מפת חום: האיחור הקודם × זמן ההמתנה")
    hm = pr.groupby(["prev_bin", "buffer_bin"])[["n", "dep15"]].sum().reset_index()
    hm["rate"] = hm.dep15 / hm.n
    z = hm.pivot(index="prev_bin", columns="buffer_bin", values="rate").reindex(index=order, columns=bo)
    nn = hm.pivot(index="prev_bin", columns="buffer_bin", values="n").reindex(index=order, columns=bo)
    fig = go.Figure(go.Heatmap(z=z.values * 100, x=bo, y=[lab[o] for o in order], colorscale=SEQ, zmin=0, zmax=100,
                               xgap=2, ygap=2, customdata=nn.values,
                               text=np.vectorize(lambda v: "" if np.isnan(v) else f"{v:.0f}%")(z.values * 100),
                               texttemplate="%{text}",
                               hovertemplate="איחור קודם %{y} · המתנה %{x} דק'<br>%{z:.1f}% באיחור"
                                             "<br>%{customdata:,.0f} מקרים<extra></extra>",
                               colorbar=dict(title="% באיחור", ticksuffix="%")))
    style(fig, height=420, xaxis=dict(title="זמן מתוכנן על הקרקע (דק')", showgrid=False),
          yaxis=dict(title="איחור בנחיתה הקודמת (דק')", showgrid=False))
    plot(fig)

    st.subheader("בדיקת ההשערה: אם הטיסה הראשונה של המטוס בבוקר מאחרת, מה קורה בהמשך היום?")
    fr = F(D["first_vs_rest"])
    fo = ["בזמן/מוקדם", "1-14 דק'", "15-59 דק'", "60-179 דק'", "180+ דק'"]
    fcol = {fo[0]: BLUE[1], fo[1]: BLUE[3], fo[2]: C4, fo[3]: C2, fo[4]: "#ec4647"}
    fig = go.Figure()
    for b in fo:
        s = fr[fr.first_bin == b].groupby("leg_c")[["n", "dep15"]].sum()
        if s.n.sum() == 0:
            continue
        s["rate"] = s.dep15 / s.n
        fig.add_trace(go.Scatter(x=s.index, y=s.rate * 100, mode="lines+markers", name=f"טיסה ראשונה: {b}",
                                 line=dict(color=fcol[b], width=3), marker=dict(size=9, line=dict(color="white", width=2)),
                                 customdata=s.n, hovertemplate=f"טיסה ראשונה {b}<br>טיסה מס' %{{x}}: %{{y:.1f}}% באיחור"
                                                                "<br>%{customdata:,.0f} טיסות<extra></extra>"))
    style(fig, height=430, yaxis=dict(title="% מהטיסות הבאות באיחור 15+", ticksuffix="%", range=[0, 100]),
          xaxis=dict(title="מספר הטיסה של המטוס באותו יום", dtick=1), legend=dict(orientation="h", y=-0.2))
    plot(fig)
    note("כשהטיסה הראשונה יוצאת בזמן, רק כחמישית מהטיסות הבאות של אותו מטוס מאחרות. כשהיא מאחרת בשעה עד שלוש שעות, "
         "רוב הטיסות הבאות מאחרות. ככל שהיום מתקדם הקווים מתקרבים: המטוס 'מתאושש' בהדרגה בזכות מרווחים על הקרקע.")

    st.subheader("✈️ יום אחד בחיי מטוס: בחרו מטוס וראו את הכדור מתגלגל")
    ex = D["aircraft_days"]
    ex = ex[ex.carrier.isin(carriers)]
    kinds = {"יום עם כדור שלג (איחור בבוקר)": ex.groupby(["tail", "date"]).dep_delay.transform("first") >= 45,
             "יום רגיל (בוקר בזמן)": ex.groupby(["tail", "date"]).dep_delay.transform("first") < 45}
    kc1, kc2 = st.columns([1, 2])
    kind = kc1.radio("סוג יום", list(kinds), horizontal=False)
    pool = ex[kinds[kind]][["tail", "date", "carrier"]].drop_duplicates()
    if len(pool):
        opts = [f"{r.tail} · {r.date} · {NAMES.get(r.carrier, r.carrier)}" for r in pool.itertuples()]
        if "pick" not in st.session_state or st.session_state.get("pick_kind") != kind:
            st.session_state.pick = 0
            st.session_state.pick_kind = kind
        if kc1.button("🎲 מטוס אקראי"):
            st.session_state.pick = int(np.random.randint(len(opts)))
        sel = kc2.selectbox("מטוס ויום", range(len(opts)), index=min(st.session_state.pick, len(opts) - 1),
                            format_func=lambda i: opts[i])
        t, dte = pool.iloc[sel].tail, pool.iloc[sel].date
        day = ex[(ex.tail == t) & (ex.date == dte)].sort_values("leg")
        fig = go.Figure()
        for r in day.itertuples():
            y = f"{int(r.leg)}. {r.origin}→{r.dest}"
            fig.add_trace(go.Bar(y=[y], x=[(r.crs_arr_min - r.crs_dep_min) % 1440], base=[r.crs_dep_min],
                                 orientation="h", marker=dict(color="rgba(37,125,224,0.25)", line=dict(color=C1, width=1)),
                                 name="מתוכנן", showlegend=bool(r.leg == 1),
                                 hovertemplate=f"{y}<br>מתוכנן: {int(r.crs_dep_min//60):02d}:{int(r.crs_dep_min%60):02d}<extra></extra>"))
            if r.cancelled == 1 or pd.isna(r.dep_delay):
                continue
            a0 = r.crs_dep_min + r.dep_delay
            a1 = r.crs_arr_min + (r.arr_delay if not pd.isna(r.arr_delay) else r.dep_delay)
            col = "#ec4647" if r.dep_delay >= 15 else C3
            fig.add_trace(go.Bar(y=[y], x=[(a1 - a0) % 1440], base=[a0], orientation="h", width=0.35,
                                 marker=dict(color=col), name="בפועל", showlegend=bool(r.leg == 1),
                                 hovertemplate=f"{y}<br>עיכוב המראה: {r.dep_delay:.0f} דק'<br>"
                                               f"עיכוב נחיתה: {r.arr_delay if not pd.isna(r.arr_delay) else float('nan'):.0f} דק'<br>"
                                               f"מתוכו ממטוס קודם: {0 if pd.isna(r.c_late_aircraft) else r.c_late_aircraft:.0f} דק'<extra></extra>"))
        ticks = list(range(0, 1441, 120))
        style(fig, height=110 + 55 * len(day), barmode="overlay",
              xaxis=dict(tickvals=ticks, ticktext=[f"{v // 60:02d}:00" for v in ticks], title="שעה מקומית"),
              yaxis=dict(autorange="reversed"), legend=dict(orientation="h", y=1.12))
        plot(fig)
        st.dataframe(day[["leg", "origin", "dest", "dep_delay", "arr_delay", "turn_buffer", "c_late_aircraft",
                          "c_carrier"]].rename(columns={"leg": "טיסה", "origin": "מוצא", "dest": "יעד",
                                                        "dep_delay": "עיכוב המראה", "arr_delay": "עיכוב נחיתה",
                                                        "turn_buffer": "זמן קרקע מתוכנן", "c_late_aircraft": "דק' ממטוס קודם",
                                                        "c_carrier": "דק' באשמת החברה"}),
                     hide_index=True, use_container_width=True)
        note("פס כחול בהיר = לוח הזמנים המתוכנן. פס צבעוני = מה שקרה בפועל (אדום = יצא באיחור 15+). "
             "שימו לב איך הפס האדום 'נדחף' ימינה מטיסה לטיסה.")

    st.divider()
    st.subheader("מתי ביום ובשבוע? מפת חום של שעת המראה × יום")
    hmt = ct.groupby(["dow", "dep_hour"])[["dep_n", "dep15", "flights"]].sum().reset_index()
    hmt = hmt[hmt.dep_hour.between(5, 23)]
    hmt["rate"] = hmt.dep15 / hmt.dep_n
    zz = hmt.pivot(index="dow", columns="dep_hour", values="rate").reindex(DOW_ORDER)
    nz = hmt.pivot(index="dow", columns="dep_hour", values="flights").reindex(DOW_ORDER)
    fig = go.Figure(go.Heatmap(z=zz.values * 100, x=[f"{h:02d}" for h in zz.columns], y=[DOW[d] for d in DOW_ORDER],
                               colorscale=SEQ, xgap=2, ygap=2, customdata=nz.values,
                               hovertemplate="יום %{y} · %{x}:00<br>%{z:.1f}% באיחור<br>%{customdata:,.0f} טיסות<extra></extra>",
                               colorbar=dict(title="% באיחור", ticksuffix="%")))
    style(fig, height=340, xaxis=dict(title="שעת המראה מתוכננת", showgrid=False), yaxis=dict(showgrid=False))
    plot(fig)
    hr = ct.groupby("dep_hour")[["dep_n", "dep15"]].sum()
    hr = hr[hr.dep_n > 1000]
    hr["r"] = hr.dep15 / hr.dep_n
    best, worst = hr.r.idxmin(), hr.r.idxmax()
    note(f"השעה הבטוחה ביותר להמריא: {best:02d}:00 ({hr.r.min():.0%} איחורים). המסוכנת ביותר: {worst:02d}:00 "
         f"({hr.r.max():.0%}). ההבדל נובע בעיקר מכדור השלג: בבוקר המטוסים עוד לא צברו איחורים.")

# =====================================================================
# 2. אמינות חברות
# =====================================================================
with tabs[1]:
    st.subheader("אמינות אמיתית מול אמינות לכאורה")
    cr = rates(ct.groupby("carrier")[SUMS].sum()).reset_index()
    cr["name"] = cr.carrier.map(NAMES)
    h = F(D["arr_hist"]).groupby(["carrier", "bin_lo"]).n.sum().reset_index()

    def pct(g, q):
        g = g.sort_values("bin_lo")
        c = g.n.cumsum() / g.n.sum()
        return g.bin_lo.iloc[int(np.searchsorted(c.values, q))]

    cr["p90_bin"] = cr.carrier.map({c: pct(g, 0.9) for c, g in h.groupby("carrier")})
    xm = st.radio("ציר X", ["עיכוב ממוצע בנחיתה", "% ביטולים"], horizontal=True)
    xcol = "arr_mean" if xm.startswith("עיכוב") else "cancel_rate"
    xs = cr[xcol] * (100 if xcol == "cancel_rate" else 1)
    fig = go.Figure(go.Scatter(
        x=xs, y=cr.arr15_rate * 100, mode="markers+text", text=cr.carrier, textposition="top center",
        marker=dict(size=10 + 45 * np.sqrt(cr.flights / cr.flights.max()), color=cr.cancel_rate * 100, colorscale=SEQ,
                    cmin=0, showscale=True, colorbar=dict(title="% ביטולים"), line=dict(color="white", width=2)),
        customdata=np.c_[cr.name, cr.flights, cr.arr_mean, cr.cancel_rate * 100, cr.p90_bin],
        hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]:,.0f} טיסות<br>עיכוב ממוצע: %{customdata[2]:.1f} דק'"
                      "<br>% באיחור 15+: %{y:.1f}%<br>ביטולים: %{customdata[3]:.2f}%"
                      "<br>10% הגרועים: מעל ~%{customdata[4]:.0f} דק'<extra></extra>"))
    fig.add_hline(y=cr.arr15_rate.median() * 100, line=dict(color=INK2, dash="dot", width=1))
    fig.add_vline(x=xs.median(), line=dict(color=INK2, dash="dot", width=1))
    style(fig, height=520, xaxis=dict(title=xm + (" (דק')" if xcol == "arr_mean" else " (%)")),
          yaxis=dict(title="% טיסות שנחתו באיחור 15+ דק'", ticksuffix="%"))
    plot(fig)
    note("רבע שמאלי-תחתון = אמינות באמת. גודל = נפח טיסות. נקודה בהירה עם ממוצע נמוך אבל גבוהה בציר Y "
         "היא חברה שהממוצע שלה 'מסתיר' הרבה איחורים בינוניים.")

    a, b = st.columns(2)
    with a:
        st.markdown("**דירוג לפי ממוצע מול דירוג לפי % איחורים**")
        cr["rm"] = cr.arr_mean.rank().astype(int)
        cr["r15"] = cr.arr15_rate.rank(method="min").astype(int)
        fig = go.Figure()
        for r in cr.itertuples():
            moved = abs(r.rm - r.r15) >= 3
            col = C2 if moved else "#b6d5f8"
            fig.add_trace(go.Scatter(x=["לפי ממוצע", "לפי % 15+"], y=[r.rm, r.r15], mode="lines+markers+text",
                                     text=[r.carrier, r.carrier], textposition=["middle left", "middle right"],
                                     line=dict(color=col, width=3 if moved else 2), marker=dict(size=9, color=col),
                                     hovertemplate=f"{r.name}: מקום %{{y}}<extra></extra>", showlegend=False))
        style(fig, height=480, yaxis=dict(autorange="reversed", dtick=1, title="מקום (1 = הכי אמינה)"))
        plot(fig)
        note("כתום = חברה שזזה 3 מקומות או יותר בין שני הדירוגים.")
    with b:
        st.markdown("**התפלגות עיכוב הנחיתה - השוואת חברות**")
        pick = st.multiselect("חברות להשוואה", carriers, default=[c for c in ["YX", "DL", "AA", "F9"] if c in carriers][:4],
                              format_func=lambda c: NAMES.get(c, c), max_selections=4)
        fig = go.Figure()
        for i, c in enumerate(pick):
            g = h[h.carrier == c].sort_values("bin_lo")
            fig.add_trace(go.Scatter(x=g.bin_lo, y=g.n / g.n.sum() * 100, mode="lines", name=NAMES.get(c, c),
                                     line=dict(width=3, color=[C1, C2, C3, C4][i], shape="hvh"),
                                     hovertemplate=NAMES.get(c, c) + ": %{x} דק' ומעלה · %{y:.1f}%<extra></extra>"))
        style(fig, height=480, xaxis=dict(title="עיכוב בנחיתה (דק', תחילת טווח)"), yaxis=dict(title="% מהטיסות", ticksuffix="%"),
              legend=dict(orientation="h", y=1.1))
        fig.add_vline(x=15, line=dict(color=INK2, dash="dot"))
        plot(fig)
        note("לרוב החברות יש שיא ליד 10-15 דקות לפני הזמן. ההבדל האמיתי בין החברות נמצא בזנב הימני, מימין לקו ה-15.")

    st.subheader("למה בוטלו טיסות?")
    cc = F(D["cancel_codes"]).groupby(["carrier", "cancel_code"]).n.sum().reset_index()
    cmap = {"A": ("חברת התעופה", C2), "B": ("מזג אוויר", C4), "C": ("מערכת התעופה (NAS)", C3), "D": ("ביטחון", C5)}
    piv = cc.pivot(index="carrier", columns="cancel_code", values="n").fillna(0)
    piv = piv.loc[piv.sum(axis=1).sort_values().index]
    fl = cr.set_index("carrier").flights
    fig = go.Figure()
    for code, (nm, col) in cmap.items():
        if code in piv:
            fig.add_trace(go.Bar(y=[NAMES.get(c, c) for c in piv.index], x=piv[code] / fl.reindex(piv.index) * 100,
                                 name=nm, orientation="h", marker=dict(color=col, line=dict(color="white", width=1)),
                                 hovertemplate="%{y} · " + nm + ": %{x:.2f}% מהטיסות<extra></extra>"))
    style(fig, barmode="stack", height=480, xaxis=dict(title="% מהטיסות שבוטלו", ticksuffix="%"),
          legend=dict(orientation="h", y=1.08))
    plot(fig)

    with st.expander("טבלת מדדים מלאה"):
        show = cr[["carrier", "name", "flights", "arr_mean", "arr15_rate", "dep15_rate", "cancel_rate", "p90_bin"]]
        st.dataframe(show.sort_values("arr15_rate").style.format(
            {"flights": "{:,.0f}", "arr_mean": "{:.1f}", "arr15_rate": "{:.1%}", "dep15_rate": "{:.1%}",
             "cancel_rate": "{:.2%}", "p90_bin": "{:.0f}"}), hide_index=True, use_container_width=True)

# =====================================================================
# 3. מזג אוויר וסיבות
# =====================================================================
with tabs[2]:
    st.subheader("🌦️ האם מזג האוויר באמת מעכב? (10 השדות הגדולים, לפי מזג האוויר בשעת ההמראה)")
    wd = D["weather"]
    wd = wd[wd.month.between(*months)]
    aps = sorted(wd.origin.unique())
    sel_ap = st.multiselect("שדות", aps, default=aps)
    wd = wd[wd.origin.isin(sel_ap)]
    wc = wd.groupby("condition")[["flights", "cancelled", "dep_n", "dep15", "dep_sum"]].sum()
    wc["rate"] = wc.dep15 / wc.dep_n
    wc["cancel"] = wc.cancelled / wc.flights
    wc["mean"] = wc.dep_sum / wc.dep_n
    wc = wc.sort_values("rate")
    a, b = st.columns(2)
    for col, ycol, title, color, fmt in [(a, "rate", "% שהמריאו באיחור 15+", C1, ".0%"),
                                         (b, "cancel", "% טיסות שבוטלו", C2, ".1%")]:
        fig = go.Figure(go.Bar(y=wc.index, x=wc[ycol] * 100, orientation="h",
                               marker=dict(color=color, line=dict(color="white", width=2)),
                               text=[format(v, fmt) for v in wc[ycol]], textposition="outside", customdata=wc.flights,
                               hovertemplate="%{y}: %{x:.1f}%<br>%{customdata:,.0f} טיסות<extra></extra>"))
        style(fig, height=360, title=title, xaxis=dict(ticksuffix="%"))
        col.plotly_chart(fig, use_container_width=True)
    if "בהיר" in wc.index and "סופת רעמים" in wc.index:
        note(f"בשעה של סופת רעמים בשדה {wc.loc['סופת רעמים','rate']:.0%} מהטיסות מאחרות "
             f"ו-{wc.loc['סופת רעמים','cancel']:.0%} מבוטלות, לעומת {wc.loc['בהיר','rate']:.0%} ו-{wc.loc['בהיר','cancel']:.1%} "
             f"במזג אוויר בהיר. אבל רוב השעות בהירות, ולכן מזג אוויר קיצוני אחראי רק לחלק קטן מסך העיכובים.")

    st.subheader("מי אשם? פילוח דקות העיכוב לפי סיבה")
    x1, x2 = st.columns(2)
    by = x1.radio("לפי", ["חודש", "חברת תעופה", "שעת המראה", "יום בשבוע"], horizontal=True)
    norm = x2.radio("הצגה", ["% מהעיכוב", "דקות"], horizontal=True)
    key = {"חודש": "month", "חברת תעופה": "carrier", "שעת המראה": "dep_hour", "יום בשבוע": "dow"}[by]
    g = ct.groupby(key)[list(CAUSES)].sum()
    if key == "dow":
        g = g.reindex(DOW_ORDER)
    if key == "carrier":
        g = g.loc[(g.c_carrier / g.sum(axis=1)).sort_values().index]
    xl = {"month": lambda i: MONTHS[i - 1], "carrier": lambda i: NAMES.get(i, i),
          "dep_hour": lambda i: f"{i:02d}", "dow": lambda i: DOW[i]}[key]
    tt = g.sum(axis=1).replace(0, np.nan)
    fig = go.Figure()
    for c, (nm, col) in CAUSES.items():
        y = g[c] / tt * 100 if norm.startswith("%") else g[c] / 60
        fig.add_trace(go.Bar(x=[xl(i) for i in g.index], y=y, name=nm, marker=dict(color=col, line=dict(color="white", width=1)),
                             hovertemplate="%{x} · " + nm + (": %{y:.1f}%" if norm.startswith("%") else ": %{y:,.0f} שעות")
                                           + "<extra></extra>"))
    style(fig, barmode="stack", height=470, legend=dict(orientation="h", y=1.12), hovermode="x unified",
          yaxis=dict(title="% מדקות העיכוב" if norm.startswith("%") else "שעות עיכוב"), xaxis=dict(type="category"))
    plot(fig)
    note("WEATHER_DELAY של BTS כולל רק מזג אוויר קיצוני. מזג אוויר רגיל שמאט את התנועה נרשם תחת NAS. "
         "בפילוח לפי שעה רואים את הכחול (מטוס קודם) תופס חלק גדל והולך לאורך היום, וזה כדור השלג.")

# =====================================================================
# 4. לוח שנה
# =====================================================================
with tabs[3]:
    st.subheader("📅 כל יום בשנה: מתי המערכת קרסה?")
    met = st.radio("מדד", ["% ביטולים", "% באיחור 15+"], horizontal=True)
    dd = D["daily"]
    dd = dd[dd.carrier.isin(carriers)].groupby("date")[["flights", "cancelled", "dep_n", "dep15"]].sum()
    dd["v"] = (dd.cancelled / dd.flights) if "ביטול" in met else dd.dep15 / dd.dep_n
    dd = dd.reindex(pd.date_range("2024-01-01", "2024-12-31"))
    wk = ((dd.index - pd.Timestamp("2023-12-31")).days // 7)
    dw = (dd.index.dayofweek + 1) % 7
    fig = go.Figure(go.Heatmap(x=wk, y=dw, z=dd.v * 100, colorscale=SEQ, xgap=2, ygap=2,
                               customdata=np.c_[dd.index.strftime("%d/%m/%Y"), dd.flights.fillna(0)],
                               hovertemplate="%{customdata[0]}<br>" + met + ": %{z:.1f}%<br>%{customdata[1]:,.0f} טיסות<extra></extra>",
                               colorbar=dict(ticksuffix="%")))
    mt = [((pd.Timestamp(2024, m, 1) - pd.Timestamp("2023-12-31")).days // 7) for m in range(1, 13)]
    style(fig, height=300, xaxis=dict(tickvals=mt, ticktext=MONTHS, showgrid=False),
          yaxis=dict(tickvals=list(range(7)), ticktext=["א", "ב", "ג", "ד", "ה", "ו", "ש"], autorange="reversed", showgrid=False))
    plot(fig)
    top = dd.v.nlargest(5)
    note("הימים הקשים ביותר: " + " · ".join(f"{d:%d/%m} ({v:.0%})" for d, v in top.items()) +
         ". רוב השיאים הם סופות חורף (ינואר) והוריקנים (אוגוסט-אוקטובר), ושבוע ה-19-23 ביולי הוא תקלת המחשוב העולמית.")

    st.subheader("19 ביולי 2024: תקלת ה-CrowdStrike")
    dj = D["daily"]
    dj = dj[(dj.date >= "2024-07-12") & (dj.date <= "2024-07-31")]
    show = [c for c in ["DL", "9E", "UA", "AA", "WN"] if c in carriers]
    fig = go.Figure()
    for i, c in enumerate(show):
        s = dj[dj.carrier == c].sort_values("date")
        fig.add_trace(go.Scatter(x=s.date, y=s.cancelled / s.flights * 100, name=NAMES.get(c, c), mode="lines+markers",
                                 line=dict(width=3, color=[C1, C5, C3, C2, C4][i]),
                                 hovertemplate=NAMES.get(c, c) + " %{x|%d/%m}: %{y:.1f}% בוטלו<extra></extra>"))
    fig.add_vline(x=pd.Timestamp("2024-07-19").timestamp() * 1000, line=dict(color=INK2, dash="dot"))
    style(fig, height=400, yaxis=dict(title="% טיסות שבוטלו", ticksuffix="%"), legend=dict(orientation="h", y=1.1))
    plot(fig)
    note("Delta ו-Endeavor (חברת הבת האזורית שלה) ביטלו כ-40%-50% מהטיסות במשך ארבעה ימים. Southwest כמעט לא נפגעה. "
         "משרד התחבורה האמריקאי סיווג את האירוע כ'בשליטת החברה', ולכן הוא נספר באמינות של Delta.")

# =====================================================================
# 5. שדות
# =====================================================================
with tabs[4]:
    st.subheader("🛫 מאיפה הכי בטוח להמריא? 40 השדות הגדולים")
    ca = D["cube_airport"]
    ca = ca[ca.carrier.isin(carriers) & ca.month.between(*months) & (ca.origin40 != "OTHER")]
    ap = rates(ca.groupby("origin40")[SUMS].sum()).reset_index().sort_values("dep15_rate")
    fig = go.Figure(go.Bar(y=ap.origin40, x=ap.dep15_rate * 100, orientation="h",
                           marker=dict(color=ap.dep15_rate * 100, colorscale=SEQ, line=dict(color="white", width=1)),
                           customdata=np.c_[ap.flights, ap.cancel_rate * 100],
                           hovertemplate="%{y}: %{x:.1f}% באיחור<br>%{customdata[0]:,.0f} טיסות"
                                         "<br>ביטולים: %{customdata[1]:.2f}%<extra></extra>"))
    style(fig, height=900, xaxis=dict(title="% שהמריאו באיחור 15+", ticksuffix="%"), yaxis=dict(dtick=1))
    plot(fig)
    st.subheader("שדה מול שעה")
    sel = st.multiselect("שדות להשוואה", ap.origin40.tolist(), default=[a for a in ["ATL", "DFW", "LAX", "MCO"] if a in ap.origin40.tolist()])
    ah = D["airport_hour"]
    fig = go.Figure()
    for i, a in enumerate(sel[:6]):
        s = ah[(ah.origin40 == a) & ah.dep_hour.between(5, 23)].sort_values("dep_hour")
        fig.add_trace(go.Scatter(x=s.dep_hour, y=s.dep15 / s.dep_n * 100, name=a, mode="lines",
                                 line=dict(width=3, color=[C1, C2, C3, C4, C5, BLUE[6]][i]),
                                 hovertemplate=a + " %{x}:00 · %{y:.1f}%<extra></extra>"))
    style(fig, height=380, xaxis=dict(title="שעת המראה", dtick=2), yaxis=dict(title="% באיחור 15+", ticksuffix="%"),
          legend=dict(orientation="h", y=1.1))
    plot(fig)
    note("גרף 'שדה מול שעה' מציג את כל השנה וכל החברות, כי הטבלה המקובצת לא כוללת חתך של שדה × שעה × חברה.")

# =====================================================================
# 6. מסקנות
# =====================================================================
with tabs[5]:
    st.subheader("📋 המסקנות העיקריות (מתעדכנות לפי הסינון)")
    lg_all = F(D["legs"]).groupby("leg_c")[["n", "dep15"]].sum()
    fr2 = F(D["first_vs_rest"]).groupby("first_bin")[["n", "dep15"]].sum()
    fr2["r"] = fr2.dep15 / fr2.n
    crs = rates(ct.groupby("carrier")[SUMS].sum())
    st.markdown(f"""
1. **כדור השלג אמיתי, והוא מתגלגל דרך המטוס.** הטיסה הראשונה של מטוס ביום מאחרת ב-{lg_all.dep15.iloc[0]/lg_all.n.iloc[0]:.0%} מהמקרים,
   ובהמשך היום עד {(lg_all.dep15/lg_all.n).max():.0%}. כשהטיסה הראשונה בזמן, רק {fr2.r.get('בזמן/מוקדם', np.nan):.0%} מהטיסות
   הבאות של אותו מטוס מאחרות. כשהיא מאחרת בשעה עד שלוש שעות, {fr2.r.get("60-179 דק'", np.nan):.0%} מהן מאחרות.
2. **מה עוצר את הכדור: זמן על הקרקע.** אחרי נחיתה באיחור, מרווח מתוכנן של פחות מ-45 דקות מעביר כמעט את כל האיחור הלאה.
   מרווח של 90 דקות ומעלה בולע את רובו.
3. **ההמלצה לנוסע: לטוס מוקדם.** שעת ההמראה היא המנבא הפשוט והחזק ביותר לאיחור, יותר מבחירת החברה.
4. **אמינות חברות:** הכי אמינה היא {NAMES.get(crs.arr15_rate.idxmin())} ({crs.arr15_rate.min():.1%} איחורים),
   והכי פחות אמינה היא {NAMES.get(crs.arr15_rate.idxmax())} ({crs.arr15_rate.max():.1%}). חלק מהחברות זזות בדירוג בין הממוצע לבין
   אחוז האיחורים, ולכן הממוצע לבדו עלול להטעות.
5. **מזג אוויר:** סופת רעמים בשדה מכפילה ויותר את הסיכון לאיחור ואת הביטולים. אבל כ"סיבה רשמית", מזג אוויר קיצוני
   אחראי רק לכ-6% מדקות העיכוב. מזג אוויר רגיל מסתתר בקטגוריית NAS.
6. **אירועים חריגים:** תקלת ה-CrowdStrike ביולי 2024 השביתה את Delta לכמה ימים. אירוע אחד כזה מזיז את מדדי האמינות השנתיים.
""")

# =====================================================================
# 7. נתונים
# =====================================================================
with tabs[6]:
    q = D["quality"]
    st.subheader("מקורות")
    st.markdown("""
- **BTS - Reporting Carrier On-Time Performance**, כל 12 החודשים של 2024 (transtats.bts.gov). כולל מספר זנב, זמני המראה ונחיתה וסיבות עיכוב.
- **מזג אוויר שעתי** מתחנות ASOS ב-10 השדות הגדולים (Iowa Environmental Mesonet, אותן תחנות שמזינות את NOAA).
""")
    a, b, c, d = st.columns(4)
    a.metric("טיסות", f"{int(q['rows']):,}")
    b.metric("בוטלו", f"{int(q['cancelled']):,}")
    c.metric("הוסטו", f"{int(q['diverted']):,}")
    d.metric("מעברים מטוס→טיסה הבאה", f"{int(q['valid_turns']):,}")
    st.subheader("ניקוי ושיטה")
    st.markdown(f"""
- טיסות שבוטלו נשארות עם עיכוב NaN, לא 0. טיסות שהוסטו מסומנות בנפרד ({int(q['diverted']):,}).
- סיבות עיכוב מדווחות על ידי BTS רק לטיסות שנחתו באיחור של 15+ דקות. בשאר הטיסות הן NaN ("אין פירוט").
- **שרשור מטוסים:** לכל מספר זנב וכל יום, הטיסות ממוינות לפי שעת המראה מתוכננת. מעבר נחשב תקין רק אם המטוס נחת בשדה
  שממנו הוא ממריא, ואם המרווח המתוכנן חיובי. כך נוצרו {int(q['valid_turns']):,} מעברים.
- {int(q['no_tail']):,} טיסות ללא מספר זנב נשארו בניתוחים הכלליים ולא נכללו בניתוח המטוסים.
- **מזג אוויר:** תצפיות חצי-שעתיות הומרו לשעון המקומי של כל שדה, ולכל שעה נלקח המצב החמור ביותר. כל טיסה חוברה
  למזג האוויר בשדה המוצא בשעת ההמראה המתוכננת ({int(q['with_weather']):,} טיסות).
- **סקלביליות:** הנתונים המלאים (7 מיליון שורות) מצטמצמים לטבלאות סכומים מקובצות (כ-1 MB), כך שכל סינון בדשבורד
  מחושב מחדש במדויק ומיידית.
- **מגבלות:** הנתונים הם של טיסות פנים בארה"ב בלבד. סיווג הסיבה מדווח על ידי חברות התעופה עצמן. מזג האוויר נבדק רק ל-10 שדות.
""")
