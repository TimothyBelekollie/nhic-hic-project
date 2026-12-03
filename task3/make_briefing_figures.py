"""Plain-language figures for the Ministry briefing (Task 3). Run from the task3/ folder."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from hic import load_data_values, wide, flag_anomalies, clean_wide, impute_for_aggregation, CORE

OUT = Path(__file__).resolve().parent / "figures"; OUT.mkdir(exist_ok=True)
T2 = Path(__file__).resolve().parents[1] / "task2"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

W = wide(load_data_values()); F = flag_anomalies(W); Wc = clean_wide(W, F)
core9 = [c for c in CORE if c != "malaria_deaths_u5"]

# 1. Data quality: % of expected monthly values missing vs reported-but-unreliable
n = len(core9) * 24
missing = W.groupby("district")[core9].apply(lambda x: x.isna().values.sum()) / n * 100
unreliable = (W.groupby("district")[core9].count().sum(axis=1) - Wc.groupby("district")[core9].count().sum(axis=1)) / n * 100
dq = pd.DataFrame({"missing": missing, "unreliable": unreliable}).assign(total=lambda d: d.sum(axis=1)).sort_values("total")
fig, ax = plt.subplots(figsize=(7.2, 3.1))
ax.barh(dq.index, dq.missing, color="#9e9e9e", label="Not reported")
ax.barh(dq.index, dq.unreliable, left=dq.missing, color="#d62728", label="Reported, but not believable")
for i, (d, r) in enumerate(dq.iterrows()):
    ax.text(r.total + 0.4, i, f"{r.total:.0f}%", va="center", fontsize=8.5)
ax.set_xlabel("% of expected monthly figures, Jan 2025 – Dec 2026")
ax.set_title("Figure 1. Monthly figures missing or not believable, by district", fontsize=10.5, loc="left")
ax.legend(frameon=False, loc="lower right", fontsize=9); ax.set_xlim(0, dq.total.max() + 4)
plt.tight_layout(); plt.savefig(OUT / "fig1_data_quality.png", dpi=200); plt.close()

# 2. Burden: average monthly malaria new cases, coloured by group
cl = pd.read_csv(T2 / "district_clusters.csv").set_index("district")
cases = Wc.groupby("district").malaria_new_cases.mean().sort_values()
colour = {"High burden, data needs verification": "#c2185b",
          "High caseload, strong reporting and service continuity": "#2e7d32",
          "Mid burden, weak continuity of care": "#f57c00",
          "Low reported burden, weakest reporting": "#78909c"}
label = {"High burden, data needs verification": "High burden, figures need checking",
         "High caseload, strong reporting and service continuity": "High caseload, reliable reporting",
         "Mid burden, weak continuity of care": "Medium burden, patients drop out of care",
         "Low reported burden, weakest reporting": "Low reported burden, many reports missing"}
fig, ax = plt.subplots(figsize=(7.2, 3.1))
for i, (d, v) in enumerate(cases.items()):
    ax.barh(d, v, color=colour[cl.loc[d, "cluster_name"]])
    ax.text(v + 200, i, f"{v:,.0f}", va="center", fontsize=8.5)
handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in colour.values()]
ax.legend(handles, label.values(), frameon=False, fontsize=8, loc="lower right")
ax.set_xlabel("Average new malaria cases treated per month")
ax.set_title("Figure 2. Malaria caseload by district (Jan 2025 – Dec 2026)", fontsize=10.5, loc="left")
ax.set_xlim(0, cases.max() * 1.12)
plt.tight_layout(); plt.savefig(OUT / "fig2_burden.png", dpi=200); plt.close()

# 3. Outlook: last 12 months + next 3 with likely range
filled, _ = impute_for_aggregation(Wc, "malaria_new_cases")
nat = Wc.assign(f=filled.values).groupby("date").f.sum().loc["2026-01":]
fc = pd.read_csv(T2 / "forecast_output.csv"); fc["date"] = pd.to_datetime(fc.period.astype(str), format="%Y%m")
fig, ax = plt.subplots(figsize=(7.2, 2.9))
ax.plot(nat.index, nat / 1000, "o-", color="#424242", label="Reported (2026, gaps filled)")
ax.fill_between(fc.date, fc.lower_80 / 1000, fc.upper_80 / 1000, color="#d62728", alpha=.18, label="Likely range")
ax.plot([nat.index[-1]] + list(fc.date), [nat.iloc[-1] / 1000] + list(fc.forecast / 1000), "o--", color="#d62728", label="Expected")
for (d, v), off in zip(zip(fc.date, fc.forecast), [(-20, -14), (0, -18), (22, -14)]):
    ax.annotate(f"{v/1000:.0f},000", (d, v / 1000), xytext=off, textcoords="offset points", ha="center", fontsize=8.5, color="#d62728")
ax.axvspan(pd.Timestamp("2026-05-01") - pd.Timedelta(days=15), pd.Timestamp("2026-11-15"), color="#1565c0", alpha=.06)
ax.text(pd.Timestamp("2026-08-01"), 184, "rainy-season peak", ha="center", fontsize=8.5, color="#1565c0")
ax.set_ylabel("New cases per month\n(thousands)"); ax.set_ylim(0, 195); ax.set_xlim(None, pd.Timestamp("2027-04-10"))
ax.set_title("Figure 3. National malaria cases: 2026 and expected January–March 2027", fontsize=10.5, loc="left")
ax.legend(frameon=False, fontsize=8, loc="upper right")
import matplotlib.dates as mdates
ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y")); ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1,4,7,10]))
plt.tight_layout(); plt.savefig(OUT / "fig3_outlook.png", dpi=200); plt.close()

print(dq.round(1).sort_values("total", ascending=False).to_string())
print(cases.round(0).sort_values(ascending=False).to_string())
