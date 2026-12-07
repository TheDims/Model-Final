# -*- coding: utf-8 -*-
"""
TAAK 9a - Figuren voor het rapport uit opgeslagen resultaten (feedback meeting 11, 3 Dec 2026)
==============================================================================================
Rode notities van de docenten in report:eva ("Add plots showing this"). Geen ruwe data nodig:
leest alleen bestanden in resultaten/ (eindmodel_v2.py en taak5b_ukpv_band.py moeten ooit gedraaid zijn).
  1. nRMSE per dag vooruit (UK, test): eindmodel tegen de gemiddelde dag  -> horizon.csv
  2. dekking van de P10-P90-band per seizoen: eerste band tegen de band van het eindmodel -> json
Runnen: F5 in Spyder/VS Code. Figuren in resultaten/taak9/.
"""

# %% Imports en paden
from pathlib import Path
import json
import sys
import pandas as pd
import matplotlib.pyplot as plt

try:
    ROOT = Path(__file__).resolve().parent
except NameError:          # Spyder/interactief
    ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
from solarcore.config import UKPV_RESULTS, BLUE, ORANGE, GREY, INK2   # noqa: E402
from solarcore.plots import style, save   # noqa: E402

OUT = ROOT / "resultaten" / "taak9"
OUT.mkdir(parents=True, exist_ok=True)
style()

# %% 1. Horizon: nRMSE per dag vooruit
hz = pd.read_csv(UKPV_RESULTS / "eindmodel_v2" / "horizon.csv", index_col="dag")
fig, ax = plt.subplots(figsize=(7.5, 3.8))
ax.plot(hz.index, hz["v2 (gemengd)"], color=BLUE, marker="o", ms=4, lw=2, label="Final model")
ax.plot(hz.index, hz["gemiddelde dag (trainingsperiode)"], color=GREY, ls="--", marker="o", ms=3, lw=1.5,
        label="Average day of the home (baseline)")
ax.axvspan(4.5, 15.5, color=ORANGE, alpha=0.07, lw=0)
ax.text(5, hz.values.max() + 0.6, "from day 5: forecast alone no better than the average day",
        color=INK2, fontsize=8)
ax.set(title="Error grows with the number of days ahead (UK, 40 homes, Jul 2024 – Mar 2025)",
       xlabel="day ahead (1 = tomorrow)", ylabel="nRMSE (% of capacity)", xticks=hz.index,
       ylim=(0, hz.values.max() + 2.5))
ax.legend(loc="lower right", fontsize=8)
save(fig, OUT / "01_horizon_nrmse.png")

# %% 2. Dekking P10-P90 per seizoen
old = json.loads((UKPV_RESULTS / "stap6_band" / "samenvatting.json").read_text(encoding="utf-8"))
new = json.loads((UKPV_RESULTS / "eindmodel_v2" / "model_info_v2.json").read_text(encoding="utf-8"))
seasons = {"voorjaar": "Spring", "zomer": "Summer", "herfst": "Autumn", "winter": "Winter"}
cov = pd.DataFrame({"First range (fixed)": old["per_seizoen"], "Final model (updated weekly)": new["band_per_seizoen_%"]})
cov = cov.reindex(list(seasons)).rename(index=seasons)
cov.loc["All"] = [old["dekking_dag1_%"], new["band_dekking_%"]]
assert cov.notna().all().all(), cov                       # elk seizoen moet in beide bestanden staan
fig, ax = plt.subplots(figsize=(7.5, 4.2))
x = range(len(cov))
ax.bar([i - 0.2 for i in x], cov.iloc[:, 0], 0.4, color=GREY, label=cov.columns[0])
ax.bar([i + 0.2 for i in x], cov.iloc[:, 1], 0.4, color=BLUE, label=cov.columns[1])
for i, (a, b) in enumerate(cov.values):
    ax.text(i - 0.2, a - 6, f"{a:.0f}", ha="center", fontsize=8, color="white")
    ax.text(i + 0.2, b - 6, f"{b:.0f}", ha="center", fontsize=8, color="white")
ax.axhline(80, color=ORANGE, ls="--", lw=1.2, label="Target 80 %")
ax.set(title="Share of measured values inside the P10–P90 range (UK, real day-ahead forecasts)",
       ylabel="coverage (%)", xticks=list(x), xticklabels=cov.index, ylim=(0, 100))
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=3, fontsize=8)
save(fig, OUT / "02_band_dekking_seizoen.png")
cov.round(1).to_csv(OUT / "band_dekking_seizoen.csv")
print(cov.round(1).to_string())
print("klaar:", OUT)
