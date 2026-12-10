# -*- coding: utf-8 -*-
"""
Combined dataset - the three PV datasets of the project in one consistent table (decisions #79-#80)
==================================================================================================
Model Final - SolarHome Forecast (MADS4E, ISEP)

The three sources differ in time step, time zone, time-stamp convention, units and weather data. This script puts
them on ONE common basis, so that a row means the same thing for every site:

  * time step      30 minutes for all (15-min data: mean of the two quarters, only if both are there)
  * time stamp     time_utc = START of the 30-min interval, in UTC (UK PV marks the end: shifted back 30 min)
  * power          power_kw = mean AC power of the whole system over the interval (kW)
  * size           capacity_kw = kWp of the panels (HKUST, UK PV); Kaggle plant size is unknown -> estimate
                   (99th percentile of daytime power, CAPACITY_QUANTILE, as in the model)
  * normalised     power_norm = power_kw / capacity_kw (0..~1): the number that can be compared between sites
  * weather        ERA5 (Open-Meteo, CC BY 4.0) for EVERY site, the same source as the model uses: GHI, air
                   temperature, cloud cover. Each hourly value covers the hour before its time stamp, so a 30-min
                   interval gets the value of the hour it lies in.
  * sun            sun_elevation_deg and clearsky_ghi_wm2 (pvlib, Ineichen) at the middle of the interval
  * quality        quality_ok = power measured and no known problem (outage, fault month, bad data, dip)

  source          sites                        period                     original step
  kaggle_india    plant_1, plant_2             15 May - 17 Jun 2020       15 min
  hkust_hongkong  5 rooftop stations           May 2021 - Dec 2023        15 min
  ukpv_uk         40 home systems              Jan 2024 - Mar 2025        30 min

Output (data/combined/):
  solar_combined_30min.parquet   one row per site and 30-min interval
  solar_combined_daily.csv       one row per site and LOCAL day (energy, yield per kWp, ERA5 irradiation)
  solar_combined_sites.csv       one row per site: location, size, tilt, azimuth, time zone, period, licence
  (without Kaggle the files go to data/combined_public/ instead; see data/combined_public/README.md)
A self-check at the end stops the script if the result is not consistent (duplicates, time zone, units).
Needs the cleaned data and the ERA5 caches (see data/README.md). Run: F5 in Spyder or VS Code.
SOLAR_COMBINED_SOURCES="hkust,ukpv" leaves the Kaggle data out: its licence is "Data files (c) Original Authors",
not an open licence, so only that version may go on GitHub.
"""

# %% Imports and paths
from pathlib import Path
import os
import sys
import numpy as np
import pandas as pd
import pvlib

try:
    ROOT = Path(__file__).resolve().parent
except NameError:          # Spyder / interactive
    ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
from solarcore.config import (DATA, CLEAN_FILE, PLANT_LOCATIONS, TZ, HKUST_CLEAN, HKUST_TZ,  # noqa: E402
                              HKUST_LOCATION, UKPV_CLEAN, UKPV_RESULTS, UKPV_PERIOD, UKPV_WEATHER, CAPACITY_QUANTILE)
from solarcore.weather import load_era5   # noqa: E402

SOURCES = [s.strip() for s in os.environ.get("SOLAR_COMBINED_SOURCES", "kaggle,hkust,ukpv").split(",") if s.strip()]
# Kaggle licence = "Data files (c) Original Authors" (not open): with Kaggle -> data/combined/ (never in git),
# without Kaggle -> data/combined_public/ (HKUST CC0 + UK PV CC BY 4.0, may be shared with attribution)
OUT = DATA / ("combined" if "kaggle" in SOURCES else "combined_public")
OUT.mkdir(parents=True, exist_ok=True)
STEP = "30min"
KAGGLE_INVERTERS = 22                     # per plant (fase0: 22 inverters in both plants)
COLUMNS = ["source", "site_id", "time_utc", "time_local", "power_kw", "capacity_kw", "power_norm",
           "ghi_era5_wm2", "temp_era5_c", "cloud_era5_pct", "clearsky_ghi_wm2", "sun_elevation_deg",
           "irradiance_sensor_wm2", "temp_sensor_c", "quality_ok"]
LICENCE = {"kaggle_india": "Kaggle 'Solar Power Generation Data' (Ani Kannal); Data files (c) Original Authors, do not share",
           "hkust_hongkong": "HKUST rooftop PV, Dryad doi:10.5061/dryad.m37pvmd99, CC0 1.0",
           "ukpv_uk": "Open Climate Fix UK PV (Sheffield Solar), doi:10.57967/hf/0878, CC BY 4.0"}
