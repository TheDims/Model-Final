# -*- coding: utf-8 -*-
"""Quick test of the nearest-neighbour start (TASK 10, decision #76). No internet needed, runs in seconds.
Run: python app/test_neighbours.py"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "app"))
from solarcore.neighbours import haversine_km, neighbour_factor, community_row, load_community   # noqa: E402
from appcore.forecast import calibration   # noqa: E402

COMMUNITY = pd.DataFrame({"lat": [19.0, 19.1, 19.3, 28.6, 19.05], "lon": [73.0, 73.1, 72.9, 77.2, 73.0],
                          "f": [0.8, 0.9, 0.7, 1.3, np.nan]})
TODAY = pd.Timestamp("2026-12-10")
D = pd.DataFrame({"DATE_TIME": pd.date_range("2026-11-01", "2026-12-10", freq="15min"), "PHYS_KW": 2.0, "CS_GHI": 800.0})


def test_distance():
    assert abs(haversine_km(19.0760, 72.8777, 28.6139, 77.2090) - 1150) < 15      # Mumbai - Delhi ~1150 km


def test_three_nearest():
    f, info = neighbour_factor(19.05, 73.05, COMMUNITY, k=3, max_km=300)
    assert info["n"] == 3 and abs(f - 0.8) < 1e-9                                 # Delhi and the NaN row are skipped


def test_no_neighbours_is_old_behaviour():
    f, info = neighbour_factor(10.0, 77.0, COMMUNITY, k=3, max_km=300)
    assert info["n"] == 0 and f == 1.0
    assert calibration(D, {}, TODAY)["f"] == 1.0                                   # without location: f = 1


def test_missing_table_is_old_behaviour():
    # no community_f.csv yet (the normal case today): the app must still calibrate, with f = 1
    empty = load_community(ROOT / "modellen" / "does_not_exist.csv")
    assert neighbour_factor(19.05, 73.05, empty, k=3, max_km=300) == (1.0, {"n": 0, "km": []})
    assert calibration(D, {}, TODAY, 19.05, 73.05, empty)["f"] == 1.0


def test_new_user_gets_neighbours():
    cal = calibration(D, {}, TODAY, 19.05, 73.05, COMMUNITY)
    assert cal["n_days"] == 0 and cal["n_neighbours"] == 3 and abs(cal["f"] - 0.8) < 1e-9


def test_first_week_is_blended():
    meas = {d.date(): 40.0 for d in pd.date_range("2026-11-24", "2026-11-30")}   # 7 days, own f = 40 / 48
    cal = calibration(D, meas, TODAY, 19.05, 73.05, COMMUNITY)
    assert abs(cal["f"] - (7 / 28 * 40 / 48 + 21 / 28 * 0.8)) < 1e-9


def test_four_weeks_is_own_f():
    meas = {d.date(): 40.0 for d in pd.date_range("2026-11-09", "2026-12-06")}   # 28 days
    cal = calibration(D, meas, TODAY, 19.05, 73.05, COMMUNITY)
    assert abs(cal["f"] - 40 / 48) < 1e-9


def test_shared_row_is_anonymous():
    row = community_row(19.07612, 72.87765, 0.81234, "2026-11-30")
    assert row == {"lat": 19.08, "lon": 72.88, "f": 0.812, "week": "2026-11-30"}


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for fn in tests:
        fn()
        print("OK", fn.__name__)
    print(f"{len(tests)} of {len(tests)} checks OK")
