# -*- coding: utf-8 -*-
"""
TAAK 9b - Prognose tegen meting, spreiding per dag, tijd per sample en rijen (feedback meeting 11, 3 Dec 2026)
============================================================================================================
Rode notities van de docenten (wiki report:eva en TeXposit) die de ruwe data nodig hebben:
  1. forecast vs actual power voor Hong Kong en de UK met het eindmodel (3 voorbeelddagen + dagenergie);
  2. spreiding van de fout per huis-dag en per type dag (helder, half bewolkt, bewolkt);
  3. tijd per sample, nRMSE, nMAE en R² voor elk model (zelfde test, zelfde rijen);
  4. aantal rijen en inhoud per dataset (TeXposit, tabel tab:datasets).
India (Kaggle) staat al in resultaten/split70/fase3/voorbeelddagen.png.
Hergebruikt de data- en featurecode van taak8_features.py. Runnen: F5, na taak8_features.py (zelfde caches).
"""

# %% Imports en paden
from pathlib import Path
import json
import sys
import time
import warnings
import joblib
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

try:
    ROOT = Path(__file__).resolve().parent
except NameError:          # Spyder/interactief
    ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
from solarcore.config import CAPACITY_QUANTILE, MIN_COSZ, APP_MODEL_FILE, BLUE, ORANGE, INK2   # noqa: E402
from solarcore.plots import style, save   # noqa: E402
from solarcore import model_v2 as v2   # noqa: E402
from taak8_features import ukpv_frame, hkust_frame, prepare, between, add_calibration, F17   # noqa: E402

warnings.filterwarnings("ignore")
OUT = ROOT / "resultaten" / "taak9"
OUT.mkdir(parents=True, exist_ok=True)
style()
W_DA = float(joblib.load(APP_MODEL_FILE)["v2"]["menggewicht_dagvooruit"])   # zelfde menggewicht als de app
KT_CLASSES = [(-1, 0.3, "Cloudy"), (0.3, 0.6, "Partly cloudy"), (0.6, 9, "Clear")]   # daggemiddelde KT van het weer


# %% 1. Modellen: eindmodel (zoals de app) en de vergeleken regressies, met tijd per sample
def final_model(d, cap, w=None):
    """Eindmodel: w x f x pvlib + (1 - w) x gemiddelde dag (K x c x heldere hemel), als fractie van de capaciteit."""
    w = W_DA if w is None else w
    pred, _ = v2.predict(d.PVLIB.values * d.PLANT.map(cap).values, d.CS_GHI.values,
                         d.CAL_F.fillna(1.0).values, d.CAL_C.values, d.CAL_K.values, w=w)
    return np.clip(pred / d.PLANT.map(cap).values, 0, None) * (d.COSZ.values > MIN_COSZ)


def models():
    imp = lambda: SimpleImputer(strategy="median", keep_empty_features=True)   # noqa: E731
    return {"LR on pvlib estimate": (make_pipeline(imp(), LinearRegression()), ["PVLIB"]),
            "Ridge, 17 features": (make_pipeline(imp(), StandardScaler(), Ridge(alpha=1.0)), F17),
            "Random forest, 17 features": (make_pipeline(imp(), RandomForestRegressor(
                n_estimators=100, min_samples_leaf=20, n_jobs=-1, random_state=0)), F17),
            "Gradient boosting, 17 features": (make_pipeline(imp(), HistGradientBoostingRegressor(random_state=0)), F17)}


def scores(y, p):
    e = p - y
    return {"nRMSE_%": float(np.sqrt((e ** 2).mean()) * 100), "nMAE_%": float(np.abs(e).mean() * 100),
            "R2": float(1 - (e ** 2).sum() / ((y - y.mean()) ** 2).sum())}