WEATHER = "ERA5 via Open-Meteo.com (CC BY 4.0), Copernicus Climate Change Service"


def to_30min(df, tz, cols, ok_col):
    """15-min table (DATE_TIME = start of the quarter, local time) -> 30-min in UTC. Mean of the two quarters;
    NaN if one is missing; quality_ok only if both quarters are OK."""
    t = pd.to_datetime(df.DATE_TIME).dt.tz_localize(tz).dt.tz_convert("UTC").dt.tz_localize(None)
    x = df[cols].set_index(t)
    r = x.resample(STEP, label="left", closed="left")
    out = r.mean().where(r.count() == 2)
    ok = df[ok_col].astype(int).set_index(t) if isinstance(df[ok_col], pd.DataFrame) else \
        pd.Series(df[ok_col].astype(int).values, index=t)
    out["quality_ok"] = ok.resample(STEP, label="left", closed="left").sum().reindex(out.index).eq(2)
    return out.rename_axis("time_utc").reset_index()


def add_weather(d, lat, lon, era5_args):
    """ERA5 (hourly, value = mean over the hour BEFORE its time stamp) + pvlib sun and clear sky per 30 min."""
    start, end, tz, folder = era5_args
    h, elev = load_era5(lat, lon, start, end, tz=tz, folder=folder)
    t = pd.to_datetime(h.DATE_TIME).dt.tz_localize(tz).dt.tz_convert("UTC").dt.tz_localize(None)
    w = pd.DataFrame({"hour_end": t.values, "ghi_era5_wm2": h.shortwave_radiation.values,
                      "temp_era5_c": h.temperature_2m.values, "cloud_era5_pct": h.cloud_cover.values})
    # the hour whose interval (hour_end - 1 h, hour_end] contains the middle of the 30-min interval; works also
    # for India, where Open-Meteo's local hours (IST = UTC+5:30) fall on hh:30 UTC
    d["mid"] = (d.time_utc + pd.Timedelta("15min")).astype("datetime64[ns]")
    w["hour_end"] = w.hour_end.astype("datetime64[ns]")
    d = pd.merge_asof(d.sort_values("mid"), w.sort_values("hour_end"), left_on="mid", right_on="hour_end",
                      direction="forward", tolerance=pd.Timedelta("1h")).drop(columns="hour_end")
    mid = pd.DatetimeIndex(d.pop("mid")).tz_localize("UTC")
    loc = pvlib.location.Location(lat, lon, altitude=elev)
    d["sun_elevation_deg"] = loc.get_solarposition(mid).apparent_elevation.to_numpy()
    d["clearsky_ghi_wm2"] = loc.get_clearsky(mid, model="ineichen").ghi.to_numpy()
    return d


def finish(d, source, site_id, tz, capacity):
    d["source"], d["site_id"], d["capacity_kw"] = source, site_id, capacity
    d["time_local"] = d.time_utc.dt.tz_localize("UTC").dt.tz_convert(tz).dt.tz_localize(None)
    d["power_norm"] = d.power_kw / capacity
    for c in COLUMNS:
        if c not in d:
            d[c] = np.nan
    return d[COLUMNS]


# %% 1. Kaggle India: AC_KW = mean per active inverter -> plant = x 22. Local time IST.
def kaggle():
    k = pd.read_csv(CLEAN_FILE, parse_dates=["DATE_TIME"])
    k["power_kw"] = k.AC_KW * KAGGLE_INVERTERS
    k["irradiance_sensor_wm2"] = k.IRRADIATION * 1000                   # kW/m² in the source
    k["ok"] = k.AC_KW.notna() & ~k.UITVAL & ~k.DIP                      # fase0: no inverter outage, no dip
    rows, sites = [], []
    for p, g in k.groupby("PLANT"):
        lat, lon = PLANT_LOCATIONS[p]
        d = to_30min(g, TZ, ["power_kw", "irradiance_sensor_wm2", "AMBIENT_TEMPERATURE"], "ok")
        d = d.rename(columns={"AMBIENT_TEMPERATURE": "temp_sensor_c"})
        d = add_weather(d, lat, lon, ("2020-04-01", "2020-06-18", TZ, DATA))
        cap = float(d.power_kw[d.quality_ok & (d.sun_elevation_deg > 0)].quantile(CAPACITY_QUANTILE))
        rows.append(finish(d, "kaggle_india", f"plant_{p}", TZ, cap))
        sites.append({"site_id": f"plant_{p}", "country": "India", "lat": lat, "lon": lon,
                      "location_note": "estimated (best match with ERA5), not known", "capacity_kw": cap,
                      "capacity_type": "AC, estimated (99th percentile of daytime power)", "tilt_deg": np.nan,
                      "azimuth_deg": np.nan, "system_type": "utility plant, 22 inverters", "timezone": TZ})
    return rows, sites


