# -*- coding: utf-8 -*-
"""
TAAK 8 - Feature engineering en feature selection (feedback meeting 10, 26 Nov 2026)
====================================================================================
Model Final - SolarHome Forecast (MADS4E, ISEP)

Feedback van de coaches (bord, 26 nov):
  * Nu gaan de 16 inputs door pvlib en komt er 1 getal uit: het model ziet maar 1 input.
    -> 17 features = 16 inputs + de pvlib-schatting. Ridge op deze 17 = de nieuwe BASELINE.
  * Feature engineering: per feature ook het gemiddelde (mu) en de standaardafwijking (sigma) van het
    verleden -> 17 x (1 + 2) = 51 features.
  * Heatmap (17 en 51) en feature selection met een bibliotheek: drempel op |r| met het target.
  * Resultaten als mu +- sigma en CV = sigma / mu x 100 %.

Beslissingen (Johannes, 26 nov): drempel |r| >= 0,3 (ook 0,1 en 0,5 tonen); Ridge; UK + Hong Kong.

De 16 inputs (zoals in de app: 7 weer, 6 huisprofiel, 3 kalibratie):
  weer (7)        GHI, KT (helderheid), heldere-hemel-GHI, temperatuur, wind 10 m, bewolking, cos(zenit)
  huisprofiel (6) kWp, dakhoek, richting, breedtegraad, lengtegraad, hoogte
  kalibratie (3)  f (niveaufactor), c (heldere-hemelschaal), K (gemiddelde helderheid): laatste 4 weken (model_v2)
  + 17e: pvlib-schatting (als fractie van de capaciteit).
Huisprofiel is constant binnen een huis: in de heatmap blijft die cel leeg als er geen spreiding is.

Verleden (mu, sigma): zelfde tijdslot, vorige 7 dagen met data (min. 3), alleen data van VOOR die dag.
Selectie en heatmap ALLEEN op de trainingsrijen (geen lek). r met sklearn.feature_selection.r_regression.
Runnen: F5 in Spyder/VS Code, na taak5a_hkust_tests.py en taak5b_ukpv_tests.py (die maken de caches).
"""

# %% Imports en paden
from pathlib import Path
import json
import sys
import warnings
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.feature_selection import r_regression
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

try:
    ROOT = Path(__file__).resolve().parent
except NameError:          # Spyder/interactief
    ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
from solarcore.config import (HKUST_RESULTS, HKUST_LOCATION, UKPV_RESULTS, UKPV_FC_START, UKPV_TRAIN_END,  # noqa: E402
                              UKPV_PERIOD, CAPACITY_QUANTILE, MIN_COSZ)
from solarcore.model_v2 import rolling_stats   # noqa: E402

warnings.filterwarnings("ignore")
OUT = ROOT / "resultaten" / "taak8"
OUT.mkdir(parents=True, exist_ok=True)
pd.set_option("display.width", 230)
THRESHOLDS = (0.1, 0.3, 0.5)
CHOSEN_THRESHOLD = 0.3
PAST_DAYS, PAST_MIN = 7, 3
GROUPS = {"weer": ["GHI", "KT", "CS_GHI_IN", "T_AIR_IN", "WIND", "CLOUD_IN", "COSZ"],
          "huisprofiel": ["KWP_IN", "TILT", "AZIMUTH", "LAT", "LON", "ELEV"],
          "kalibratie": ["CAL_F", "CAL_C", "CAL_K"],
          "pvlib": ["PVLIB"]}
F17 = [c for cols in GROUPS.values() for c in cols]


# %% 1. Data per dataset -> zelfde kolommen (PLANT, DATE_TIME, DAY, SLOT, COSZ, P_KW, CS_GHI, 17 features)
def ukpv_frame():
    """UK: 40 huizen, halfuur, ECMWF-voorspelling van de dag ervoor (_F1). Train 6 mrt - 30 jun 2024, test jul - mrt."""
    from solarcore.ukpv import chosen_systems, era5_system, model_frame
    chosen = chosen_systems()
    shift = json.loads((UKPV_RESULTS / "stap3_tests" / "samenvatting.json").read_text(encoding="utf-8"))["tijdverschuiving_min"]
    d = model_frame(int(shift), chosen)
    d = d[d.OK].copy()
    d["GHI"], d["KT"], d["CS_GHI_IN"] = d.GHI_W_F1, d.KT_W_F1, d.CS_GHI_W_F1
    d["T_AIR_IN"], d["WIND"], d["CLOUD_IN"] = d.T_F1, d.WS10_F1, d.CLOUD_F1
    elev = {sid: era5_system(chosen, sid)[1] for sid in chosen.index}
    d["KWP_IN"], d["TILT"], d["AZIMUTH"] = d.KWP, d.PLANT.map(chosen.tilt), d.PLANT.map(chosen.orientation)
    d["LAT"], d["LON"], d["ELEV"] = d.PLANT.map(chosen.latitude_rounded), d.PLANT.map(chosen.longitude_rounded), d.PLANT.map(elev)
    d["PV_KW"] = d.PHYS_F1 * d.KWP
    end = UKPV_PERIOD[1]
    return d, (UKPV_FC_START, UKPV_TRAIN_END), ("2024-07-01", end)