def compare(tr, te, cap):
    rows, preds = {}, {}
    # "fit" van het eindmodel = de weekelijkse kalibratie (f, c, K uit de laatste 4 weken), op de testrijen gemeten
    t0 = time.perf_counter(); add_calibration(te[["PLANT", "DAY", "P_KW", "PV_KW", "CS_GHI", "COSZ"]].copy())
    t1 = time.perf_counter(); p = final_model(te, cap); t2 = time.perf_counter()
    rows["Final model (app)"] = {"fit_us_per_sample": (t1 - t0) / len(te) * 1e6,
                                 "predict_us_per_sample": (t2 - t1) / len(te) * 1e6, **scores(te.FRAC.values, p)}
    preds["Final model (app)"] = p
    for name, (m, cols) in models().items():
        t0 = time.perf_counter(); m.fit(tr[cols], tr.FRAC); t1 = time.perf_counter()
        p = np.clip(m.predict(te[cols]), 0, None) * (te.COSZ.values > MIN_COSZ); t2 = time.perf_counter()
        rows[name] = {"fit_us_per_sample": (t1 - t0) / len(tr) * 1e6, "predict_us_per_sample": (t2 - t1) / len(te) * 1e6,
                      **scores(te.FRAC.values, p)}
        preds[name] = p
    return pd.DataFrame(rows).T, preds


# %% 2. Figuren: voorbeelddagen + dagenergie, spreiding per type dag
def day_table(te, pred):
    t = te[["PLANT", "DAY", "FRAC", "KT"]].assign(PRED=pred, SE=(pred - te.FRAC.values) ** 2)
    day = t.groupby(["PLANT", "DAY"]).agg(E_REAL=("FRAC", "sum"), E_PRED=("PRED", "sum"), KT=("KT", "mean"), MSE=("SE", "mean"))
    day["NRMSE"] = np.sqrt(day.MSE) * 100
    day["TYPE"] = pd.cut(day.KT, [a for a, _, _ in KT_CLASSES] + [9], labels=[n for _, _, n in KT_CLASSES])
    return day.reset_index()


