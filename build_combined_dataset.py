# -*- coding: utf-8 -*-
"""
Combined dataset - the three PV datasets of the project in one table (feedback final-presentation pitch, 10 Dec 2026)
====================================================================================================================
Model Final - SolarHome Forecast (MADS4E, ISEP)

Reads the CLEANED versions of the three datasets (made by the project scripts) and writes one long table with the
same columns for every source, plus one row per site:

  source          site_id                 period                     step     what
  kaggle_india    plant_1, plant_2        15 May - 17 Jun 2020       15 min   2 large plants (AC power, plant sensor)
  hkust_hongkong  5 rooftop stations      2021 - 2023                15 min   rooftop PV + campus weather station
  ukpv_uk         40 home systems         Jan 2024 - Mar 2025        30 min   home rooftop PV (Sheffield Solar)

Output (data/combined/, made locally; see data/README.md for the licences):
  solar_combined.parquet   one row per site and time step (columns: see COLUMNS below)
  solar_combined_sites.csv one row per site: location, kWp, tilt, azimuth, period, licence
Run: F5 in Spyder or VS Code, after fase0_data.py, taak5a_hkust_data.py and taak5b_ukpv_systemen.py
(those make the cleaned files). With SOLAR_COMBINED_SOURCES="hkust,ukpv" only those sources are written
(e.g. for a public Docker image without the Kaggle data, whose licence is not confirmed).
"""

# %% Imports and paths
from pathlib import Path
import os
import sys
import numpy as np
import pandas as pd

try:
    ROOT = Path(__file__).resolve().parent
except NameError:          # Spyder / interactive
    ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
from solarcore.config import (DATA, CLEAN_FILE, PLANT_LOCATIONS, TZ, HKUST_CLEAN, HKUST_TZ, HKUST_LOCATION,  # noqa: E402
                              UKPV_CLEAN, UKPV_RESULTS, CAPACITY_QUANTILE)

OUT = DATA / "combined"
OUT.mkdir(parents=True, exist_ok=True)
SOURCES = [s.strip() for s in os.environ.get("SOLAR_COMBINED_SOURCES", "kaggle,hkust,ukpv").split(",") if s.strip()]
COLUMNS = ["source", "site_id", "datetime_utc", "datetime_local", "step_min", "power_kw", "power_per_kwp",
           "irradiance_sensor_wm2", "air_temp_c", "module_temp_c", "quality_ok"]
LICENCE = {"kaggle_india": "Kaggle 'Solar Power Generation Data' (Ani Kannal) - licence not confirmed, do not share",
           "hkust_hongkong": "HKUST rooftop PV, Dryad doi:10.5061/dryad.m37pvmd99 - CC0 1.0",
           "ukpv_uk": "Open Climate Fix UK PV (Sheffield Solar), doi:10.57967/hf/0878 - CC BY 4.0"}


def finish(df, source, tz_local, step):
    """Common columns: UTC time, local time, power per kWp (NaN when kWp is unknown)."""
    df["source"], df["step_min"] = source, step
    t = pd.to_datetime(df.pop("DATE_TIME"))
    if tz_local == "UTC":
        df["datetime_utc"] = t
        df["datetime_local"] = t
    else:
        df["datetime_utc"] = t.dt.tz_localize(tz_local).dt.tz_convert("UTC").dt.tz_localize(None)
        df["datetime_local"] = t
    df["power_per_kwp"] = df.power_kw / df.pop("kwp_dc")
    for c in COLUMNS:
        if c not in df:
            df[c] = np.nan
    return df[COLUMNS]


# %% 1. Kaggle India (2 plants, AC power, plant sensor). Local time IST.
def kaggle():
    k = pd.read_csv(CLEAN_FILE, parse_dates=["DATE_TIME"])
    k["site_id"] = "plant_" + k.PLANT.astype(str)
    k = k.rename(columns={"AC_KW": "power_kw", "AMBIENT_TEMPERATURE": "air_temp_c", "MODULE_TEMPERATURE": "module_temp_c"})
    k["irradiance_sensor_wm2"] = k.IRRADIATION * 1000                   # kW/m² in the source
    k["quality_ok"] = ~k.UITVAL & ~k.DIP                                # no inverter outage, no dip (fase0)
    k["kwp_dc"] = np.nan                                                # plant size unknown (only an estimate)
    cap = k[k.irradiance_sensor_wm2 > 0].groupby("site_id").power_kw.quantile(CAPACITY_QUANTILE)
    sites = pd.DataFrame({"site_id": ["plant_1", "plant_2"],
                          "lat": [PLANT_LOCATIONS[1][0], PLANT_LOCATIONS[2][0]],
                          "lon": [PLANT_LOCATIONS[1][1], PLANT_LOCATIONS[2][1]],
                          "location_note": "estimated (best match with ERA5), not known",
                          "kwp_dc": np.nan, "capacity_kw_estimate": cap.reindex(["plant_1", "plant_2"]).values,
                          "tilt_deg": np.nan, "azimuth_deg": np.nan, "timezone": TZ})
    return finish(k, "kaggle_india", TZ, 15), sites.assign(source="kaggle_india")


