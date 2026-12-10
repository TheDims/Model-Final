# Combined PV dataset (public version)

Measured solar power of **45 PV systems** from two open datasets, put on one common basis so that every row means
the same thing for every site. Made with `build_combined_dataset.py` (decisions #79–#80 in `BESLISSINGEN.md`).

| Source | Sites | Period | Original step | Licence |
|---|---|---|---|---|
| `hkust_hongkong` – HKUST rooftop PV, Hong Kong | 5 flat rooftop systems (15–48 kWp) | May 2021 – Dec 2023 | 15 min | CC0 1.0, Dryad [doi:10.5061/dryad.m37pvmd99](https://doi.org/10.5061/dryad.m37pvmd99) |
| `ukpv_uk` – Open Climate Fix UK PV (Sheffield Solar) | 40 home rooftop systems (1.5–4 kWp) | Jan 2024 – Mar 2025 | 30 min | CC BY 4.0, [doi:10.57967/hf/0878](https://doi.org/10.57967/hf/0878) |

The Kaggle data (2 plants in India, 2020) is **not** in this folder: its licence is "Data files © Original Authors",
not an open licence. With the Kaggle files on your own computer, `python build_combined_dataset.py` makes the full
version (47 sites) in `data/combined/`, which git ignores.

## Files

| File | Rows | What |
|---|---|---|
| `solar_combined_30min.parquet` | 1.10 million | one row per site and 30-min interval |
| `solar_combined_daily.csv` | ~18,000 | one row per site and **local** day; only complete days (48 good intervals) |
| `solar_combined_sites.csv` | 45 | one row per site: location, size, tilt, azimuth, time zone, period, licence |

Open the parquet file with `pandas.read_parquet(...)` (needs `pyarrow`). The csv files open directly on GitHub or in Excel.

## How the three sources were made consistent

| | Rule |
|---|---|
| Time step | 30 minutes for all sites. 15-min data: mean of the two quarters, only if both are present. |
| Time stamp | `time_utc` = **start** of the 30-min interval, in UTC (UK PV marks the end in the source: shifted back 30 min). `time_local` = the same moment in the site's time zone. |
| Power | `power_kw` = mean AC power of the whole system over the interval (kW). |
| Size | `capacity_kw` = installed panel power (DC kWp). `power_norm` = `power_kw / capacity_kw`: the number to compare between sites. |
| Weather | **ERA5 for every site** (Open-Meteo, the same source the model uses): `ghi_era5_wm2`, `temp_era5_c`, `cloud_era5_pct`. Each hourly value is the mean over the hour before its time stamp; a 30-min interval gets the hour it lies in. |
| Sun | `sun_elevation_deg` and `clearsky_ghi_wm2` (pvlib, Ineichen) at the middle of the interval. |
| Sensors | `irradiance_sensor_wm2`, `temp_sensor_c`: HKUST campus weather station only (empty after 14 Feb 2023, sensor unreliable). UK homes have no sensor. |
| Quality | `quality_ok` = power measured and no known problem (HKUST: fault month or outage; UK: period marked bad by the dataset makers). Use only `quality_ok` rows for modelling. |

## Self-check (runs every time; the script stops if one fails)
No duplicate (site, time) · all times on the 30-min grid · no negative power · ERA5 for every row ·
night: mean `power_norm` < 0.01 · day: `power_norm` ≤ 1.3 · power peak within 45 min of the clear-sky peak
(time zones right; measured: HKUST −4.6 min, UK −2.5 min) · power follows the ERA5 sun (r = 0.80 HKUST, 0.74 UK).

## Limitations
- HKUST: all stations get the campus coordinates (the metadata gives rounded, different ones); all panels are flat.
- UK PV: locations are rounded to ~1 km by the dataset; tilt and orientation as reported by the owners.
- ERA5 is weather **in hindsight** (reanalysis), not a forecast, and has a ~30 km grid: clouds are smoothed.
- The two sources do not overlap in time or place; they are put next to each other, not merged into one site.

## Attribution
HKUST rooftop PV dataset (Dryad, CC0) · Open Climate Fix UK PV dataset, data from Sheffield Solar (CC BY 4.0) ·
Weather data by [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0), based on ERA5 from the Copernicus Climate
Change Service (C3S) · solar position and clear sky: [pvlib](https://pvlib-python.readthedocs.io/).
