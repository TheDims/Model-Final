# Contributing – working rules

How the team works in this repository. The decision log is [`DECISIONS.md`](DECISIONS.md); results are in
[`docs/RESULTS.md`](docs/RESULTS.md).

## Testing protocol (the core)

- **Split in time, in whole days, never at random.** No `shuffle`; the split is computed in code from the dates
  (`solarcore/config.py`: `RUNS`, `TRAIN_FRACTION`).
- **Choose only inside the training period.** Model, features and settings are chosen on validation folds within the
  training data. Selection rule (fixed in advance): lowest mean nRMSE; difference < 0.5 pp → the simplest model;
  a complex model (RF, GB, MLP) only if it is ≥ 1 pp better and better on every fold.
- **Fix the setup before looking at the test data**, write it in `DECISIONS.md`, and do not change it afterwards.
  The test never changes the choice. A test on data that was already seen is labelled "in hindsight".
- **No leaks.** Capacity, scalers, clear-sky scale, time shifts, band and factor come from the training data only.
  Lags and rolling means only look back (no `center=True`, no `shift(-1)`). The plant sensor is never an input for a
  model that a house should use.
- **Always next to every model:** the baselines mean day, persistence and smart persistence; a bootstrap over test
  days (90 % interval) for every difference that matters.
- **Report honestly:** facts separate from assumptions; worse results are written down too.

## Metrics

nRMSE (RMSE / capacity, daytime) is the main metric; also nMAE, RMSE and MAE in kW, R², daily error and skill.
No MAPE (it explodes when the power is close to 0). Residuals are checked from phase 1 on.

## Code

- Shared code lives in `solarcore/`; constants (paths, splits, thresholds, colours) only in `solarcore/config.py`.
- Scripts run with F5 in Spyder and in VS Code (`# %%` cells), `random_state = 42`.
- Every step writes tables (`.csv`), figures (`.png`, ≥ 150 dpi) and a `samenvatting.json` (summary) to `resultaten/`.
  Results of another step are never overwritten; `resultaten/split30/` is the archive of run 1.
- All chart text is English: `plots.save()` translates it through `solarcore/labels_en.py`.
- File names, column names and code comments are partly Dutch (see the glossary in `README.md`).
- The app's user data (`app/gebruiker/`) and the neighbour table (`modellen/community_f.csv`) never go into git (GDPR).

## Language and naming

README, docs, decision log, charts, pull requests and commit messages are in English. The model the app uses is
called **"final model"** in all text (file `modellen/model_final_v2.joblib`; the `v2` in file names stays so that
paths keep working).

## Git

One branch per task; `main` only through a pull request that a teammate merges; a tag (`v2.0`, `v2.1`, …) for every
new model version. Before a pull request: `python app/test_usage.py`, `python app/test_neighbours.py` and, when the
app or the model changed, `python app/test_app.py`.
