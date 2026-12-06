# AquaCheck

AquaCheck is a Flask research prototype for classifying river oxygen quality from seven user-entered water measurements. It combines a saved Random Forest model with an interactive dashboard, a hypothetical Scenario Lab, and browser-local prediction history.

> **Research use only.** Good, Moderate, and Poor are model labels derived from a research labeling process that adapted selected CONAGUA dissolved-oxygen criteria. They are not official CONAGUA classifications, regulatory decisions, or drinking-water safety results. Philippine-specific accuracy has not been established, and fresh independent validation is still needed.

## Problem statement

River water-quality measurements can be difficult to interpret consistently. This project explores whether a machine-learning model trained on labeled river observations can provide a preliminary oxygen-quality classification from common measurements. The model is a research aid and does not replace field sampling, laboratory analysis, or official monitoring.

## Objectives

- Build a web interface for entering seven river water-quality measurements.
- Return a Good, Moderate, or Poor model classification using the saved Random Forest.
- Show dataset summaries and trends based on the packaged Mexico dataset.
- Let users compare measured and hypothetical inputs in Scenario Lab.
- Keep successful user predictions in browser-local history.

## Dataset source and description

The packaged final dataset is a 10,243-row Mexico river-station subset attributed to the UNEP GEMS/Water Global Freshwater Quality Archive (GFQA), Version 3. It covers observations dated 2017–2021 and includes the seven model input measurements, sample metadata, measured dissolved-oxygen saturation, and the research target `Oxygen_Quality_Class` (Good, Moderate, Poor). The app uses this CSV for dashboard summaries and historical observation browsing; user predictions are separate.

The source archive describes its included data as available under an open-data policy equivalent to CC BY 4.0. Retain attribution when redistributing derived data. Original measurements remain attributable to their data providers, so confirm that the exact included records and any school or institutional rules permit republication before making the repository public. The app dataset is a processed subset, not the full GFQA archive.

## Data preprocessing

The packaged CSV has 10,243 rows and 16 columns. The inspected file has no missing values in the seven input measurements, date, station, country, water type, or target; `Water Body Name` is empty throughout. All rows identify Mexico and `River station`.

At runtime, the Flask app parses sample dates, converts the seven measurement columns to numeric values for summaries and charts, and exposes `Oxygen_Quality_Class` as the displayed research label. For prediction, the backend validates seven finite numeric inputs and derives two model features. The measured `DO_Saturation_pct` column and the target label are not supplied to the model.

The project folder does not include the original training/cleaning notebook or a complete preprocessing log. Therefore, details beyond the final prepared dataset and the runtime processing described above (such as the exact row-selection, missing-data, and split procedures) are not asserted here.

## Classification criteria

The saved artifact records that the oxygen-quality labels adapt CONAGUA dissolved-oxygen saturation criteria. The classes displayed by AquaCheck are research/dataset labels, not official CONAGUA category names or a regulatory determination. The exact label-construction thresholds are not included as a separate project file; consult the research team's source notes before presenting specific cutoff values.

## Machine-learning methodology

- **Final estimator:** Random Forest (`RandomForestClassifier`), stored in `models_mexico/aquacheck_mexico_FINAL_model.joblib`.
- **Target:** `Oxygen_Quality_Class`.
- **User inputs (in order):** `pH`, `Temperature_C`, `DO_mg_L`, `EC_uS_cm`, `Nitrate_as_N_mg_L`, `Turbidity`, `BOD_mg_L`.
- **Training features (in order):** those seven inputs followed by `Estimated_DO_Solubility` and `Estimated_DO_Saturation`.
- **Feature formulas:**

  ```text
  Estimated_DO_Solubility = 14.652 - 0.41022 * temp + 0.007991 * temp**2 - 0.000077774 * temp**3
  Estimated_DO_Saturation = DO_mg_L / Estimated_DO_Solubility * 100
  ```

  `temp` is `Temperature_C`; both features are calculated in the Python backend. The saved model metadata specifies the feature names and order. It was serialized with scikit-learn 1.6.1.

The final dataset contains 10,243 original observations: 8,184 training records and 2,059 testing records. The test set was repeatedly evaluated during model experimentation, so these results may be optimistic. Fresh, independent validation is necessary. No claim of independent or Philippine-specific validation is made.

## Final Random Forest evaluation

The following verified results are reported for the 2,059-record test set. Weighted averages account for each class's support; macro averages give each class equal weight.

| Overall measure | Result |
| --- | ---: |
| Accuracy | 91.79% |
| Correct predictions | 1,890 |
| Incorrect predictions | 169 |

