# -*- coding: utf-8 -*-
"""
Snelle test van de verbruiksschatting met een lijst apparaten (appcore/usage.py), zonder Streamlit.
Runnen: py app/test_usage.py  (of pytest).
"""
from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from appcore import usage  # noqa: E402

T = pd.Series([28.0, 34.0], index=pd.to_datetime(["2026-05-01", "2026-05-02"]).date)


def test_appliance_kwh():
    rows = [{"name": "Fan", "group": "cooling", "watts": 75, "hours": 10},
            {"name": "TV", "group": "electronics", "watts": 100, "hours": 4},
            {"name": "leeg", "group": "kitchen", "watts": None, "hours": 2},      # lege rij telt niet
            {"name": "?", "group": "geen groep", "watts": 500, "hours": 1}]       # onbekende groep telt niet
    kwh = usage.appliance_kwh(rows)
    assert abs(kwh["cooling"] - 0.75) < 1e-9 and abs(kwh["electronics"] - 0.4) < 1e-9
    assert kwh["kitchen"] == 0 and sum(kwh.values()) == 0.75 + 0.4


def test_daily_use_from_list():
    d = usage.daily_use(T, appliances=usage.APPLIANCES, has_ac=False)
    per = usage.appliance_kwh(usage.APPLIANCES)
    # op een dag van 28 °C (factor 1) is het verbruik precies de som van de lijst
    assert abs(d.iloc[0].sum() - sum(per.values())) < 1e-9
    # op een warmere dag stijgt alleen de koeling
    assert d.iloc[1].cooling > d.iloc[0].cooling and d.iloc[1].kitchen == d.iloc[0].kitchen


def test_fallback_to_bill():
    bill = usage.daily_use(T, monthly_units=300, has_ac=False)
    empty = usage.daily_use(T, monthly_units=300, has_ac=False, appliances=[])
    zero = usage.daily_use(T, monthly_units=300, has_ac=False,
                           appliances=[{"name": "x", "group": "other", "watts": 0, "hours": 5}])
    assert bill.equals(empty) and bill.equals(zero)
    assert abs(bill.iloc[0].sum() - 10.0) < 1e-9          # 300 units / 30 dagen


if __name__ == "__main__":
    for f in (test_appliance_kwh, test_daily_use_from_list, test_fallback_to_bill):
        f()
        print("OK", f.__name__)