# %% 2. HKUST Hong Kong (5 rooftop stations, flat). Local time Hong Kong.
def hkust():
    h = pd.read_csv(HKUST_CLEAN / "hkust_15min.csv", parse_dates=["DATE_TIME"])
    h = h.rename(columns={"STATION": "site_id", "P_KW": "power_kw", "GHI_SENSOR": "irradiance_sensor_wm2",
                          "T_AIR": "air_temp_c", "KWP_DC": "kwp_dc"})
    h["quality_ok"] = ~h.STORING & ~h.UITVAL                            # no fault month, no outage
    h.loc[~h.SENSOR_OK.astype(bool), "irradiance_sensor_wm2"] = np.nan    # campus sensor unreliable after 14 Feb 2023
    s = h.groupby("site_id").kwp_dc.first()
    sites = pd.DataFrame({"site_id": s.index, "lat": HKUST_LOCATION[0], "lon": HKUST_LOCATION[1],
                          "location_note": "campus weather station (all stations on the same campus)",
                          "kwp_dc": s.values, "capacity_kw_estimate": np.nan, "tilt_deg": 0.0, "azimuth_deg": 180.0,
                          "timezone": HKUST_TZ})
    return finish(h, "hkust_hongkong", HKUST_TZ, 15), sites.assign(source="hkust_hongkong")


# %% 3. UK PV (40 home systems). Times in UTC; a row at time t = energy of (t - 30 min, t].
def ukpv():
    u = pd.read_parquet(UKPV_CLEAN / "ukpv_30min.parquet")
    meta = pd.read_csv(UKPV_RESULTS / "stap1_systemen" / "gekozen_systemen.csv", index_col="ss_id")
    u = u[u.ss_id.isin(meta.index)].rename(columns={"datetime_GMT": "DATE_TIME", "P_KW": "power_kw"})
    u["kwp_dc"] = u.ss_id.map(meta.kWp)
    u["quality_ok"] = ~u.SLECHTE_DAG.astype(bool)                       # periods the dataset makers marked as bad
    u["site_id"] = "uk_" + u.ss_id.astype(str)
    sites = pd.DataFrame({"site_id": "uk_" + meta.index.astype(str), "lat": meta.latitude_rounded.values,
                          "lon": meta.longitude_rounded.values, "location_note": "rounded to ~1 km by the dataset",
                          "kwp_dc": meta.kWp.values, "capacity_kw_estimate": np.nan, "tilt_deg": meta.tilt.values,
                          "azimuth_deg": meta.orientation.values, "timezone": "UTC"})
    return finish(u, "ukpv_uk", "UTC", 30), sites.assign(source="ukpv_uk")


# %% 4. Combine and save
parts = [{"kaggle": kaggle, "hkust": hkust, "ukpv": ukpv}[s]() for s in SOURCES]
data = pd.concat([p[0] for p in parts], ignore_index=True).sort_values(["source", "site_id", "datetime_utc"])
sites = pd.concat([p[1] for p in parts], ignore_index=True)
span = data.groupby("site_id").datetime_utc.agg(["min", "max", "size"])
sites = sites.join(span.rename(columns={"min": "first_utc", "max": "last_utc", "size": "rows"}), on="site_id")
sites["licence"] = sites.source.map(LICENCE)
data["source"], data["site_id"] = data.source.astype("category"), data.site_id.astype("category")
data.to_parquet(OUT / "solar_combined.parquet", index=False)
sites.to_csv(OUT / "solar_combined_sites.csv", index=False)
print(data.groupby("source", observed=True).agg(sites=("site_id", "nunique"), rows=("power_kw", "size"),
                                                first=("datetime_utc", "min"), last=("datetime_utc", "max"),
                                                quality_ok=("quality_ok", "mean")).to_string())
print(f"saved: {OUT / 'solar_combined.parquet'} ({(OUT / 'solar_combined.parquet').stat().st_size / 1e6:.1f} MB), "
      f"{len(data)} rows, {len(sites)} sites")