# %% 2. HKUST Hong Kong: 5 flat rooftop stations, local time Hong Kong, kWp (DC) known.
def hkust():
    h = pd.read_csv(HKUST_CLEAN / "hkust_15min.csv", parse_dates=["DATE_TIME"])
    h["ok"] = h.P_KW.notna() & ~h.STORING.astype(bool) & ~h.UITVAL.astype(bool)   # no fault month, no outage
    h.loc[~h.SENSOR_OK.astype(bool), "GHI_SENSOR"] = np.nan              # campus sensor unreliable after 14 Feb 2023
    lat, lon = HKUST_LOCATION
    rows, sites = [], []
    for st, g in h.groupby("STATION"):
        d = to_30min(g, HKUST_TZ, ["P_KW", "GHI_SENSOR", "T_AIR"], "ok")
        d = d.rename(columns={"P_KW": "power_kw", "GHI_SENSOR": "irradiance_sensor_wm2", "T_AIR": "temp_sensor_c"})
        d = add_weather(d, lat, lon, ("2021-01-01", "2023-12-31", HKUST_TZ, DATA / "extern" / "hkust"))
        cap = float(g.KWP_DC.iloc[0])
        rows.append(finish(d, "hkust_hongkong", st, HKUST_TZ, cap))
        sites.append({"site_id": st, "country": "Hong Kong", "lat": lat, "lon": lon,
                      "location_note": "campus weather station (all stations on the same campus)",
                      "capacity_kw": cap, "capacity_type": "DC kWp", "tilt_deg": 0.0, "azimuth_deg": 180.0,
                      "system_type": "rooftop, flat", "timezone": HKUST_TZ})
    return rows, sites


# %% 3. UK PV: 40 home systems; the source time stamp = END of the half hour (UTC) -> start.
def ukpv():
    u = pd.read_parquet(UKPV_CLEAN / "ukpv_30min.parquet")
    meta = pd.read_csv(UKPV_RESULTS / "stap1_systemen" / "gekozen_systemen.csv", index_col="ss_id")
    grid = pd.DataFrame({"time_utc": pd.date_range(UKPV_PERIOD[0], f"{UKPV_PERIOD[1]} 23:30", freq=STEP)})
    rows, sites = [], []
    for sid, m in meta.iterrows():
        g = u[u.ss_id == sid]
        d = pd.DataFrame({"time_utc": (g.datetime_GMT - pd.Timedelta("30min")).values, "power_kw": g.P_KW.values,
                          "quality_ok": (~g.SLECHTE_DAG.astype(bool) & g.P_KW.notna()).values})
        d = grid.merge(d.drop_duplicates("time_utc"), on="time_utc", how="left")
        d["quality_ok"] = d.quality_ok.fillna(False).astype(bool)
        lat, lon = float(m.latitude_rounded), float(m.longitude_rounded)
        d = add_weather(d, lat, lon, (*UKPV_PERIOD, "GMT", UKPV_WEATHER / "era5"))
        rows.append(finish(d, "ukpv_uk", f"uk_{sid}", "Europe/London", float(m.kWp)))
        sites.append({"site_id": f"uk_{sid}", "country": "United Kingdom", "lat": lat, "lon": lon,
                      "location_note": "rounded to ~1 km by the dataset", "capacity_kw": float(m.kWp),
                      "capacity_type": "DC kWp", "tilt_deg": float(m.tilt), "azimuth_deg": float(m.orientation),
                      "system_type": "home rooftop", "timezone": "Europe/London"})
    return rows, sites