def hkust_frame():
    """Hong Kong: 5 platte daken, kwartier, ERA5 (achteraf, geen voorspelling). Train 2021-2022, test 2023."""
    from solarcore.hkust import load_clean, load_era5_hk, add_era5, pvlib_ac_kw
    from solarcore.physics import PARAMS
    shift = pd.read_csv(HKUST_RESULTS / "stap3_tests" / "tijdverschuiving_era5.csv", index_col=0)
    h, elev = load_era5_hk()
    d = add_era5(load_clean(), h, elev, int(shift.mean(axis=1).idxmax()))
    d = d[d.OK].copy()
    d["GHI"], d["KT"], d["CS_GHI_IN"] = d.GHI_W, d.KT_W, d.CS_GHI_W
    d["T_AIR_IN"], d["WIND"], d["CLOUD_IN"] = d["T"], d.WS10, d.CLOUD
    d["KWP_IN"], d["TILT"], d["AZIMUTH"] = d.KWP_DC, 0.0, 180.0               # alle stations plat (#25)
    d["LAT"], d["LON"], d["ELEV"] = HKUST_LOCATION[0], HKUST_LOCATION[1], elev
    d["PV_KW"] = pvlib_ac_kw(d, d.KWP_DC.values, d.KWP_AC.values, PARAMS)
    return d, ("2021-01-01", "2022-12-31"), ("2023-01-01", "2023-12-31")


def between(d, a, b):
    return (d.DATE_TIME >= pd.Timestamp(a)) & (d.DATE_TIME < pd.Timestamp(b) + pd.Timedelta("1D"))


# %% 2. Kalibratie (3), pvlib (1), target, verleden (mu, sigma)
def add_calibration(d):
    """f, c, K per huis en week uit de 4 weken ervoor (zelfde code als eindmodel v2 in de app)."""
    d["WEEK"] = (d.DAY - 1) // 7
    st = rolling_stats(d[["PLANT", "WEEK", "P_KW", "PV_KW", "CS_GHI", "COSZ"]])
    st = st.rename(columns={"f": "CAL_F", "c": "CAL_C", "K": "CAL_K"})[["PLANT", "WEEK", "CAL_F", "CAL_C", "CAL_K"]]
    return d.merge(st, on=["PLANT", "WEEK"], how="left")


def add_past(d, cols):
    """Per feature: gemiddelde en std van hetzelfde slot over de vorige PAST_DAYS dagen (shift 1: nooit vandaag)."""
    d = d.sort_values(["PLANT", "SLOT", "DATE_TIME"]).copy()
    g = d.groupby(["PLANT", "SLOT"])
    for c in cols:
        prev = g[c].shift(1)
        roll = prev.groupby([d.PLANT, d.SLOT]).rolling(PAST_DAYS, min_periods=PAST_MIN)
        d[f"{c}_MU"] = roll.mean().reset_index(level=[0, 1], drop=True)
        d[f"{c}_SD"] = roll.std().reset_index(level=[0, 1], drop=True)
    return d.sort_values(["PLANT", "DATE_TIME"])


def prepare(d, train):
    cap = d[between(d, *train) & (d.COSZ > MIN_COSZ)].groupby("PLANT").P_KW.quantile(CAPACITY_QUANTILE)
    d = add_calibration(d)
    d["FRAC"] = d.P_KW / d.PLANT.map(cap)
    d["PVLIB"] = d.PV_KW / d.PLANT.map(cap)
    d = add_past(d, F17)
    return d, [f"{c}{s}" for c in F17 for s in ("", "_MU", "_SD")]


# %% 3. Correlatie, heatmap, selectie
def target_r(tr, cols):
    """r (Pearson) van elke feature met het target, met sklearn.feature_selection.r_regression (alleen training)."""
    x = SimpleImputer(strategy="median", keep_empty_features=True).fit_transform(tr[cols])
    with np.errstate(divide="ignore", invalid="ignore"):
        r = r_regression(x, tr.FRAC.values)
    r = np.where(np.isfinite(r) & (x.std(axis=0) > 0), r, 0.0)  # constante feature (geen spreiding) -> r = 0
    return pd.Series(r, index=cols)