def plot_examples(name, te, pred, day, hours_per_step):
    """Huis met de mediane fout; een heldere, half bewolkte en bewolkte testdag; rechts de dagenergie van alle huis-dagen."""
    home = day.groupby("PLANT").NRMSE.mean().sort_values().index[len(day.PLANT.unique()) // 2]
    dh = day[day.PLANT == home]
    picks = [(n, dh[dh.TYPE == n].sort_values("NRMSE").iloc[len(dh[dh.TYPE == n]) // 2].DAY)
             for _, _, n in reversed(KT_CLASSES) if (dh.TYPE == n).any()]
    fig, axes = plt.subplots(1, len(picks) + 1, figsize=(4 * (len(picks) + 1), 3.4))
    t = te.assign(PRED=pred)
    for ax, (label, dd) in zip(axes, picks):
        g = t[(t.PLANT == home) & (t.DAY == dd)]
        ax.plot(g.DATE_TIME.dt.hour + g.DATE_TIME.dt.minute / 60, g.FRAC * 100, color="black", lw=1.4, label="Measured")
        ax.plot(g.DATE_TIME.dt.hour + g.DATE_TIME.dt.minute / 60, g.PRED * 100, color=BLUE, lw=2, label="Final model")
        ax.set(title=f"{label}, {g.DATE_TIME.dt.date.iloc[0]}", xlabel="hour (local time)", ylabel="power (% of capacity)")
    axes[0].legend(fontsize=8)
    ax = axes[-1]
    e = day.assign(E_REAL=day.E_REAL * hours_per_step, E_PRED=day.E_PRED * hours_per_step)   # kWh per kW capaciteit
    ax.scatter(e.E_REAL, e.E_PRED, s=4, alpha=0.3, color=BLUE)
    lim = float(max(e.E_REAL.max(), e.E_PRED.max())) * 1.05
    ax.plot([0, lim], [0, lim], color=INK2, lw=1, ls="--")
    ax.set(title="Daily energy, all home-days", xlabel="measured (kWh per kW)", ylabel="forecast (kWh per kW)",
           xlim=(0, lim), ylim=(0, lim))
    fig.suptitle(f"{name}: final model against measured power (test period)", x=0.01, ha="left", fontsize=10)
    save(fig, OUT / f"03_{name.lower().replace(' ', '_')}_forecast_vs_actual.png")
    plt.close(fig)


def plot_spread(days):
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6))
    for (name, day), c in zip(days.items(), (BLUE, ORANGE)):
        axes[0].hist(day.NRMSE.clip(upper=50), bins=40, alpha=0.6, color=c,
                     label=f"{name}: {day.NRMSE.mean():.1f} ± {day.NRMSE.std():.1f} %")
    axes[0].set(title="Error per home and day", xlabel="daily nRMSE (%, capped at 50)", ylabel="number of home-days")
    axes[0].legend(fontsize=8)
    types = [n for _, _, n in reversed(KT_CLASSES)]
    for i, ((name, day), c) in enumerate(zip(days.items(), (BLUE, ORANGE))):
        data = [day.NRMSE[day.TYPE == t].values for t in types]
        b = axes[1].boxplot(data, positions=np.arange(len(types)) + (i - 0.5) * 0.35, widths=0.3, showfliers=False,
                            patch_artist=True)
        for patch in b["boxes"]:
            patch.set(facecolor=c, alpha=0.6)
    axes[1].legend([plt.Rectangle((0, 0), 1, 1, color=c, alpha=0.6) for c in (BLUE, ORANGE)], list(days), fontsize=8)
    axes[1].set(title="Error by type of day (weather input)", xticks=range(len(types)), xticklabels=types,
                ylabel="daily nRMSE (%)")
    save(fig, OUT / "04_spread_per_day.png")
    plt.close(fig)


# %% 3. Run per dataset (F5 draait alles)
def run(name, frame, hours_per_step):
    print(f"\n========== {name} ==========")
    raw, train, test = frame()
    d, _ = prepare(raw, train)
    cap = d[between(d, *train) & (d.COSZ > MIN_COSZ)].groupby("PLANT").P_KW.quantile(CAPACITY_QUANTILE)
    tr = d[between(d, *train) & d.FRAC.notna()]
    te = d[between(d, *test) & d.FRAC.notna()]
    tab, preds = compare(tr, te, cap)
    print(tab.round(3).to_string())
    day = day_table(te, preds["Final model (app)"])
    plot_examples(name, te, preds["Final model (app)"], day, hours_per_step)
    info = {"systems": int(raw.PLANT.nunique()), "rows_total": int(len(raw)), "rows_train": int(len(tr)),
            "rows_test": int(len(te)), "train": list(train), "test": list(test),
            "start": str(raw.DATE_TIME.min()), "end": str(raw.DATE_TIME.max())}
    print("rijen:", info)
    return tab, day, info


if __name__ == "__main__":
    results = {"Hong Kong": run("Hong Kong", hkust_frame, 0.25), "United Kingdom": run("United Kingdom", ukpv_frame, 0.5)}
    plot_spread({n: r[1] for n, r in results.items()})
    pd.concat({n: r[0] for n, r in results.items()}).round(4).to_csv(OUT / "modellen_tijd_per_sample.csv")
    pd.concat({n: r[1].groupby("TYPE", observed=True).NRMSE.agg(["count", "mean", "std"]) for n, r in results.items()}
              ).round(2).to_csv(OUT / "fout_per_type_dag.csv")
    (OUT / "datasets_rijen.json").write_text(json.dumps({n: r[2] for n, r in results.items()}, indent=2), encoding="utf-8")
    assert all(r[0].loc["Final model (app)", "nRMSE_%"] < 30 for r in results.values()), "eindmodel onverwacht slecht"
    print("\nKlaar met TAAK 9b. Stuur de map", OUT, "door (png + csv + json).")