# %% 4. Combine
parts = [{"kaggle": kaggle, "hkust": hkust, "ukpv": ukpv}[s]() for s in SOURCES]
data = pd.concat([r for p in parts for r in p[0]], ignore_index=True)
data = data.sort_values(["source", "site_id", "time_utc"]).reset_index(drop=True)
sites = pd.DataFrame([s for p in parts for s in p[1]])
sites.insert(0, "source", sites.site_id.map(data.groupby("site_id").source.first()))
span = data[data.power_kw.notna()].groupby("site_id").agg(first_utc=("time_utc", "min"), last_utc=("time_utc", "max"),
                                                         rows_with_power=("power_kw", "size"),
                                                         quality_ok_share=("quality_ok", "mean"))
sites = sites.join(span, on="site_id")
sites["licence"] = sites.source.map(LICENCE)
sites["weather"] = WEATHER

# daily table per site and LOCAL day: only complete days (48 intervals with quality_ok)
q = data[data.quality_ok]
daily = q.assign(date_local=q.time_local.dt.date).groupby(["source", "site_id", "date_local"]).agg(
    energy_kwh=("power_kw", lambda s: s.sum() * 0.5), n_intervals=("power_kw", "size"),
    ghi_era5_kwh_m2=("ghi_era5_wm2", lambda s: s.sum() * 0.5 / 1000)).reset_index()
daily["yield_kwh_per_kw"] = daily.energy_kwh / daily.site_id.map(sites.set_index("site_id").capacity_kw)
daily = daily[daily.n_intervals == 48].drop(columns="n_intervals")

# %% 5. Self-check: stop if the table is not consistent
day = data.quality_ok & (data.sun_elevation_deg > 10)
night = data.quality_ok & (data.sun_elevation_deg < -5)
checks = {
    "no duplicate (site, time)": not data.duplicated(["site_id", "time_utc"]).any(),
    "all times on the 30-min grid": bool((data.time_utc.dt.minute % 30 == 0).all() and (data.time_utc.dt.second == 0).all()),
    "no negative power": bool((data.power_kw.dropna() >= 0).all()),
    "quality_ok rows have power": bool(data.power_kw[data.quality_ok].notna().all()),
    "ERA5 weather for every row": bool(data.ghi_era5_wm2.notna().mean() > 0.999),
    "night: power_norm ~ 0 (mean < 0.01)": bool((data[night].groupby("source").power_norm.mean() < 0.01).all()),
    "day: power_norm <= 1.3 (99.9 %)": bool((data[day].groupby("source").power_norm.quantile(0.999) <= 1.3).all()),
}
# time zone check: the mean power peak must fall at the same time as the clear-sky peak (|shift| < 45 min)
lag = {}
for s, g in data[day].groupby("source"):
    mins = (g.time_utc.dt.hour * 60 + g.time_utc.dt.minute + 15).values
    mins = np.where(mins > 12 * 60 + 12 * 60, mins - 1440, mins)
    sun_noon = (g.clearsky_ghi_wm2 * mins).sum() / g.clearsky_ghi_wm2.sum()
    lag[s] = float((g.power_norm * mins).sum() / g.power_norm.sum() - sun_noon)
checks["time zones aligned (power centre vs sun centre < 45 min)"] = all(abs(v) < 45 for v in lag.values())
r = {s: float(g[["power_norm", "ghi_era5_wm2"]].corr().iloc[0, 1]) for s, g in data[day].groupby("source")}
checks["power follows the ERA5 sun (r > 0.6 per source)"] = all(v > 0.6 for v in r.values())
for name, ok in checks.items():
    print(("OK   " if ok else "FAIL ") + name)
print("centre of power vs centre of clear sky (min):", {k: round(v, 1) for k, v in lag.items()})
print("correlation power_norm - ERA5 GHI (day):", {k: round(v, 2) for k, v in r.items()})
assert all(checks.values()), "combined dataset is not consistent, see FAIL above"

# %% 6. Save
for c in ("source", "site_id"):
    data[c] = data[c].astype("category")
data.to_parquet(OUT / "solar_combined_30min.parquet", index=False)
daily.round(4).to_csv(OUT / "solar_combined_daily.csv", index=False)
sites.to_csv(OUT / "solar_combined_sites.csv", index=False)
print(data.groupby("source", observed=True).agg(sites=("site_id", "nunique"), rows=("time_utc", "size"),
                                                with_power=("power_kw", "count"), quality_ok=("quality_ok", "mean"),
                                                first=("time_utc", "min"), last=("time_utc", "max")).to_string())
print(f"saved in {OUT}: 30-min {(OUT / 'solar_combined_30min.parquet').stat().st_size / 1e6:.1f} MB, "
      f"daily {len(daily)} rows, {len(sites)} sites")
