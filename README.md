# HIC Data Scientist Take-Home: District Data Quality, Burden & Malaria Outlook

**Candidate:** Tim Belekollie · **Submitted:** 3 December 2026
**Data:** DHIS2 demo instance (Sierra Leone HMIS), `https://play.im.dhis2.org/dev`, extracted 2 December 2026

| Task                  | Deliverables                                                                                                                                                                                                                                             |
| --------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. EDA & data quality | [`task1/task1_eda.ipynb`](task1/task1_eda.ipynb), [`task1/anomaly_flags.csv`](task1/anomaly_flags.csv)                                                                                                                                                 |
| 2. Modelling          | [`task2/task2_modelling.ipynb`](task2/task2_modelling.ipynb), [`task2/forecast_output.csv`](task2/forecast_output.csv), [`task2/district_clusters.csv`](task2/district_clusters.csv)                                                                  |
| 3. Ministry briefing  | [`task3/ministry_briefing.docx`](task3/ministry_briefing.docx)                                                                                                                                                                                          |
| Bonus: dashboard      | [`app/streamlit_app.py`](app/streamlit_app.py), an interactive Streamlit dashboard with a DHIS2 sign-in screen that pulls data **live** from the DHIS2 Web API.<br />View Here: [tim-nhic-hic.streamlit.app](https://tim-nhic-hic.streamlit.app/) |

## Key findings

1. **Most of 2026 repeats 2025.** 110 of 148 reported 2026 district-months (74%) are exact copies of a 2025 month, and 95% match on the maternal and malaria values, with March↔April and October↔November swapped. A rule-based "copied month" check (R4) catches this. It means 2026 adds almost no independent information.
2. **Systemic reporting failures look like declines.** No district reported immunisation in Oct–Dec 2026, and 2–3 districts miss each year-end month. Pujehun submits near-zero placeholder values (6–8 ANC visits against ~1,050 normally) that count as "reported".
3. **Malaria is strongly seasonal**, low in Jan–Apr and high in May–Nov. The forecast for Jan–Mar 2027 is **~74k / 58k / 65k** new cases nationally (≈197k for the quarter, with an 80% range of roughly 45k–96k per month). There is no significant trend.
4. **Four district groups** (k-means, k = 4 by silhouette, confirmed by Ward clustering, ARI = 0.82): high burden with data needing verification (Bo, Pujehun); high caseload with strong reporting (Kailahun, Kenema, Moyamba, Western Area); mid burden with weak continuity of care (Bombali, Kambia, Port Loko, Tonkolili); low *reported* burden with the weakest reporting (Bonthe, Koinadugu, Kono).

## Setup

```bash
python -m venv .venv && source .venv/bin/activate      # Python 3.10–3.13 (tested on 3.13)
pip install -r requirements.txt
# put the three extracted files in data/ (see data/README.md), then:
cd task1 && jupyter nbconvert --to notebook --execute --inplace task1_eda.ipynb && cd ..
cd task2 && jupyter nbconvert --to notebook --execute --inplace task2_modelling.ipynb && cd ..
streamlit run app/streamlit_app.py                     # optional dashboard
```

Run Task 1 before Task 2, because Task 1 writes `data/indicators.csv`. Both notebooks import shared, tested logic from [`src/hic.py`](src/hic.py) (loading, derived indicators, anomaly rules, cleaning and imputation), so every task and the dashboard use identical definitions.

**Rebuilding the briefing (optional):** `cd task3 && python make_briefing_figures.py && node build_briefing.js`. This needs Node.js and the `docx` npm package. The submitted `.docx` is already built.

**Library versions** (pinned in `requirements.txt`): pandas 2.2.3 · numpy 2.1.3 · scipy 1.14.1 · scikit-learn 1.6.1 · statsmodels 0.14.4 · matplotlib 3.9.4 · seaborn 0.13.2 · streamlit 1.45.1 · plotly 6.0.1. Everything was re-run from scratch in a fresh virtual environment with exactly these versions before submission.

## Data extraction

The data was extracted manually from the DHIS2 demo, then cross-checked against the API metadata:

1. **`data_values.csv`**: Data Visualizer → Pivot table. Data = 15 data elements (*Totals only*), Period = fixed months Jan 2025 – Dec 2026, Org unit = Sierra Leone at level *District*, with Org unit and Period in rows. Downloaded as Table layout → CSV.
2. **`org_units.csv`**: `GET /api/organisationUnits.csv?paging=false&fields=id,name,level,path` (1 national, 13 districts, 152 chiefdoms, 1,166 facilities).
3. **`indicators.csv`**: built in Task 1 from `GET /api/dataElements.csv?paging=false&fields=id,name` (official UIDs) plus analyst-defined *programme area*, *unit*, *expected range* and *consistency rule*. DHIS2 does not store programme area or expected range on data elements.

`src/hic.py::fetch_dhis2(base, user, password)` reproduces step 1 through the Analytics API. A test with a simulated API response confirmed it reproduces the CSV exactly, and the dashboard uses it after sign-in.

**Indicators:** ANC 1st visit, ANC 4th+ visits, Live births, BCG, Penta1, Penta3, Measles doses, Malaria referrals, Malaria deaths < 5, and **Malaria new cases**. The last one is derived as the sum of the six *"Malaria treated … new"* elements; follow-up visits are excluded to avoid double counting.

## Significant analytical choices

| Choice                                                                               | Reason                                                                                                              |
| ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------- |
| Missing = not reported, never zero                                                   | An empty DHIS2 cell means no value was entered                                                                      |
| Robust (median/MAD) z-scores within each district                                    | District sizes differ ~7×; mean/SD would be distorted by the very outliers being sought                            |
| Extra "collapse" rule (< 25% of district median)                                     | Robust z misses placeholder values when they make up a quarter of a series (Pujehun)                                |
| High outliers kept, low and impossible values removed                                | Peaks may be real outbreaks or campaigns; dips are usually under-reporting                                          |
| Impute missing district-months before national totals                                | Otherwise every missing report looks like a fall in cases                                                           |
| Log-linear trend + Fourier (K=2) seasonality for the forecast; SARIMA as cross-check | Parsimonious for 24 points; SARIMA intervals are too narrow when year 2 copies year 1                               |
| ANC1 visits as population proxy for burden rates                                     | Population data not extracted; ANC1 tracks pregnancies. `data/population.csv`, if supplied, is used automatically |

## Known limitations

* **This is demo data.** The 2026 copy-forward is a property of the DHIS2 demo, which recycles a template year. The forecast therefore learns from effectively one season, and its intervals reflect within-year variation only.
* Malaria tests and positivity are not reported in this instance, so the "positivity rate > 100%" type of check could not be applied. Consistency checks use ANC4/ANC1, Penta3/Penta1 and births/ANC1 instead.
* Malaria deaths < 5 are only 6% complete and are excluded from modelling.
* Clustering 13 districts gives a structured description, not a robust typology (silhouette 0.35).
* District-level aggregates hide facility-level reporting problems. A facility-level completeness analysis (DHIS2 reporting rates) would be the natural next step.

## Dashboard (bonus)

`app/streamlit_app.py` provides four tabs: data quality (completeness heatmap, filterable flag table with CSV download, district drill-down), disease burden, malaria outlook (national or any district), and interactive district grouping.

**Data access and credentials.** The app opens on a **sign-in screen**: the visitor enters a DHIS2 server address, username and password, and the app downloads the data live from the DHIS2 Analytics API. If `data/data_values.csv` exists locally, a *Use local CSV instead* button is also offered.

* **No credentials are in the code or the repository.** `fetch_dhis2()` takes them as arguments and uses them for the API request only.
* The login and the downloaded data are kept in `st.session_state`: in memory, private to that browser session, never written to disk, and cleared on *Sign out* or when the tab is closed. Data is deliberately **not** stored in Streamlit's shared cache, so one visitor's data is never served to another.
* The password field is masked, and the password is never displayed.
* For a production Ministry instance, use a dedicated read-only API account and serve the app over HTTPS (Streamlit Community Cloud does this by default).

Deploying on Streamlit Community Cloud: push this repo to GitHub → [share.streamlit.io](https://share.streamlit.io) → *New app* → main file `app/streamlit_app.py`. Reviewers sign in with the public DHIS2 demo login, which is provided in the submission email rather than in this repository.

## Use of AI tools

I used Claude (Anthropic) as an assistant throughout: to help extract the data from DHIS2, write and debug code, draft notebook narrative and the briefing, and build the dashboard. I set the direction, made or approved the analytical choices above, checked every reported number against the notebook outputs, and re-ran the full pipeline in a clean environment. I can walk through and defend any part of the wor

# HIC Data Scientist Take-Home: District Data Quality, Burden & Malaria Outlook

**Candidate:** Tim Belekollie · **Submitted:** 3 December 2026
**Data:** DHIS2 demo instance (Sierra Leone HMIS), `https://play.im.dhis2.org/dev`, extracted 2 December 2026

| Task                  | Deliverables                                                                                                                                                                            |
| --------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. EDA & data quality | [`task1/task1_eda.ipynb`](task1/task1_eda.ipynb), [`task1/anomaly_flags.csv`](task1/anomaly_flags.csv)                                                                                |
| 2. Modelling          | [`task2/task2_modelling.ipynb`](task2/task2_modelling.ipynb), [`task2/forecast_output.csv`](task2/forecast_output.csv), [`task2/district_clusters.csv`](task2/district_clusters.csv) |
| 3. Ministry briefing  | [`task3/ministry_briefing.docx`](task3/ministry_briefing.docx)                                                                                                                         |
| Bonus: dashboard      | [`app/streamlit_app.py`](app/streamlit_app.py), an interactive Streamlit dashboard that pulls **live** from the DHIS2 Web API                                                    |

## Key findings

1. **Most of 2026 repeats 2025.** 110 of 148 reported 2026 district-months (74%) are exact copies of a 2025 month, and 95% match on the maternal and malaria values, with March↔April and October↔November swapped. A rule-based "copied month" check (R4) catches this. It means 2026 adds almost no independent information.
2. **Systemic reporting failures look like declines.** No district reported immunisation in Oct–Dec 2026, and 2–3 districts miss each year-end month. Pujehun submits near-zero placeholder values (6–8 ANC visits against ~1,050 normally) that count as "reported".
3. **Malaria is strongly seasonal**, low in Jan–Apr and high in May–Nov. The forecast for Jan–Mar 2027 is **~74k / 58k / 65k** new cases nationally (≈197k for the quarter, with an 80% range of roughly 45k–96k per month). There is no significant trend.
4. **Four district groups** (k-means, k = 4 by silhouette, confirmed by Ward clustering, ARI = 0.82): high burden with data needing verification (Bo, Pujehun); high caseload with strong reporting (Kailahun, Kenema, Moyamba, Western Area); mid burden with weak continuity of care (Bombali, Kambia, Port Loko, Tonkolili); low *reported* burden with the weakest reporting (Bonthe, Koinadugu, Kono).

## Setup

```bash
python -m venv .venv && source .venv/bin/activate      # Python 3.10–3.13 (tested on 3.13)
pip install -r requirements.txt
# put the three extracted files in data/ (see data/README.md), then:
cd task1 && jupyter nbconvert --to notebook --execute --inplace task1_eda.ipynb && cd ..
cd task2 && jupyter nbconvert --to notebook --execute --inplace task2_modelling.ipynb && cd ..
streamlit run app/streamlit_app.py                     # optional dashboard
```

Run Task 1 before Task 2, because Task 1 writes `data/indicators.csv`. Both notebooks import shared, tested logic from [`src/hic.py`](src/hic.py) (loading, derived indicators, anomaly rules, cleaning and imputation), so every task and the dashboard use identical definitions.

**Rebuilding the briefing (optional):** `cd task3 && python make_briefing_figures.py && node build_briefing.js`. This needs Node.js and the `docx` npm package. The submitted `.docx` is already built.

**Library versions** (pinned in `requirements.txt`): pandas 2.2.3 · numpy 2.1.3 · scipy 1.14.1 · scikit-learn 1.6.1 · statsmodels 0.14.4 · matplotlib 3.9.4 · seaborn 0.13.2 · streamlit 1.45.1 · plotly 6.0.1. Everything was re-run from scratch in a fresh virtual environment with exactly these versions before submission.

## Data extraction

The data was extracted manually from the DHIS2 demo, then cross-checked against the API metadata:

1. **`data_values.csv`**: Data Visualizer → Pivot table. Data = 15 data elements (*Totals only*), Period = fixed months Jan 2025 – Dec 2026, Org unit = Sierra Leone at level *District*, with Org unit and Period in rows. Downloaded as Table layout → CSV.
2. **`org_units.csv`**: `GET /api/organisationUnits.csv?paging=false&fields=id,name,level,path` (1 national, 13 districts, 152 chiefdoms, 1,166 facilities).
3. **`indicators.csv`**: built in Task 1 from `GET /api/dataElements.csv?paging=false&fields=id,name` (official UIDs) plus analyst-defined *programme area*, *unit*, *expected range* and *consistency rule*. DHIS2 does not store programme area or expected range on data elements.

`src/hic.py::fetch_dhis2()` reproduces step 1 through the Analytics API. A test with a simulated API response confirmed it reproduces the CSV exactly, and the dashboard uses it.

**Indicators:** ANC 1st visit, ANC 4th+ visits, Live births, BCG, Penta1, Penta3, Measles doses, Malaria referrals, Malaria deaths < 5, and **Malaria new cases**. The last one is derived as the sum of the six *"Malaria treated … new"* elements; follow-up visits are excluded to avoid double counting.

## Significant analytical choices

| Choice                                                                               | Reason                                                                                                              |
| ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------- |
| Missing = not reported, never zero                                                   | An empty DHIS2 cell means no value was entered                                                                      |
| Robust (median/MAD) z-scores within each district                                    | District sizes differ ~7×; mean/SD would be distorted by the very outliers being sought                            |
| Extra "collapse" rule (< 25% of district median)                                     | Robust z misses placeholder values when they make up a quarter of a series (Pujehun)                                |
| High outliers kept, low and impossible values removed                                | Peaks may be real outbreaks or campaigns; dips are usually under-reporting                                          |
| Impute missing district-months before national totals                                | Otherwise every missing report looks like a fall in cases                                                           |
| Log-linear trend + Fourier (K=2) seasonality for the forecast; SARIMA as cross-check | Parsimonious for 24 points; SARIMA intervals are too narrow when year 2 copies year 1                               |
| ANC1 visits as population proxy for burden rates                                     | Population data not extracted; ANC1 tracks pregnancies. `data/population.csv`, if supplied, is used automatically |

## Known limitations

* **This is demo data.** The 2026 copy-forward is a property of the DHIS2 demo, which recycles a template year. The forecast therefore learns from effectively one season, and its intervals reflect within-year variation only.
* Malaria tests and positivity are not reported in this instance, so the "positivity rate > 100%" type of check could not be applied. Consistency checks use ANC4/ANC1, Penta3/Penta1 and births/ANC1 instead.
* Malaria deaths < 5 are only 6% complete and are excluded from modelling.
* Clustering 13 districts gives a structured description, not a robust typology (silhouette 0.35).
* District-level aggregates hide facility-level reporting problems. A facility-level completeness analysis (DHIS2 reporting rates) would be the natural next step.

## Dashboard (bonus)

`app/streamlit_app.py` provides four tabs: data quality (completeness heatmap, filterable flag table with CSV download, district drill-down), disease burden, malaria outlook (national or any district), and interactive district grouping. By default it **queries the live DHIS2 Analytics API** and falls back to `data/data_values.csv` if the API is unreachable, so no dataset needs to be committed.

## Use of AI tools

I used Claude (Anthropic) as an assistant throughout: to help debug code for the notebook notebook and the briefing, and the streamlit  dashboard.
