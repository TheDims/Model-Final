# -*- coding: utf-8 -*-
"""
TASK 10 - Nearest-neighbour start for a new user (feedback final-presentation pitch, 10 Dec 2026)
================================================================================================
Model Final - SolarHome Forecast (MADS4E, ISEP)

Question from the teachers: can a NEW user (no own production data yet, so today f = 1) start better with the
average of the 3 nearest users of the system?

What we take over from the neighbours is the level factor f = sum measured / sum pvlib (last 4 weeks).
f has no unit: kWp, roof tilt and orientation are already in pvlib, so the f of a neighbour also fits another
roof. f mainly captures the error of the weather model in this region and season (HKUST step 4: f depends
strongly on the season), and that error is almost the same for neighbours.

TEST IN HINDSIGHT (the UK test period Jul 2024 - Mar 2025 has been viewed before; setup fixed before running,
decision #76 in DECISIONS.md):
  * every house is made "new" in every test week: it has no data itself, the other 39 houses do;
  * A   f = 1                                    (current app without data)
    B   f = mean of the k = 3 nearest houses     (great-circle distance, only neighbours that have an f)
    B*  the same with k = 1 / 5 / 10, and weighted by 1/distance
    C   f = median of all other houses           (control: does "nearby" matter, or just "other users"?)
    D   f from the house's own 4 weeks           (current final model after 4 weeks; reference, not a new house)
  * also the first weeks: own f from 1 / 2 / 3 weeks, alone or blended with the neighbours (weight N/4);
  * same rows for all variants, day-ahead (ECMWF forecast made 24 h earlier), pvlib x f without blending with
    the mean day (a new house has no mean day yet). Bootstrap over test days (90 %).
  * Rule: B becomes the new start in the app if the 90 % interval of B - A lies completely below 0.
Run: F5 in Spyder or VS Code (Anaconda). Needs the cache of the UK scripts (ukpv_features_shift-30.parquet).
"""

# %% Imports and paths
from pathlib import Path
import json
import sys
import warnings
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

try:
    ROOT = Path(__file__).resolve().parent
except NameError:          # Spyder / interactive
    ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
from solarcore.config import UKPV_RESULTS, UKPV_FC_START, UKPV_TRAIN_END, CAPACITY_QUANTILE, MIN_COSZ  # noqa: E402
from solarcore.config import BLUE, ORANGE, GREY, INK2   # noqa: E402
from solarcore.ukpv import chosen_systems, model_frame   # noqa: E402
from solarcore.evaluate import metrics, bootstrap_days   # noqa: E402
from solarcore import model_v2 as v2   # noqa: E402
from solarcore.neighbours import haversine_km   # noqa: E402
from solarcore.plots import style, save   # noqa: E402

warnings.filterwarnings("ignore")
OUT = ROOT / "resultaten" / "task10_neighbours"
OUT.mkdir(parents=True, exist_ok=True)
pd.set_option("display.width", 220)
style()
SHIFT = json.loads((UKPV_RESULTS / "stap3_tests" / "samenvatting.json").read_text(encoding="utf-8"))["tijdverschuiving_min"]
chosen = chosen_systems()
END_TR = pd.Timestamp(UKPV_TRAIN_END) + pd.Timedelta("23:59:59")
TEST_START = pd.Timestamp(UKPV_TRAIN_END) + pd.Timedelta(days=1)

# %% 1. Data and calibration per house-week (same steps as eindmodel_v2.py)
data = model_frame(SHIFT, chosen)
TR = data.DATE_TIME.between(pd.Timestamp(UKPV_FC_START), END_TR)
cap = data[TR & data.OK].groupby("PLANT").P_KW.quantile(CAPACITY_QUANTILE)
data["FRAC"] = data.P_KW / data.PLANT.map(cap)
data["PV_KW"] = data.PHYS_F1 * data.KWP
data["WEEK"] = data.DATE_TIME.dt.to_period("W-SUN")
data["WEEK_DA"] = (data.DATE_TIME - pd.Timedelta(days=1)).dt.to_period("W-SUN")
hist = data[data.OK][["PLANT", "WEEK", "P_KW", "PV_KW", "CS_GHI", "COSZ"]]


def factor_table(n_weeks):
    """f per house-week from the n_weeks weeks before it (v2.rolling_stats with another window).
    Rows = week, columns = house. No data = no f (NaN, not 1)."""
    old, v2.WEEKS = v2.WEEKS, n_weeks
    try:
        s = v2.rolling_stats(hist)
    finally:
        v2.WEEKS = old
    s.loc[s.n == 0, "f"] = np.nan
    return s.set_index(["PLANT", "WEEK"]).f.unstack("PLANT")