| Average | Precision | Recall | F1-score |
| --- | ---: | ---: | ---: |
| Weighted average | 91.77% | 91.79% | 91.77% |
| Macro average | 88.40% | 87.11% | 87.73% |

| Class | Precision | Recall | F1-score | Support |
| --- | ---: | ---: | ---: | ---: |
| Good | 95.35% | 96.53% | 95.94% | 1,382 |
| Moderate | 78.30% | 78.51% | 78.40% | 363 |
| Poor | 91.55% | 86.31% | 88.85% | 314 |

Moderate performance remains an area for improvement. A model probability, where shown, is not a guaranteed prediction accuracy for an individual river sample.

## System features

- Responsive Flask dashboard with Mexico dataset totals, summaries, trends, class counts, and searchable historical observations.
- Water Quality Prediction form with seven validated measurement inputs and actual inference from the final saved model.
- Scenario Lab for comparing original and hypothetical measurements using the same model; scenarios are not added to prediction history.
- Prediction results and browser-local prediction history (`localStorage`). History is stored in the user's browser, not in the packaged research CSV.
- About and methodology information, including model limitations and derived features.

## Project files for a runnable submission

Submit the application source and the final artifacts it loads:

```text
app.py
requirements.txt
templates/index.html
static/script.js
static/style.css
models_mexico/aquacheck_mexico_FINAL_model.joblib
models_mexico/aquacheck_mexico_FINAL_dataset.csv
```

`models_mexico/RF_tuning_comparison.csv` is a small supporting experiment file and may be included if it is part of the team's research record. The repository currently does **not** contain `FINAL_model_comparison.csv`, `FINAL_evaluation.csv`, or `FINAL_classification_report.csv`. Older Mexico models/data and the earlier Class C models/data are not needed to run the current app; `.gitignore` excludes those backups from a new Git submission without deleting them locally.

## Installation and usage

Python 3.11.9 is the environment used to verify the final model. In a terminal at the project root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python app.py
```

On macOS/Linux, activate with `source .venv/bin/activate`, then install requirements and run `python app.py`. Open <http://127.0.0.1:5000/>. Do not commit the virtual environment. The development server is intended for local demonstration; cloud deployment has not been completed or verified.

Main routes:

| Route | Use |
| --- | --- |
| `GET /` | Website |
| `GET /api/dashboard` | Dataset summary statistics |
| `GET /api/chart-data?measurement=pH` | Yearly averages for a selected input |
| `GET /api/history` | Paginated research observations from the CSV |
| `POST /predict` | Validated model prediction from seven JSON measurements |

## Limitations

- This is an experimental preliminary river oxygen-quality classifier, not a drinking-water safety tool or official compliance assessment.
- The source observations are from Mexico. Philippine-specific accuracy has not been established; use outside the training context needs independent local validation.
- The test set was repeatedly evaluated during model experimentation, and fresh independent validation remains necessary.
- Moderate-class performance is weaker than Good-class performance and needs improvement.
- Labels are research-defined adaptations of reference criteria, not official CONAGUA classifications.
- The dataset is historical, not a live sensor feed; output depends on user-provided measurements and can be affected by data quality and model limitations.
- The training notebook, complete training/cleaning log, and three named final evaluation CSVs are absent from this project snapshot.
- Model output probabilities are not guarantees of accuracy or safety.

## Group members

No group roster was present in the inspected project files. Add the verified member names and, if required by the school, their roles before submission. Do not guess or publish personal identifiers without the group's approval.

## References

1. Heinle, M., Lisniak, D., Saile, P., et al. *UNEP GEMS/Water Global Freshwater Quality Archive*, Version 3. Zenodo. <https://doi.org/10.5281/zenodo.18459694>.
2. UNEP GEMS/Water Data Centre. GEMStat data policy and source acknowledgement information. <https://gemstat.org/data-gemstat/data-submission/>.
3. Comisión Nacional del Agua (CONAGUA). *Generalidades de los Indicadores de Calidad del Agua* (official reference material). <https://www.gob.mx/cms/uploads/attachment/file/1015915/Generalidades_Indicadores_de_calidad_del_agua_15082025.pdf>.
4. Creative Commons. *Attribution 4.0 International (CC BY 4.0).* <https://creativecommons.org/licenses/by/4.0/>.

## AI usage disclosure

Generative AI assistance was used to help inspect the project and draft/review this README and `.gitignore`. It did not create or modify the dataset, retrain or replace the model, or verify independent field performance. The project team should review the documentation and follow its school's AI disclosure rules.
