"""HIC district health intelligence dashboard (bonus deliverable).

Run locally:   streamlit run app/streamlit_app.py
Data source:   the visitor signs in to a DHIS2 server (live Web API), or uses data/data_values.csv
               when that file exists locally. No credentials or data are stored in the repository:
               the login lives only in the visitor's browser session (st.session_state) and is
               discarded on sign-out or when the tab is closed.
All indicators, quality rules and models are the same ones used in the Task 1–2 notebooks (src/hic.py).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import statsmodels.api as sm
import streamlit as st
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from hic import (CORE, DATA, NICE, DHIS2AuthError, clean_wide, fetch_dhis2, flag_anomalies,
                 impute_for_aggregation, load_data_values, wide)

st.set_page_config(page_title="HIC District Health Intelligence", page_icon="📊", layout="wide")
CORE9 = [c for c in CORE if c != "malaria_deaths_u5"]


# ------------------------------------------------------------------ data / sign-in
DEMO_URL = "https://play.im.dhis2.org/dev"
CSV = DATA / "data_values.csv"
ss = st.session_state


def load_live(base, user, password):
    """Fetch from DHIS2 and keep the result in THIS visitor's session only.
    Deliberately not @st.cache_data: that cache is shared by every visitor of the app."""
    with st.spinner("Signing in and downloading data from DHIS2…"):
        raw = fetch_dhis2(base, user, password)
    ss.raw, ss.source_label = raw, f"Live DHIS2 API ({base})"
    ss.creds = {"base": base, "user": user, "password": password}   # kept in memory for ↻ Refresh


def sign_out():
    for k in ("raw", "source_label", "creds"):
        ss.pop(k, None)


def login_screen():
    st.title("District Health Intelligence")
    st.markdown("Sign in to a **DHIS2** server to load 24 months of district data live from its Web API.")
    left, right = st.columns([3, 2])
    with left.form("login"):
        base = st.text_input("DHIS2 server address", value=DEMO_URL)
        user = st.text_input("Username")
        password = st.text_input("Password", type="password")
        ok = st.form_submit_button("Sign in and load data", type="primary")
    right.info("**For reviewers:** this app runs on the public DHIS2 demo server. "
               "Use the demo login shared in the submission email.\n\n"
               "Your login is used only to call the DHIS2 API. It is kept in this browser session's "
               "memory, never saved to disk or the repository, and is cleared when you sign out or "
               "close the tab.")
    if CSV.exists() and right.button("Use local CSV instead"):
        ss.raw, ss.source_label = pd.read_csv(CSV), "Local CSV export (data/data_values.csv)"
        st.rerun()
    if ok:
        try:
            load_live(base.strip(), user.strip(), password)
            st.rerun()
        except DHIS2AuthError:
            st.error("DHIS2 rejected that username or password.")
        except ValueError as e:
            st.warning(str(e))
        except Exception as e:  # network down, demo server resetting, wrong address…
            st.error(f"Could not reach DHIS2 at {base} ({type(e).__name__}). "
                     "Check the address, or try again in a few minutes: the public demo server resets periodically.")
    st.stop()


if "raw" not in ss:
    login_screen()


@st.cache_data(show_spinner=False)
def prepare(raw):
    W = wide(load_data_values(raw))
    F = flag_anomalies(W)
    Wc = clean_wide(W, F)
    return W, F, Wc


def forecast(series, h=3, K=2):
    y = np.log(series.values)
    t = np.arange(len(y))

    def X(t, mo):
        d = {"c": np.ones(len(t)), "t": t}
        for k in range(1, K + 1):
            d[f"s{k}"] = np.sin(2 * np.pi * k * mo / 12)
            d[f"k{k}"] = np.cos(2 * np.pi * k * mo / 12)
        return pd.DataFrame(d)

    m = sm.OLS(y, X(t, series.index.month.values)).fit()
    fut = pd.date_range(series.index[-1] + pd.offsets.MonthBegin(1), periods=h, freq="MS")
    p = m.get_prediction(X(np.arange(len(y), len(y) + h), fut.month.values)).summary_frame(alpha=0.2)
    out = pd.DataFrame({"forecast": np.exp(p["mean"].values), "low": np.exp(p["obs_ci_lower"].values),
                        "high": np.exp(p["obs_ci_upper"].values)}, index=fut)
    return out, pd.Series(np.exp(m.fittedvalues), index=series.index)


# ------------------------------------------------------------------ sidebar
st.sidebar.title("📊 HIC Dashboard")
raw, source_label = ss.raw, ss.source_label
W, F, Wc = prepare(raw)
districts = sorted(W.district.unique())
st.sidebar.caption(f"**Source:** {source_label}")
if "creds" in ss:
    st.sidebar.caption(f"Signed in as **{ss.creds['user']}**")
st.sidebar.caption(f"{len(districts)} districts · {W.date.min():%b %Y} – {W.date.max():%b %Y}")
c1, c2 = st.sidebar.columns(2)
if "creds" in ss and c1.button("↻ Refresh"):
    try:
        load_live(**ss.creds)
    except Exception as e:
        st.sidebar.error(f"Refresh failed ({type(e).__name__})")
    st.rerun()
if c2.button("Sign out" if "creds" in ss else "Change source"):
    sign_out()
    st.rerun()
st.sidebar.markdown("---")
st.sidebar.caption("Built by Tim Belekollie for the NHIC Data Scientist assessment. "
                   "Same rules and models as the submitted notebooks.")

st.title("District Health Intelligence: data quality, burden and malaria outlook")

# ------------------------------------------------------------------ KPIs
filled, imputed = impute_for_aggregation(Wc, "malaria_new_cases")
nat = Wc.assign(f=filled.values).groupby("date").f.sum()
fc, fit = forecast(nat)
completeness = W[CORE9].notna().values.mean() * 100
real_flags = F[F.rule != "R4_copied_month"]

k1, k2, k3, k4 = st.columns(4)
k1.metric("Reporting completeness", f"{completeness:.0f}%", help="Share of district-month-indicator cells with a value")
k2.metric("Data-quality flags", f"{len(F):,}", f"{len(real_flags)} value-level · {len(F) - len(real_flags)} copied months",
          delta_color="off")
k3.metric("Malaria cases, last 12 months", f"{nat.iloc[-12:].sum() / 1e6:.2f} M", help="Cleaned; missing district-months imputed")
k4.metric("Expected next 3 months", f"{fc.forecast.sum() / 1000:,.0f}k",
          f"{(fc.forecast.sum() / nat.iloc[-12:-9].sum() - 1) * 100:+.0f}% vs same months last year", delta_color="inverse")

tab1, tab2, tab3, tab4 = st.tabs(["🩺 Data quality", "🦟 Disease burden", "📈 Malaria outlook", "🗂️ District groups"])

# ------------------------------------------------------------------ Data quality
with tab1:
    c1, c2 = st.columns([3, 2])
    comp = (W.groupby("district")[CORE].apply(lambda x: x.notna().mean()) * 100).rename(columns=NICE)
    fig = px.imshow(comp.round(0), text_auto=True, color_continuous_scale="RdYlGn", zmin=0, zmax=100,
                    aspect="auto", labels=dict(color="% reported"),
                    title="Completeness: % of months reported, by district and indicator")
    fig.update_layout(height=470, margin=dict(l=0, r=0, t=50, b=0))
    c1.plotly_chart(fig, use_container_width=True)

    n_rep = W.groupby("date")[CORE9].count()
    fig = go.Figure()
    for col in ["anc1", "malaria_new_cases", "penta1"]:
        fig.add_scatter(x=n_rep.index, y=n_rep[col], mode="lines+markers", name=NICE[col])
    fig.add_hline(y=len(districts), line_dash="dot", line_color="grey")
    fig.update_layout(title="Districts reporting each month", height=470, yaxis_title=f"of {len(districts)}",
                      margin=dict(l=0, r=0, t=50, b=0), legend=dict(orientation="h", y=-0.15))
    c2.plotly_chart(fig, use_container_width=True)

    st.subheader("Flagged data points")
    f1, f2, f3 = st.columns(3)
    rules = f1.multiselect("Rule", sorted(F.rule.unique()), default=["R1_robust_z", "R2_collapse", "R3_consistency"])
    dsel = f2.multiselect("District", districts)
    isel = f3.multiselect("Indicator", sorted(F.indicator.unique()))
    view = F[F.rule.isin(rules)]
    if dsel:
        view = view[view.district.isin(dsel)]
    if isel:
        view = view[view.indicator.isin(isel)]
    st.dataframe(view, use_container_width=True, hide_index=True, height=320)
    st.download_button("Download flags (CSV)", view.to_csv(index=False), "anomaly_flags.csv", "text/csv")
    with st.expander("How the rules work"):
        st.markdown("""
