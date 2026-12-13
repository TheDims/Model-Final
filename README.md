# Model Final – SolarHome Forecast

Day-ahead solar power forecasting for homeowners in India with rooftop solar panels (MADS4Engineering, ISEP 2026).
The **final model** turns a weather forecast into power for the user's own roof with pvlib physics, and corrects it
with one level factor from the user's own production over the last 4 weeks. A new user without data starts with the
factor of the 3 nearest users. On 40 UK homes with real ECMWF forecasts it reaches **14.3 % nRMSE** day-ahead, without
a training period.

| Document | What |
|---|---|
| this file | install and run, how the final model works, the data, a map of the repository |
| [`docs/RESULTS.md`](docs/RESULTS.md) | all results: phases 0–4 and run 2 (Kaggle, India), Tasks 5–10 (Hong Kong, UK, neighbours) |
| [`DECISIONS.md`](DECISIONS.md) | every choice with date, reason and the alternative (#1–#84) |
| [`data/README.md`](data/README.md) | where to get each dataset and which accounts you need |
| [`docs/DATA_PUBLICATION.md`](docs/DATA_PUBLICATION.md) | what may be published, with licences and attribution text |
| [`docs/UI_HANDOFF.md`](docs/UI_HANDOFF.md) | how the app code is organised |
| [`app/user_guide.html`](app/user_guide.html), [`docs/user_guide.pdf`](docs/user_guide.pdf) | user guide (also the *User guide* page in the app) |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | working rules: testing protocol, code, git |

## Install and run

**With Python 3.12 or 3.13** (both tested) and an internet connection (the app fetches the weather forecast from
Open-Meteo):

```
git clone https://github.com/TheDims/Model-Final.git
cd Model-Final
python -m pip install -r requirements.txt
python -m streamlit run app/app.py
```

The app opens at http://localhost:8501. On Windows you can also double-click `start_app.bat`.

**Run from Docker Hub** (no Python, no download of the code): `docker run -p 8501:8501 dimmep/solarhome-app`, then
open http://localhost:8501. The image is [`dimmep/solarhome-app`](https://hub.docker.com/r/dimmep/solarhome-app)
(tag `latest` is the newest version, now `1.1`; `1.0` is the first version; the app only, no datasets).

**With Docker from the code** (no Python needed): `docker compose up`, then open http://localhost:8501.

| Image | Build | What is inside |
|---|---|---|
| `solarhome-app` | `docker build --target app -t solarhome-app .` | code, model files, results, app. No datasets. |
| `solarhome-app-data` | first `python build_combined_dataset.py`, then `docker build --target app-data -t solarhome-app-data .` | the same + the cleaned Kaggle, HKUST and UK PV data + the full combined dataset (private use only) |

Run a research script in the data image: `docker compose run --rm research python task10_neighbours.py` (results come
back in `resultaten/`). The user's own data lives in the Docker volume `solarhome-user` (GDPR). The Kaggle data has no
open licence, so push `solarhome-app-data` only to a **private** registry, or build the combined set without Kaggle
(`SOLAR_COMBINED_SOURCES=hkust,ukpv`).

**Check that it works:** `python app/test_usage.py` and `python app/test_neighbours.py` (seconds, no internet) and
`python app/test_app.py` (3–6 minutes, needs internet). `test_app.py` runs the app without a browser (Streamlit
AppTest) for the four personas (Anita, Rahul, Lakshmi, Vikram), a new house without data and a house with 6 weeks of
data, on every page, plus the forecast page in all 6 languages and the appliance list. It uses a temporary user
folder, not your own data.

- **SSL error on Windows** (`CERTIFICATE_VERIFY_FAILED ... certificate has expired`): run
  `python -m pip install pip-system-certs` so that Python uses the Windows certificates.
- **Model file:** the app loads `modellen/model_final_v2.joblib` (the final model), saved with scikit-learn 1.7.2,
  the version in `requirements.txt`; other versions give a warning or may fail. If the file is missing, the app
  shows the plain physics forecast with a warning.
- **Your data** (profile and entered production) stays on your computer in `app/gebruiker/`, which git ignores; the
  repository only contains the empty example `app/gebruiker/mijn_panelen.example.json` (NFR5, GDPR).

## How the final model works

The Streamlit app in `app/` shows the solar power forecast for a house in India (today + 15 days), with a likely range
(P10–P90), tips and panel health alerts.

1. **Physics:** pvlib with the house's size (kWp), roof tilt and orientation, on the Open-Meteo weather forecast
   (irradiance shifted −30 min, as in the model).
2. **Level factor *f*** from **the user's own daily production** (entered on *My Usage*) over the 4 weeks before this
   week, updated every week. It corrects the error of the weather model and the house's own losses.
3. **New user without data:** *f* = the mean *f* of the **3 nearest users** (within 300 km, Task 10); in the first
   4 weeks own and neighbour *f* are blended (weight days/28). Without neighbours *f* = 1 and the app says the
   forecast is not yet tuned.
4. **Blending** with an average day (from the same 4 weeks), more for days further ahead; from day 5 on (today =
   day 1) a day is marked as a **rough estimate** (skill ≈ 0 from there in the UK test).
5. **Band P10–P90:** variant B from the UK test (79 % coverage there).

| Model | Where | Test result (day-ahead nRMSE) |
|---|---|---|
| **Final model** (pvlib × f + blending + band) | the app, `modellen/model_final_v2.joblib` | **14.3 %** on 40 UK homes (Jul 2024 – Mar 2025), real ECMWF forecasts |
| Linear regression on the irradiance on the panel (LR POA), run 2 | the report, `modellen/model_final_split70.joblib` | 14.3 % on Kaggle test days 25–34 (ERA5, weather in hindsight) |
| New house: *f* = 1 → *f* of the 3 nearest users | Task 10 | 17.5 % → **14.9 %** (own 4 weeks: 14.3 %) |

**Same result as the research:** with the same calibration the app computes exactly the same forecast as
`eindmodel_v2.py` (difference 0.0 kW on the UK test data). The app calibrates from daily totals (users only enter kWh
per day) instead of quarter-hours; on the UK test this changes nRMSE from 14.32 to 14.33 %.

**Limits:** the model was never tested on an Indian home (Kaggle = 2 large plants for 34 days, HKUST = rooftops in
Hong Kong, UK PV = homes with real forecasts); the band is fixed from the UK test (not yet per house); "this year" on
*My Usage* is physics without the factor; the app works only for locations in India; the neighbour start has no real
users yet (`modellen/community_f.example.csv` shows the format). Weather quality (clouds) is the main source of error,
not the model form.

## The data

Everything the scripts produced (tables, figures, summaries) is in `resultaten/` and can be opened on GitHub.

| Dataset | In this repository? | How to get it |
|---|---|---|
| Kaggle – 2 solar plants in India, 34 days (2020) | ❌ licence "Data files © Original Authors" | Kaggle account, see `data/README.md` |
| HKUST – 5 rooftop systems, Hong Kong 2021–2023 (CC0) | ❌ 296 MB | Dryad download, see `data/README.md` |
| UK PV – 40 home systems, 2024–2025 (CC BY 4.0) | ❌ gated | Hugging Face account + token, see `data/README.md` |
| ERA5 weather for the two Kaggle plants | ✅ `data/era5_*.csv` | open in the browser |
| **Combined dataset** HKUST + UK PV (45 sites, 30 min, UTC, ERA5 weather for every site) | ✅ [`data/combined_public/`](data/combined_public/) | daily csv opens in the browser; column guide in its README |
| Combined dataset incl. the Kaggle plants (47 sites) | ❌ Kaggle licence | `python build_combined_dataset.py` on your own computer |

`build_combined_dataset.py` puts the three datasets on one consistent basis (30 min, UTC, kW and kW per kWp, ERA5
weather for every site, one quality flag) and checks itself.

## Repository map

**Dutch names:** file and folder names were chosen early in the project and are still Dutch (`fase` = phase,
`taak` = task, `resultaten` = results, `modellen` = models, `eindmodel` = final model, `stap` = step,
`samenvatting` = summary, `validatie` = validation, `vouw` = fold, `dagvooruit` = day-ahead, `gebruiker` = user).
Code comments are in Dutch; all text in charts is English.

**Runs on the Kaggle data** (details in [`docs/RESULTS.md`](docs/RESULTS.md)):

| Run | Split | Results | Model | Status |
|---|---|---|---|---|
| Run 1 `split30` | choose on days 1–10, test on days 11–34 | `resultaten/split30/` | `modellen/model_final_split30.joblib` (= `model_final.joblib`): LR GHI | archive |
| **Run 2 `split70`** | **train on days 1–24, test on days 25–34** | `resultaten/split70/` | `modellen/model_final_split70.joblib`: LR POA | main run, core model in the report |
| Learning curve | 10 / 17 / 24 / 27 training days, test days 28–34 | `resultaten/leercurve/` | – (measurement only) | done |

**Scripts** (run with F5 in Spyder or VS Code, Python 3.12/3.13 with `requirements.txt`):

| Step | Scripts (in this order) | Results |
|---|---|---|
| Phase 0–4: data → benchmark → forecasting → weather model → model choice (Kaggle) | `fase0_data.py` → `fase1_benchmark_kaggle.py` → `fase2_forecast.py` → `fase3_weermodel.py` → `fase4_eindmodel.py` | `resultaten/<run>/` (default `split70`) |
| Extra: learning curve, heatmaps, diagnosis | `leercurve.py`, `heatmaps.py`, `diagnose_era5.py` | `resultaten/leercurve/`, `resultaten/<run>/heatmaps/`, `resultaten/<run>/diagnose/` |
| Task 5a – HKUST Hong Kong 2021–2023 | `taak5a_hkust_stations.py` → `_data.py` → `_tests.py` → `_kalibratie.py` (→ `_satelliet.py`) | `resultaten/taak5/hkust/` |
| Task 5b/7 – UK PV 2024–2025: day-ahead and horizon | `taak5b_ukpv_systemen.py` → `_weer.py` → `_tests.py` → `_horizon_mix.py`, `_multimodel.py`, `_band.py` | `resultaten/taak5/ukpv/` |
| Task 6 – Faiman fit | `taak6_faiman.py` | `resultaten/taak6/` |
| **Final model** (test + save) | `eindmodel_v2.py` (after the 5b scripts) | `resultaten/taak5/ukpv/eindmodel_v2/`, `modellen/model_final_v2.joblib` |
| Task 8 – teachers' tips; features | `taak8_feedback_pitch9.py`, `taak8_features.py` | `resultaten/taak8/` |
| Task 9 – figures for the report | `taak9_figuren.py`, `taak9_plots.py` (after `taak8_features.py`) | `resultaten/taak9/` |
| Task 10 – nearest-neighbour start | `task10_neighbours.py` | `resultaten/task10_neighbours/` |
| Combined dataset | `build_combined_dataset.py` | `data/combined_public/`, `data/combined/` (local) |

By default the main run `split70` is used. For another run, first set (PowerShell) `$env:SOLAR_RUN = "split30_check"`
(the regression test; `split30` itself is an archive and cannot be run again). Which test days may already be viewed
is set per run in `solarcore/config.py` (`TEST_VRIJGEGEVEN`).

| `solarcore/` | What |
|---|---|
| `config.py` | all settings (paths, splits, thresholds, colours) |
| `data_prep.py`, `features.py`, `split.py`, `dataset.py` | Kaggle: reading, cleaning, features, split in time |
| `physics.py`, `weather.py` | pvlib physics, weather (Open-Meteo) |
| `models.py`, `evaluate.py`, `forecast_features.py` | model ladders, metrics / selection rule / bootstrap / band, features for forecasting ahead |
| `hkust.py`, `ukpv.py`, `forecast_api.py` | external datasets and archived weather forecasts / satellite |
| `model_v2.py` | final model: calibration, blending, band (also used by the app) |
| `neighbours.py` | nearest-neighbour start (Task 10) |
| `plots.py`, `labels_en.py` | fixed chart style; English chart text |

## Data and software

Kaggle "Solar Power Generation Data" (Ani Kannal) · HKUST rooftop PV (Dryad, CC0) · Open Climate Fix UK PV (Sheffield
Solar, CC BY 4.0) · weather data by [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0), ERA5 from the Copernicus
Climate Change Service · pvlib, scikit-learn, pandas, NumPy, Streamlit. Licence of the code: MIT ([`LICENSE`](LICENSE)).
