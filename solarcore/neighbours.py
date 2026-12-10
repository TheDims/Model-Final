# -*- coding: utf-8 -*-
"""Nearest neighbours for a new user (TASK 10, decision #76).

A new user has no own production yet, so no level factor f. Instead of f = 1 we take the mean f of the k nearest
other users (only neighbours with an f from their last 4 weeks). NO production data is shared: per user only the
rounded location (~1 km) and the weekly factor f.
"""
import numpy as np
import pandas as pd

EARTH_KM = 6371.0
K_DEFAULT = 3


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance (km). Also works with numpy arrays (broadcasting)."""
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp, dl = p2 - p1, np.radians(np.asarray(lon2) - np.asarray(lon1))
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * EARTH_KM * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def nearest(dist, sid, k=K_DEFAULT):
    """The k nearest other ids from a distance matrix (DataFrame)."""
    return list(dist.loc[sid].drop(sid).sort_values().index[:k])


def neighbour_factor(lat, lon, community, k=K_DEFAULT, max_km=None):
    """f for a new user at (lat, lon) from a table of other users.

    community: DataFrame with columns lat, lon, f (the f of their last 4 weeks; NaN = no data).
    Returns (f, info). Without usable neighbours: f = 1 (as before) and info["n"] = 0.
    """
    # numeriek maken: een lege tabel (geen community-bestand) heeft object-kolommen, en daar werkt isfinite niet op
    c = community.reindex(columns=["lat", "lon", "f"]).apply(pd.to_numeric, errors="coerce").astype(float).dropna()
    c = c[np.isfinite(c.f) & (c.f > 0)]
    if not len(c):
        return 1.0, {"n": 0, "km": []}
    d = haversine_km(lat, lon, c.lat.values, c.lon.values)
    c = c.assign(km=d).sort_values("km")
    if max_km is not None:
        c = c[c.km <= max_km]
    c = c.head(k)
    if not len(c):
        return 1.0, {"n": 0, "km": []}
    return float(c.f.mean()), {"n": int(len(c)), "km": [round(float(x), 1) for x in c.km]}


def load_community(path):
    """Shared neighbour table (csv: lat, lon, f, week). Missing file: empty table."""
    try:
        return pd.read_csv(path)
    except (FileNotFoundError, pd.errors.EmptyDataError):
        return pd.DataFrame(columns=["lat", "lon", "f", "week"])


def community_row(lat, lon, f, week):
    """The only thing a user would share with the neighbour table: location rounded to 0.01 degree (~1 km,
    like the UK PV metadata) and the weekly level factor f. No production, no name, no panel data."""
    return {"lat": round(float(lat), 2), "lon": round(float(lon), 2), "f": round(float(f), 3), "week": str(week)}
