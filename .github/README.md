# SolarHome Forecast – final model

Day-ahead solar power forecasting for homeowners in India with rooftop solar panels.
Student project of the **Minor in Applied Data Science for Engineering (MADS4Engineering)**, ISEP, Porto, 2026.

**Team:** Woohyun Jin, Dimme Plug, Johannes Norrgård
**Project report (wiki):** <https://www.mads4e2026-wiki1.dee.isep.ipp.pt/doku.php?id=report>
**Documentation:** [setup and overview](../README.md) · [all results](../docs/RESULTS.md) ·
[decision log](../DECISIONS.md) · [user guide](../app/user_guide.html) · [data sources](../data/README.md) ·
[data publication](../docs/DATA_PUBLICATION.md) · [app code (UI handoff)](../docs/UI_HANDOFF.md) ·
[working rules](../CONTRIBUTING.md) · [licence (MIT)](../LICENSE)

---

## Try it in 1 minute

**From Docker Hub** (one command, no Python and no code needed):
```
docker run -p 8501:8501 dimmep/solarhome-app
```
Open <http://localhost:8501>. Image: [`dimmep/solarhome-app`](https://hub.docker.com/r/dimmep/solarhome-app).

**With Docker from the code** (no Python needed):
```
git clone https://github.com/TheDims/Model-Final.git
cd Model-Final
docker compose up
```
Open <http://localhost:8501>. The app needs internet for the live weather forecast (Open-Meteo).

**With Python 3.12 or 3.13:**
```
python -m pip install -r requirements.txt
python -m streamlit run app/app.py
```
On Windows you can also double-click `start_app.bat`.

## What it does
1. **Physics first:** pvlib turns the weather forecast into power for the user's roof (kWp, tilt, orientation).
2. **Level factor f** = measured / pvlib over the user's last 4 weeks, updated every week. It corrects the error of the
   weather model and the house's own losses.
3. **New user without data:** f = mean of the **3 nearest users** of the system (Task 10, new). Without neighbours f = 1.
4. Blended with an average day for days further ahead, with a likely range (P10–P90).

| Model | Where | Test result (day-ahead nRMSE) |
|---|---|---|
| **Final model** (pvlib × f + blending + band) | the app, `modellen/model_final_v2.joblib` | **14.3 %** on 40 UK homes (Jul 2024 – Mar 2025), real ECMWF forecasts |
| Linear regression on irradiance on the panel (POA), run 2 | the report, `modellen/model_final_split70.joblib` | 14.3 % on Kaggle test days 25–34 (ERA5, weather in hindsight) |
| New house: f = 1 → f from 3 neighbours | Task 10 | 17.5 % → **14.9 %** (own 4 weeks: 14.3 %) |

## The data – what you can open directly on GitHub

| Dataset | In this repository? | How to get it |
|---|---|---|
| **Results** of every step (tables `.csv`, figures `.png`, `samenvatting.json` = summary) | ✅ `resultaten/` | open in the browser |
| ERA5 weather for the two Kaggle plants | ✅ `data/era5_*.csv` | open in the browser |
| Kaggle – 2 solar plants in India, 34 days (2020) | ❌ licence "Data files © Original Authors" | Kaggle account, see [`data/README.md`](../data/README.md) |
| HKUST – 5 rooftop systems, Hong Kong 2021–2023 (CC0) | ❌ 296 MB | Dryad download, see `data/README.md` |
| UK PV – 40 home systems, 2024–2025 (CC BY 4.0) | ❌ gated | Hugging Face account + token, see `data/README.md` |
| **Combined dataset** HKUST + UK PV (45 sites, 30 min, UTC, ERA5 weather for every site) | ✅ [`data/combined_public/`](../data/combined_public/) | daily csv opens in the browser; column guide in its README |
| Combined dataset incl. the Kaggle plants (47 sites) | ❌ Kaggle licence | `python build_combined_dataset.py` on your own computer |

## Repository map (some names are Dutch)

| Name | Meaning |
|---|---|
| `fase0_data.py` … `fase4_eindmodel.py` | phase 0–4 of the pipeline (CRISP-DM): data → benchmark → forecasting → weather model → final model |
| `taak5a_hkust_*.py`, `taak5b_ukpv_*.py` | task 5 (and 7): external validation in Hong Kong and the UK, day-ahead and horizon |
| `taak6_faiman.py`, `taak8_*.py`, `taak9_*.py` | task 6: panel temperature · task 8: teachers' tips and features · task 9: figures for the report |
| `task10_neighbours.py` | task 10: nearest-neighbour start for a new user |
| `eindmodel_v2.py` | final model (test + save; `eindmodel` = final model) |
| `solarcore/` | shared code: config, physics (pvlib), weather, models, evaluation |
| `app/` | Streamlit app (`gebruiker/` = the user's own data, stays local) |
| `modellen/` | saved models (`model_final_v2.joblib` = the final model) · `resultaten/` = results |
| `build_combined_dataset.py` | the three datasets in one consistent table |
| `samenvatting.json` = summary · `stap` = step · `validatie` = validation · `vouw` = fold · `dagvooruit` = day-ahead | |

## Limitations
- The model was never tested on an **Indian home** system: Kaggle = large plants (34 days), HKUST = rooftops in
  Hong Kong (climate proxy), UK PV = homes with real forecasts (forecast test).
- The neighbour start was tested in the UK (3 nearest at 13–101 km); there are no real Indian users yet.
- Weather quality (clouds) is the main source of error, not the model form.

## Data and software
Kaggle "Solar Power Generation Data" (Ani Kannal) · HKUST rooftop PV (Dryad, CC0) · Open Climate Fix UK PV
(Sheffield Solar, CC BY 4.0) · weather data by [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0), ERA5 from the
Copernicus Climate Change Service · pvlib, scikit-learn, pandas, NumPy, Streamlit. Licence of the code: MIT ([`LICENSE`](../LICENSE)).