* **R1 robust z-score**: |modified z| > 3.5 within the district's own series (median/MAD, robust to the bad points themselves)
* **R2 collapse**: value below 25% of the district's usual level (catches placeholder / partial reports)
* **R3 consistency**: Penta3 > 1.1 × Penta1, ANC4 > ANC1, births > 1.5 × ANC1
* **R4 copied month**: whole district-month identical to an earlier month (copy-forward entry)
""")

    st.subheader("Explore a district")
    d = st.selectbox("District", districts, index=districts.index("Pujehun") if "Pujehun" in districts else 0)
    ind = st.selectbox("Indicator", CORE, format_func=NICE.get)
    s = W[W.district == d].set_index("date")[ind]
    fl = F[(F.district == d) & (F.indicator == ind)]
    fig = go.Figure(go.Scatter(x=s.index, y=s, mode="lines+markers", name=NICE[ind]))
    if len(fl):
        fd = pd.to_datetime(fl.period.astype(str), format="%Y%m")
        fig.add_scatter(x=fd, y=fl.value, mode="markers", marker=dict(size=14, color="red", symbol="circle-open", line_width=2),
                        name="flagged", text=fl.flag_reason, hovertemplate="%{text}<extra></extra>")
    fig.update_layout(height=340, title=f"{NICE[ind]}: {d}", margin=dict(l=0, r=0, t=40, b=0))
    st.plotly_chart(fig, use_container_width=True)

# ------------------------------------------------------------------ Burden
with tab2:
    g = Wc.groupby("district")
    burden = pd.DataFrame({
        "Malaria cases / month": g.malaria_new_cases.mean(),
        "Malaria per 100 ANC1": g.malaria_new_cases.sum() / g.anc1.sum() * 100,
        "ANC4 as % of ANC1": g.anc4.sum() / g.anc1.sum() * 100,
        "Penta1→3 drop-out %": (g.penta1.sum() - g.penta3.sum()) / g.penta1.sum() * 100,
        "Completeness %": W.groupby("district")[CORE9].apply(lambda x: x.notna().values.mean() * 100),
    }).round(1)
    metric = st.radio("Rank districts by", list(burden.columns)[:4], horizontal=True)
    b = burden.sort_values(metric)
    fig = px.bar(b, x=metric, y=b.index, orientation="h", color="Completeness %", color_continuous_scale="RdYlGn",
                 range_color=[75, 100], text=metric, title=f"{metric} (colour = reporting completeness)")
    fig.update_layout(height=480, yaxis_title="", margin=dict(l=0, r=0, t=50, b=0))
    st.plotly_chart(fig, use_container_width=True)
    st.caption("ANC 1st visits track the number of pregnancies and are used as a proxy for population size. "
               "Low burden together with low completeness (red) may mean under-reporting rather than low disease.")
    mw = Wc.pivot_table(index="district", columns="date", values="malaria_new_cases")
    fig = px.imshow(mw, aspect="auto", color_continuous_scale="Reds", labels=dict(color="cases"),
                    title="Malaria new cases by district and month (blank = missing / removed by cleaning)")
    fig.update_layout(height=430, margin=dict(l=0, r=0, t=50, b=0))
    st.plotly_chart(fig, use_container_width=True)

# ------------------------------------------------------------------ Outlook
with tab3:
    scope = st.selectbox("Area", ["National"] + districts)
    if scope == "National":
        series, fcs, fits = nat, fc, fit
    else:
        f_, _ = impute_for_aggregation(Wc, "malaria_new_cases")
        series = Wc.assign(f=f_.values).query("district == @scope").set_index("date").f
        fcs, fits = forecast(series)
    fig = go.Figure()
    fig.add_scatter(x=series.index, y=series, mode="lines+markers", name="Reported (cleaned, gaps filled)", line_color="#444")
    fig.add_scatter(x=fits.index, y=fits.values,
                    mode="lines", name="Model fit", line=dict(color="#1f77b4", width=1))
    fig.add_scatter(x=list(fcs.index) + list(fcs.index[::-1]), y=list(fcs.high) + list(fcs.low[::-1]),
                    fill="toself", fillcolor="rgba(214,39,40,0.18)", line_color="rgba(0,0,0,0)", name="Likely range (80%)")
    fig.add_scatter(x=fcs.index, y=fcs.forecast, mode="lines+markers+text", name="Forecast", line=dict(color="#d62728", dash="dash"),
                    text=[f"{v:,.0f}" for v in fcs.forecast], textposition="top center")
    fig.update_layout(height=460, title=f"Malaria new cases: {scope}", yaxis_title="cases / month",
                      margin=dict(l=0, r=0, t=50, b=0), legend=dict(orientation="h", y=-0.15))
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(fcs.round(0).rename_axis("month").reset_index().assign(month=lambda d: d.month.dt.strftime("%b %Y")),
                 hide_index=True)
    st.info("Model: log-linear trend + Fourier seasonality (same as Task 2). In this demo database most of 2026 repeats 2025, "
            "so the model effectively learns one season; ranges reflect within-year variation only.")

# ------------------------------------------------------------------ Clusters
with tab4:
    feat = burden.copy()
    feat["DQ flags / 100 values"] = (F[F.rule.isin(["R1_robust_z", "R2_collapse", "R3_consistency"])].groupby("district").size()
                                     .reindex(feat.index, fill_value=0) / W.groupby("district")[CORE9].count().sum(axis=1) * 100)
    X = feat.copy()
    X["Malaria cases / month"] = np.log(X["Malaria cases / month"])
    Xs = StandardScaler().fit_transform(X)
    sils = {k: silhouette_score(Xs, KMeans(k, n_init=50, random_state=42).fit_predict(Xs)) for k in range(2, 7)}
    k = st.slider("Number of groups", 2, 6, max(sils, key=sils.get), help="Default = highest silhouette score")
    feat["group"] = (KMeans(k, n_init=50, random_state=42).fit_predict(Xs) + 1).astype(str)
    c1, c2 = st.columns([3, 2])
    fig = px.scatter(feat.reset_index(), x="Malaria per 100 ANC1", y="Completeness %", size="Malaria cases / month",
                     color="group", text="district", title="District groups: burden vs reporting completeness")
    fig.update_traces(textposition="top center")
    fig.update_layout(height=480, margin=dict(l=0, r=0, t=50, b=0))
    c1.plotly_chart(fig, use_container_width=True)
    c2.markdown(f"**Silhouette by k:** " + ", ".join(f"k={a}: {b:.2f}" for a, b in sils.items()))
    c2.dataframe(feat.groupby("group").mean(numeric_only=True).round(1).T, use_container_width=True)
    st.dataframe(feat.sort_values("group"), use_container_width=True)