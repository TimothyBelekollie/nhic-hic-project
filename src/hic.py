"""Shared loading and preparation helpers for the HIC take-home assignment.

All notebooks import from here so that every task works from exactly the same
tidy dataset. Input files are expected in ``data/`` (see data/README.md).
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

# Raw DHIS2 data element name -> short analysis key
DE_KEYS = {
    "ANC 1st visit": "anc1",
    "ANC 4th or more visits": "anc4",
    "Live births": "live_births",
    "BCG doses given": "bcg",
    "Penta1 doses given": "penta1",
    "Penta3 doses given": "penta3",
    "Measles doses given": "measles",
    "Malaria (Deaths < 5 yrs)": "malaria_deaths_u5",
    "Malaria referrals": "malaria_referrals",
    "Malaria treated at PHU with ACT < 24 hrs new": "mal_phu_act_lt24",
    "Malaria treated at PHU with ACT > 24 hrs new": "mal_phu_act_gt24",
    "Malaria treated at PHU without ACT < 24 hrs new": "mal_phu_noact_lt24",
    "Malaria treated at PHU without ACT > 24 hrs new": "mal_phu_noact_gt24",
    "Malaria treated in community with ACT <24 hrs new": "mal_comm_act_lt24",
    "Malaria treated in community with ACT >24 hrs new": "mal_comm_act_gt24",
}
MALARIA_NEW_PARTS = [k for k in DE_KEYS.values() if k.startswith("mal_")]

# The eight indicators analysed as headline series (malaria components are summed)
CORE = ["anc1", "anc4", "live_births", "bcg", "penta1", "penta3", "measles",
        "malaria_new_cases", "malaria_referrals", "malaria_deaths_u5"]


def load_org_units(path=DATA / "org_units.csv"):
    """Org unit hierarchy with the name of every ancestor resolved from the path."""
    ou = pd.read_csv(path)
    names = dict(zip(ou["id"], ou["name"]))
    parts = ou["path"].str.strip("/").str.split("/")
    for lvl, col in [(1, "national"), (2, "district"), (3, "chiefdom"), (4, "facility")]:
        ou[col] = parts.apply(lambda p, l=lvl: names.get(p[l - 1]) if len(p) >= l else None)
    ou["level_name"] = ou["level"].map({1: "national", 2: "district", 3: "chiefdom", 4: "facility"})
    ou["parent_id"] = parts.apply(lambda p: p[-2] if len(p) > 1 else None)
    return ou[["id", "name", "level", "level_name", "parent_id",
               "facility", "chiefdom", "district", "national", "path"]]


def load_data_values(path=DATA / "data_values.csv"):
    """Tidy (long) table: one row per district x indicator x month, including
    explicit NaN rows for months with no reported value (so missingness is visible).
    ``path`` may also be a DataFrame in the same layout as the Data Visualizer export."""
    raw = path.copy() if isinstance(path, pd.DataFrame) else pd.read_csv(path)
    raw = raw.rename(columns={"organisationunitid": "district_id",
                              "organisationunitname": "district", "periodid": "period"})
    long = raw.melt(id_vars=["district_id", "district", "period"],
                    value_vars=list(DE_KEYS), var_name="indicator_name", value_name="value")
    long["indicator"] = long["indicator_name"].map(DE_KEYS)
    long["period"] = long["period"].astype(str)
    long["date"] = pd.to_datetime(long["period"], format="%Y%m")
    long["value"] = pd.to_numeric(long["value"], errors="coerce")
    return long.sort_values(["indicator", "district", "date"]).reset_index(drop=True)


def wide(long, indicators=None):
    """District-month rows x indicator columns, plus the derived malaria total."""
    w = long.pivot(index=["district", "date"], columns="indicator", values="value")
    parts = w[MALARIA_NEW_PARTS]
    # total new malaria cases: sum of the six 'new' treatment categories; NaN only if all six missing
    w["malaria_new_cases"] = parts.sum(axis=1, min_count=1)
    w.columns.name = None
    w = w.reset_index()
    w.insert(2, "period", w["date"].dt.strftime("%Y%m"))
    return w if indicators is None else w[["district", "date", "period"] + indicators]


def core_long(long):
    """Long table restricted to the CORE indicators (with malaria_new_cases derived)."""
    w = wide(long, CORE)
    return w.melt(id_vars=["district", "date", "period"], var_name="indicator", value_name="value")


def indicator_metadata(de_path=DATA / "dataElements.csv"):
    """indicators.csv: DHIS2 metadata joined with programme area and plausible range.

    DHIS2 does not store programme area or expected range on data elements, so those
    two columns are analyst-defined and documented here.
    """
    de = pd.read_csv(de_path)
    uid = dict(zip(de["name"], de["id"]))
    area = lambda k: ("Malaria" if "mal" in k else "Immunisation"
                      if k in ("bcg", "penta1", "penta3", "measles") else "Maternal health")
    rows = []
    for name, key in DE_KEYS.items():
        rows.append(dict(indicator=key, indicator_name=name, dhis2_uid=uid.get(name, ""),
                         source="DHIS2 data element (Totals only)", programme_area=area(key),
                         unit="count / month", expected_min=0, expected_max=np.nan,
                         consistency_rule=""))
    meta = pd.DataFrame(rows).set_index("indicator")
    meta.loc["anc4", "consistency_rule"] = "should not exceed ANC 1st visit in the same month by a wide margin"
    meta.loc["penta3", "consistency_rule"] = "should not exceed Penta1 (drop-out cannot be strongly negative)"
    meta.loc["malaria_deaths_u5", "consistency_rule"] = "should be far below new malaria cases"
    derived = pd.DataFrame([
        dict(indicator="malaria_new_cases", indicator_name="Malaria new cases (all treatment types)",
             dhis2_uid="", source="derived: sum of the six 'Malaria treated ... new' elements",
             programme_area="Malaria", unit="count / month", expected_min=0, expected_max=np.nan,
             consistency_rule="treated cases only; follow-up visits excluded to avoid double counting"),
        dict(indicator="anc4_anc1_pct", indicator_name="ANC4 as % of ANC1", dhis2_uid="",
             source="derived: anc4 / anc1 x 100", programme_area="Maternal health", unit="percent",
             expected_min=0, expected_max=100, consistency_rule="values > 100 are implausible"),
        dict(indicator="penta_dropout_pct", indicator_name="Penta1 to Penta3 drop-out (%)", dhis2_uid="",
             source="derived: (penta1 - penta3) / penta1 x 100", programme_area="Immunisation",
             unit="percent", expected_min=-10, expected_max=100,
             consistency_rule="below -10% means more third doses than first doses: implausible"),
    ]).set_index("indicator")
    return pd.concat([meta, derived]).reset_index()


NICE = {
    "anc1": "ANC 1st visit", "anc4": "ANC 4th+ visit", "live_births": "Live births",
    "bcg": "BCG doses", "penta1": "Penta1 doses", "penta3": "Penta3 doses",
    "measles": "Measles doses", "malaria_new_cases": "Malaria new cases",
    "malaria_referrals": "Malaria referrals", "malaria_deaths_u5": "Malaria deaths <5",
}


# ----------------------------------------------------------------------------------
# Data quality rules (Task 1) and cleaning (Task 2)
# ----------------------------------------------------------------------------------
Z_THRESHOLD = 3.5        # Iglewicz & Hoaglin modified z-score cut-off
COLLAPSE_SHARE = 0.25    # value below 25% of the district's own median = implausible collapse


def _robust_z(s):
    med = s.median()
    mad = (s - med).abs().median()
    return 0.6745 * (s - med) / mad if mad and mad > 0 else s * np.nan


def flag_anomalies(W):
    """Apply four rules to the district-month wide table and return one row per flag.

    R1 robust z-score   |modified z| > 3.5 within the district's own 24-month series
    R2 collapse         value < 25% of the district's own median (only for series with median >= 200)
    R3 consistency      Penta3 > 1.1 x Penta1, ANC4 > ANC1, live births > 1.5 x ANC1
    R4 copied month     every reported core value identical to another month of the series
    """
    long = W.melt(id_vars=["district", "date", "period"], value_vars=CORE,
                  var_name="indicator", value_name="value").dropna(subset=["value"])
    g = long.groupby(["district", "indicator"])["value"]
    long["rz"] = g.transform(_robust_z)
    long["med"] = g.transform("median")
    flags = []

    r1 = long[long["rz"].abs() > Z_THRESHOLD]
    for r in r1.itertuples():
        side = "high" if r.rz > 0 else "low"
        flags.append((r.district, r.indicator, r.period, r.value, "R1_robust_z",
                      f"unusually {side} for this district (modified z = {r.rz:.1f}; usual level ~{r.med:,.0f})"))

    r2 = long[(long["med"] >= 200) & (long["value"] < COLLAPSE_SHARE * long["med"])]
    for r in r2.itertuples():
        flags.append((r.district, r.indicator, r.period, r.value, "R2_collapse",
                      f"implausibly low: {r.value / r.med:.0%} of the district's usual level (~{r.med:,.0f}); "
                      "likely a partial/placeholder report - verify with the district"))

    checks = [("penta3", "penta1", 1.1, "more Penta3 than Penta1 doses ({a:,.0f} vs {b:,.0f}): drop-out cannot be negative"),
              ("anc4", "anc1", 1.0, "more ANC4+ than ANC1 visits ({a:,.0f} vs {b:,.0f})"),
              ("live_births", "anc1", 1.5, "live births far exceed ANC1 visits ({a:,.0f} vs {b:,.0f})")]
    for num, den, k, text in checks:
        bad = W[W[num] > k * W[den]]
        for r in bad.itertuples():
            a, b = getattr(r, num), getattr(r, den)
            flags.append((r.district, num, r.period, a, "R3_consistency", text.format(a=a, b=b)))

    # R4: a district-month whose whole vector of reported values repeats another month
    for d, grp in W.groupby("district"):
        vecs = {}
        for r in grp.sort_values("date").itertuples():
            vals = tuple(getattr(r, c) for c in CORE)
            if sum(pd.notna(v) for v in vals) < 3:
                continue
            key = tuple(-1 if pd.isna(v) else v for v in vals)
            if key in vecs:
                n = sum(pd.notna(v) for v in vals)
                flags.append((d, "all_core_indicators", r.period, n, "R4_copied_month",
                              f"all {n} reported values identical to {vecs[key]}: likely copied/duplicated entry "
                              "(value column = number of identical indicators)"))
            else:
                vecs[key] = r.period
            # 2026 often copies 2025 with Mar/Apr and Oct/Nov swapped, so compare against all earlier months

    out = pd.DataFrame(flags, columns=["district", "indicator", "period", "value", "rule", "flag_reason"])
    return out.sort_values(["rule", "district", "indicator", "period"]).reset_index(drop=True)


def clean_wide(W, flags, rules=("R1_robust_z", "R2_collapse", "R3_consistency")):
    """Set values flagged as implausible to NaN.

    R1 flags are only removed when they are *low* outliers or when the same point also fails
    R2/R3: a high month can be a genuine outbreak or campaign, so we do not delete it.
    R4 copied months are kept (values are plausible) but disclosed as a limitation.
    """
    Wc = W.copy()
    f = flags[flags["rule"].isin(rules)]
    keep_high = f["rule"].eq("R1_robust_z") & f["flag_reason"].str.contains("unusually high")
    f = f[~keep_high]
    for r in f.itertuples():
        if r.indicator in Wc.columns:
            Wc.loc[(Wc["district"] == r.district) & (Wc["period"] == r.period), r.indicator] = np.nan
    return Wc


def impute_for_aggregation(Wc, col):
    """Fill missing district-months for national totals.

    1st choice: same calendar month in the other year (the series is strongly seasonal);
    otherwise the district's median for that indicator. Returns (filled series, was_imputed mask).
    """
    df = Wc[["district", "date", col]].copy()
    df["month"] = df["date"].dt.month
    same_month = df.groupby(["district", "month"])[col].transform("mean")
    dist_med = df.groupby("district")[col].transform("median")
    filled = df[col].fillna(same_month).fillna(dist_med)
    return filled, df[col].isna()


def load_population(path=DATA / "population.csv"):
    """Optional: district Total Population (2025) from the DHIS2 analytics API.
    Returns a Series indexed by district name, or None if the file is absent."""
    if not Path(path).exists():
        return None
    p = pd.read_csv(path)
    ou = load_org_units()
    id2name = dict(zip(ou["id"], ou["name"]))
    names = set(ou.loc[ou.level == 2, "name"])
    ou_col = next(c for c in p.columns if p[c].astype(str).isin(set(id2name) | names).any())
    dx_col = next((c for c in p.columns if c.lower().startswith("data")), None)
    val_col = next(c for c in p.columns if c.lower() == "value")
    if dx_col is not None:
        p = p[p[dx_col].astype(str).isin(["WUg3MYWQ7pt", "Total Population"])]
    p["district"] = p[ou_col].map(lambda v: id2name.get(v, v))
    s = p[p["district"].isin(names)].groupby("district")[val_col].sum()
    return s if len(s) else None


# ----------------------------------------------------------------------------------
# Live extraction from the DHIS2 Web API (used by the Streamlit dashboard)
# ----------------------------------------------------------------------------------
DE_UIDS = {
    "ANC 1st visit": "fbfJHSPpUQD", "ANC 4th or more visits": "hfdmMSPBgLG", "Live births": "gQNFkFkObU8",
    "BCG doses given": "s46m5MS0hxu", "Penta1 doses given": "fClA2Erf6IO", "Penta3 doses given": "n6aMJNLdvep",
    "Measles doses given": "YtbsuPPo010", "Malaria (Deaths < 5 yrs)": "r6nrJANOqMw",
    "Malaria referrals": "hnwWyM4gDSg",
    "Malaria treated at PHU with ACT < 24 hrs new": "AFM5H0wNq3t",
    "Malaria treated at PHU with ACT > 24 hrs new": "d92E7cpMvdl",
    "Malaria treated at PHU without ACT < 24 hrs new": "nmh0BSu3vaV",
    "Malaria treated at PHU without ACT > 24 hrs new": "EGUJY3jQdJ6",
    "Malaria treated in community with ACT <24 hrs new": "x8gsvCKjGdZ",
    "Malaria treated in community with ACT >24 hrs new": "kcbTUfABUck",
}
ROOT_OU = "ImspTQPwCqd"  # Sierra Leone


class DHIS2AuthError(Exception):
    """Raised when DHIS2 rejects the username/password."""


def fetch_dhis2(base, user, password, periods=None, timeout=120):
    """Pull the same district x month x data element table from the analytics API and return
    it in the Data Visualizer export layout, so it flows through load_data_values().

    No credentials are stored in this code: the caller (the dashboard's sign-in form) passes
    them in, and they are used for this one request only."""
    import requests
    if not (base and user and password):
        raise ValueError("DHIS2 server address, username and password are all required")
    periods = periods or [f"{y}{m:02d}" for y in (2025, 2026) for m in range(1, 13)]
    r = requests.get(f"{base.rstrip('/')}/api/analytics.json", auth=(user, password), timeout=timeout, params={
        "dimension": [f"dx:{';'.join(DE_UIDS.values())}", f"pe:{';'.join(periods)}", f"ou:{ROOT_OU};LEVEL-2"],
        "displayProperty": "NAME", "skipMeta": "false"})
    if r.status_code in (401, 403):
        raise DHIS2AuthError("DHIS2 rejected the username or password")
    r.raise_for_status()
    js = r.json()
    hdr = [h["name"] for h in js["headers"]]
    df = pd.DataFrame(js["rows"], columns=hdr)
    items = js["metaData"]["items"]
    name_by_uid = {v: k for k, v in DE_UIDS.items()}
    df["de"] = df["dx"].map(name_by_uid)
    df["value"] = pd.to_numeric(df["value"])
    out = df.pivot_table(index=["ou", "pe"], columns="de", values="value", aggfunc="sum").reset_index()
    grid = pd.MultiIndex.from_product([sorted(df["ou"].unique()), periods], names=["ou", "pe"]).to_frame(index=False)
    out = grid.merge(out, on=["ou", "pe"], how="left")
    for c in DE_KEYS:
        if c not in out:
            out[c] = np.nan
    out.insert(1, "organisationunitname", out["ou"].map(lambda u: items.get(u, {}).get("name", u)))
    return out.rename(columns={"ou": "organisationunitid", "pe": "periodid"})