F = {n: factor_table(n) for n in (1, 2, 3, 4)}
F4 = F[4]
print(f"calibration: {F4.notna().sum().sum()} house-weeks with f; median f = {np.nanmedian(F4.values):.3f}")

# %% 2. Neighbours: distance between all houses
lat, lon = chosen.latitude_rounded, chosen.longitude_rounded
dist = pd.DataFrame(haversine_km(lat.values[:, None], lon.values[:, None], lat.values[None, :], lon.values[None, :]),
                    index=chosen.index, columns=chosen.index)
d3 = pd.Series({s: dist.loc[s].drop(s).nsmallest(3).mean() for s in chosen.index})
print(f"distance to the 3 neighbours: median {d3.median():.0f} km (min {d3.min():.0f}, max {d3.max():.0f})")


def neighbour_table(k, weighted=False):
    """Per house-week: mean f of the k nearest OTHER houses that have an f in that week."""
    out = pd.DataFrame(index=F4.index, columns=F4.columns, dtype=float).rename_axis(index="WEEK", columns="PLANT")
    for s in F4.columns:
        order = dist.loc[s].drop(s).sort_values()
        vals = F4[order.index]                                     # columns sorted by distance
        for w, row in vals.iterrows():
            r = row.dropna()[:k]
            if len(r):
                wts = 1 / np.maximum(order[r.index].values, 1.0) if weighted else np.ones(len(r))
                out.loc[w, s] = float(np.average(r.values, weights=wts))
    return out


FN = {k: neighbour_table(k) for k in (1, 3, 5, 10)}
FN_W = neighbour_table(3, weighted=True)
F_ALL = pd.DataFrame({s: F4.drop(columns=s).median(axis=1) for s in F4.columns}).rename_axis(columns="PLANT")

# %% 3. Test: day-ahead, every house "new" in every test week
te = data[data.OK & (data.DATE_TIME >= TEST_START)].copy()


def lookup(table):
    """f per test row (week of target - 1 day, as in eindmodel_v2.py, decision #73)."""
    s = table.rename_axis(index="WEEK_DA", columns="PLANT").stack(future_stack=True).rename("f").reset_index()
    return te[["PLANT", "WEEK_DA"]].merge(s, on=["PLANT", "WEEK_DA"], how="left").f.values


A, B, C, D = ("A: f = 1 (current start)", "B: mean of 3 neighbours", "C: median of all other houses",
              "D: own 4 weeks (v2, reference)")
fvals = {A: np.ones(len(te)), B: lookup(FN[3]), "B1: 1 neighbour": lookup(FN[1]),
         "B5: mean of 5 neighbours": lookup(FN[5]), "B10: mean of 10 neighbours": lookup(FN[10]),
         "Bw: 3 neighbours, weight 1/distance": lookup(FN_W), C: lookup(F_ALL), D: lookup(F4)}
for n in (1, 2, 3):                                               # first weeks of a new house
    own, nb = lookup(F[n]), lookup(FN[3])
    fvals[f"own {n} wk"] = own
    fvals[f"own {n} wk + neighbours ({n}/4 : {4 - n}/4)"] = np.where(np.isnan(own), nb, n / 4 * own + (4 - n) / 4 * nb)
ok = np.all([np.isfinite(v) for v in fvals.values()], axis=0)    # same rows for all variants (#73)
print(f"test: {int((~ok).sum())} of {len(te)} rows without f in some variant, dropped for all variants")
te = te[ok]
capr = te.PLANT.map(cap).values
preds = {n: np.clip(v[ok] * te.PV_KW.values / capr, 0, None) * (te.COSZ.values > MIN_COSZ) for n, v in fvals.items()}
tab = pd.DataFrame({n: metrics(te.FRAC, p, te) for n, p in preds.items()}).T
tab = tab.rename(columns={"dagfout_%": "daily_error_%"})
pairs = [(B, A), (C, A), (B, C), (B, D)] + [(f"own {n} wk + neighbours ({n}/4 : {4 - n}/4)", f"own {n} wk")
                                            for n in (1, 2, 3)]
boot_m, boot_d = bootstrap_days(te, preds, pairs=pairs)
boot_m = boot_m.rename(columns={"laag_%": "low_%", "hoog_%": "high_%"})
boot_d = boot_d.rename(columns={"verschil_pp": "difference_pp", "laag_pp": "low_pp", "hoog_pp": "high_pp",
                                "aantoonbaar": "significant"})
