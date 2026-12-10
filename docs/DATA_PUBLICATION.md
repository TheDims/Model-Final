# Data publication package (for the ISEP teachers)

The team does not publish the data itself. This file gives the teachers what they need to publish the cleaned
data and the findings of SolarHome Forecast (MADS4Engineering 2026, ISEP). Suggested place: Zenodo, because it gives
a DOI and can archive a GitHub release of this repository. Hugging Face would also work.

Status 10 December 2026. Licences checked on that date.

## What can be published

| Part | Source | Licence of the source | Publish the cleaned table? |
|---|---|---|---|
| India, 2 solar plants, 15 May – 17 June 2020 | Kaggle, "Solar Power Generation Data" (Ani Kannal) | "Data files © Original Authors" (no open licence) | **No.** Publish only the cleaning script `fase0_data.py`; users download the raw files themselves. |
| Hong Kong, 5 rooftops, 2021–2023 | HKUST, Dryad, doi:10.5061/dryad.m37pvmd99 (Lin et al. 2025, Scientific Data) | CC0 | Yes. Cite the dataset and the paper. |
| United Kingdom, 40 homes, Jan 2024 – Mar 2025 | Open Climate Fix "uk_pv" (Sheffield Solar), doi:10.57967/hf/0878 | CC BY 4.0 | Yes, with attribution and a note on what was changed. Keep the locations rounded to about 1 km, as in the source. |
| Weather (ERA5 and archived ECMWF forecasts) | Open-Meteo, based on ECMWF / Copernicus C3S | CC BY 4.0 | Yes, with attribution to Open-Meteo and ECMWF, a link to the licence and a note on what was changed. |
| Code and the final model file | This repository | MIT (`LICENSE`) | Yes. |

## Files in the package

| File | Made by | Rows | Content |
|---|---|---|---|
| `hkust_15min.csv` | `taak5a_hkust_data.py` | 5 stations × 15 min | `DATE_TIME` (HKT, start of the quarter-hour), `STATION`, `P_KW` (sum of the inverters, kW), weather station columns `GHI_SENSOR` (W/m²), `T_AIR` (°C), `WIND` (m/s), `RH` (%), `COSZ`, and the flags `DAG` (daylight), `SENSOR_OK`, `STORING` (known fault month), `UITVAL` (outage), plus `KWP_AC` and `KWP_DC` |
| `ukpv_30min.parquet` | `taak5b_ukpv_systemen.py` | 40 systems × 30 min | the source columns (`ss_id`, `datetime_GMT` in UTC, `generation_Wh`), `P_KW` (= `generation_Wh` × 2 / 1000) and the flag `SLECHTE_DAG` (bad day) |
| `gekozen_systemen.csv` | `taak5b_ukpv_systemen.py` | 40 | the chosen UK systems: rounded latitude and longitude, kWp, tilt, orientation, latitude band and the quality measures used to choose them |
| `data/era5_*.csv` and the cached Open-Meteo files in `data/extern/` | the scripts, on first run | | hourly weather per location |

Column names with Dutch words: `DAG` day, `STORING` fault, `UITVAL` outage, `SLECHTE_DAG` bad day.

To build the package: download the sources as described in `data/README.md`, run the scripts in the order given in
the main `README.md` (Task 5a and 5b), and copy the files above from `data/extern/` into one folder with this file.

## Cleaning steps

**Hong Kong.** Stations chosen in decision #25 (flat roofs, 15-minute data, inverter AC power 16–48 kW). Power is the
sum of the inverters, averaged per quarter-hour only when all three 5-minute values exist. Weather needs at least
10 of 15 minutes. Night rows are set to 0. The station's irradiance sensor is unreliable (about 20 % too low until
14 Feb 2023, impossibly high after), so `SENSOR_OK` marks the usable months. Usable daylight quarter-hours: 87–93 %
per station.

**United Kingdom.** From 23,493 systems: 1.5–10 kWp, tilt 10–60°, east to west, no `bad_data` flag, complete months,
then a quality and plausibility check (yield per kWp and peak power), then 8 systems per latitude band (seed 42,
at most one per location). Kept at 30 minutes because the source is 30 minutes. Times are UTC; a row at time t is the
energy of the 30 minutes before t.

**India (script only).** `fase0_data.py` merges the four Kaggle files to one table per quarter-hour per plant,
divides Plant 1 DC power by 10 (a known source error), removes failed inverter rows and interpolates sensor gaps of up
to one hour.

All choices, with date and reason, are in `BESLISSINGEN.md` (in Dutch).

## Findings to publish with the data

- The final model is physics, not training: pvlib turns the weather forecast into the power of the panel, and one
  factor per home, calibrated each week on the last four weeks, corrects it. A new home needs no training period.
- Day-ahead error on the 40 UK homes (test Jul 2024 – Mar 2025, real ECMWF forecasts): 14.3 % nRMSE for the final
  model. The weather forecast, not the model, limits the accuracy: with the plant's own sensor the error on the
  Kaggle data is 5.5 %, with ERA5 15.0 %.
- The forecast beats an average day up to about five days ahead.
- Full results: the wiki report (chapters Evaluation and Development) and the team's paper.

Numbers come from `README.md` and `resultaten/`; check them against the final report before publishing.

## Citation and attribution text

> Weather data by Open-Meteo.com (CC BY 4.0), based on ECMWF ERA5 and ECMWF IFS forecasts, © ECMWF, retrieved via
> Open-Meteo; resampled and converted by the SolarHome Forecast team.
> UK PV data: Open Climate Fix, uk_pv, doi:10.57967/hf/0878 (CC BY 4.0), data from Sheffield Solar; 40 systems
> selected and flagged by the SolarHome Forecast team.
> HKUST rooftop PV data: Lin et al. (2025), Scientific Data, doi:10.1038/s41597-025-04397-y; dataset
> doi:10.5061/dryad.m37pvmd99 (CC0).

## Before publishing

- The uploaded files contain no personal data beyond what the sources already publish (UK locations rounded to ~1 km).
- Rescaled demo data used in the app is not part of the package and must never be described as a real house.
- Authors: Dimme Plug, Johannes Norrgård, Woohyun Jin, with the coaches as the teachers decide.