def heatmap(tr, cols, path, title):
    c = tr[cols + ["FRAC"]].corr()
    n = len(c)
    fig, ax = plt.subplots(figsize=(max(7, n * 0.28), max(6, n * 0.26)))
    im = ax.imshow(c.values, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(n), c.columns, rotation=90, fontsize=6 if n > 20 else 8)
    ax.set_yticks(range(n), c.index, fontsize=6 if n > 20 else 8)
    if n <= 20:
        for i in range(n):
            for j in range(n):
                if np.isfinite(c.values[i, j]):
                    ax.text(j, i, f"{c.values[i, j]:.2f}", ha="center", va="center", fontsize=5)
    fig.colorbar(im, ax=ax, shrink=0.7, label="Pearson r")
    ax.set_title(title, fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return c


# %% 4. Ridge per featureset; fout per huis-dag -> mu +- sigma en CV
def daily_nrmse(te, pred):
    e = pd.DataFrame({"PLANT": te.PLANT.values, "DAY": te.DAY.values, "se": (te.FRAC.values - pred) ** 2})
    return np.sqrt(e.groupby(["PLANT", "DAY"]).se.mean()) * 100


def fit_predict(tr, te, cols):
    m = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True), StandardScaler(), Ridge(alpha=1.0))
    m.fit(tr[cols], tr.FRAC)
    return np.clip(m.predict(te[cols]), 0, None) * (te.COSZ.values > MIN_COSZ)


def summary(te, pred):
    dn = daily_nrmse(te, pred)
    mu, sd = float(dn.mean()), float(dn.std())
    return {"nRMSE_%": float(np.sqrt(((te.FRAC.values - pred) ** 2).mean()) * 100),
            "dag_mu_%": mu, "dag_sigma_%": sd, "CV_%": sd / mu * 100, "huis_dagen": int(len(dn))}


def run(name, frame):
    print(f"\n========== {name} ==========")
    d, train, test = frame()
    d, f51 = prepare(d, train)
    tr = d[between(d, *train) & d.FRAC.notna()]
    te = d[between(d, *test) & d.FRAC.notna()]
    print(f"train {train}: {len(tr)} rijen | test {test}: {len(te)} rijen")
    out = OUT / name
    out.mkdir(exist_ok=True)
    heatmap(tr, F17, out / "heatmap_17.png", f"{name}: 17 features + target (training)")
    heatmap(tr, f51, out / "heatmap_51.png", f"{name}: 51 features + target (training)")
    r = target_r(tr, f51)
    r_tab = pd.DataFrame({"r": r, "abs_r": r.abs()}).sort_values("abs_r", ascending=False)
    r_tab.round(4).to_csv(out / "r_met_target.csv")
    print("Top 15 |r| met het target (training):"); print(r_tab.head(15).round(3).to_string())
    sets = {"pvlib x f (zoals eindmodel v2, geen Ridge)": None,
            "Ridge 17 (baseline)": F17, "Ridge 51 (alles)": f51}
    for t in THRESHOLDS:
        sets[f"Ridge 51, |r| >= {t}"] = list(r.index[r.abs() >= t])
    rows, chosen = {}, {}
    for n, cols in sets.items():
        if cols is None:
            pred = np.clip(te.CAL_F.fillna(1.0).values * te.PVLIB.values, 0, None) * (te.COSZ.values > MIN_COSZ)
        elif not cols:
            print(f"  {n}: geen features boven de drempel, overgeslagen"); continue
        else:
            pred = fit_predict(tr, te, cols)
        rows[n] = {"features": len(cols) if cols else 1, **summary(te, pred)}
        chosen[n] = cols
    tab = pd.DataFrame(rows).T
    print("\nTest (nRMSE in % van de capaciteit; dag = per huis-dag, mu +- sigma, CV = sigma / mu):")
    print(tab.round(2).to_string())
    tab.round(4).to_csv(out / "vergelijking.csv")
    sel = chosen.get(f"Ridge 51, |r| >= {CHOSEN_THRESHOLD}") or []
    (out / "samenvatting.json").write_text(json.dumps(
        {"dataset": name, "train": train, "test": test, "drempel": CHOSEN_THRESHOLD, "gekozen_features": sel,
         "resultaten": tab.round(4).to_dict("index")}, indent=2, ensure_ascii=False, default=float), encoding="utf-8")
    return tab


# %% 5. Run (niet bij import vanuit taak9_plots.py)
if __name__ == "__main__":
    results = {"ukpv": run("ukpv", ukpv_frame), "hkust": run("hkust", hkust_frame)}
    print("\nKlaar met TAAK 8. Resultaten in", OUT)