tab = tab.join(boot_m[["low_%", "high_%"]])
print("\n=== New house, day-ahead, UK test Jul 2024 - Mar 2025 (40 houses) ===")
print(tab[["nRMSE_%", "low_%", "high_%", "nMAE_%", "daily_error_%"]].round(2).to_string())
print(boot_d.round(2).to_string())

# per season and per house (A and B)
seasons_en = {"zomer": "summer", "herfst": "autumn", "winter": "winter", "voorjaar": "spring"}
season = pd.DataFrame({seasons_en.get(s, s): {n: float(np.sqrt(((preds[n][m] - te.FRAC.values[m]) ** 2).mean()) * 100)
                                              for n in (A, B)}
                       for s in te.SEASON.unique() for m in [te.SEASON.values == s]}).T
per_house = pd.DataFrame({n: pd.Series((preds[n] - te.FRAC.values) ** 2).groupby(te.PLANT.values).mean() ** 0.5 * 100
                          for n in (A, B)})
per_house["distance_3_neighbours_km"] = d3
per_house["better_with_neighbours"] = per_house[B] < per_house[A]
print("\nper season (nRMSE %):\n", season.round(2).to_string())
print(f"houses better with neighbours: {int(per_house.better_with_neighbours.sum())} of {len(per_house)}")
fe = pd.DataFrame({"neighbours_3": lookup(FN[3])[ok], "own_4": lookup(F4)[ok]}).drop_duplicates()
r_f = float(fe.corr().iloc[0, 1])
print(f"correlation f(neighbours) - f(own), per house-week: r = {r_f:.2f}")

# %% 4. Save
verdict = bool(boot_d.loc[f"{B} - {A}", "high_pp"] < 0)
tab.round(4).to_csv(OUT / "new_house.csv", index_label="variant")
boot_d.round(4).to_csv(OUT / "bootstrap_differences.csv", index_label="pair")
season.round(4).to_csv(OUT / "per_season.csv", index_label="season")
per_house.round(4).to_csv(OUT / "per_house.csv", index_label="ss_id")
summary = {"question": "start a new user with the mean level factor f of the 3 nearest users",
           "test": "IN HINDSIGHT, UK PV 40 houses, Jul 2024 - Mar 2025, ECMWF day-ahead, pvlib x f",
           "distance_3_neighbours_km": {"median": float(d3.median()), "min": float(d3.min()), "max": float(d3.max())},
           "nRMSE_%": tab["nRMSE_%"].round(3).to_dict(), "bootstrap_differences": boot_d.round(3).to_dict("index"),
           "correlation_f_neighbours_own": r_f, "houses_better_with_neighbours": int(per_house.better_with_neighbours.sum()),
           "rule": "B becomes the start if the 90 % interval of B - A lies completely below 0", "B_adopted": verdict}
(OUT / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
print("B (3 neighbours) adopted:", verdict)

# %% 5. Figure: nRMSE per variant + f(neighbours) against f(own)
fig, ax = plt.subplots(1, 2, figsize=(11.5, 4.4))
order = [A, C, "B1: 1 neighbour", B, "Bw: 3 neighbours, weight 1/distance", "B5: mean of 5 neighbours",
         "B10: mean of 10 neighbours", D]
cols = [GREY, INK2, ORANGE, BLUE, ORANGE, ORANGE, ORANGE, GREY]
y = tab.loc[order]
ax[0].barh(range(len(order)), y["nRMSE_%"], color=cols,
           xerr=[y["nRMSE_%"] - y["low_%"], y["high_%"] - y["nRMSE_%"]], capsize=3)
ax[0].set(yticks=range(len(order)), yticklabels=order, xlabel="nRMSE (%)", xlim=(12, 18.5),
          title="New house without own data (UK test)")
ax[0].invert_yaxis()
ax[1].scatter(fe.own_4, fe.neighbours_3, s=6, alpha=0.35, color=BLUE)
lim = [0, float(np.nanpercentile(fe.values, 99.5)) * 1.05]
ax[1].plot(lim, lim, color=GREY, lw=1)
ax[1].axhline(1, color=ORANGE, ls="--", lw=1, label="f = 1 (current start)")
ax[1].set(xlim=lim, ylim=lim, xlabel="f own house (4 weeks)", ylabel="f mean of 3 neighbours",
          title=f"Level factor: neighbours vs own (r = {r_f:.2f})")
ax[1].legend(fontsize=8)
save(fig, OUT / "01_neighbours.png")
print("done:", OUT)
