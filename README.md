# AquaCheck

AquaCheck is a Flask research prototype for classifying river oxygen quality from seven user-entered water measurements. Its active predictor combines an exported Random Forest and fine-tuned neural network using 50/50 soft voting. The app also includes an interactive dashboard, a hypothetical Scenario Lab, and browser-local prediction history.

> **Research use only.** Good, Moderate, and Poor are model labels derived from a research labeling process that adapted selected CONAGUA dissolved-oxygen criteria. They are not official CONAGUA classifications, regulatory decisions, or drinking-water safety results. Independent validation on new Mexico stations and other regions is still pending.

## Problem statement

River water-quality measurements can be difficult to interpret consistently. This project explores whether a machine-learning model trained on labeled river observations can provide a preliminary oxygen-quality classification from common measurements. The model is a research aid and does not replace field sampling, laboratory analysis, or official monitoring.

## Objectives

- Build a web interface for entering seven river water-quality measurements.
- Return a Good, Moderate, or Poor model classification using the exported hybrid ensemble.
- Show dataset summaries and trends based on the locally supplied Mexico dataset.
- Let users compare measured and hypothetical inputs in Scenario Lab.
- Keep successful user predictions in browser-local history.

## Dataset source and description

The AquaCheck dataset is a processed 10,243-row Mexico river-station subset attributed to the UNEP GEMS/Water Global Freshwater Quality Archive (GFQA), Version 3. It covers 2017–2021 and includes the seven input measurements, sample metadata, measured dissolved-oxygen saturation, and the research label `Oxygen_Quality_Class` (Good, Moderate, Poor). The app uses the CSV for dashboard summaries, trends, and historical observations.

### Download and place the dataset

1. Obtain the exact prepared file, `aquacheck_mexico_FINAL_dataset.csv`, from the AquaCheck project team or its approved handoff. The project has no verified public download for this processed file.
2. Create a `models_mexico` folder at the repository root and save the file as `models_mexico/aquacheck_mexico_FINAL_dataset.csv`.
3. The expected file has 10,243 observations and 16 columns. The current local copy has SHA-256 `9CE899C956A1BA08CB714A5D6B36CA396E2A121C5CBC35ACAB4C7D7D9BBA618C`. Use `Get-FileHash models_mexico/aquacheck_mexico_FINAL_dataset.csv -Algorithm SHA256` on Windows or `shasum -a 256 models_mexico/aquacheck_mexico_FINAL_dataset.csv` on macOS/Linux to check an exact copy.

The [GFQA v3 download on Zenodo](https://zenodo.org/records/18459694) provides the upstream `GFQA_v3.zip`. It contains parameter-level data and supporting metadata. AquaCheck requires the team's prepared CSV, including its derived research labels. Renaming an upstream CSV will not reproduce it. The exact preparation and labeling workflow is unavailable in this snapshot.

Zenodo lists GFQA v3 under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), and [GEMStat confirms](https://gemstat.org/update-gfqa/) that the open archive may be reused with attribution. The exact provenance and redistribution clearance for AquaCheck's processed CSV and added labels have not been verified. The CSV stays local and is excluded by `.gitignore`. Before publishing it separately, verify the source records and permission to release the added labels, credit the archive creators and applicable data providers, link the license, and describe the processing and labeling changes.

With the dataset absent, predictions and exported model evaluation can still run. Dataset-dependent summaries, historical trends and records, and the complete integration suite require the CSV.

## Data preprocessing

The local CSV has no missing values in the seven input measurements, date, station, country, water type, or target. `Water Body Name` is empty throughout. All rows identify Mexico and `River station`.

At runtime, the Flask app parses sample dates, converts the seven measurement columns to numeric values for summaries and charts, and exposes `Oxygen_Quality_Class` as the displayed research label. For prediction, the backend validates seven finite numeric inputs and derives two model features. The measured `DO_Saturation_pct` column and the target label are not supplied to the model.

The project folder does not include the original training/cleaning notebook or a complete preprocessing log. Therefore, details beyond the final prepared dataset and the runtime processing described above (such as the exact row-selection, missing-data, and split procedures) are not asserted here.

## Classification criteria

The saved artifact records that the oxygen-quality labels adapt CONAGUA dissolved-oxygen saturation criteria. The classes displayed by AquaCheck are research/dataset labels, not official CONAGUA category names or a regulatory determination. The exact label-construction thresholds are not included as a separate project file; consult the research team's source notes before presenting specific cutoff values.

## Machine-learning methodology

- **Active predictor:** 50/50 soft-voting ensemble of `models/random_forest.joblib` and `models/fine_tuned_nn.keras`.
- **Neural-network preprocessing:** `models/scaler.joblib` is applied only to the neural-network inputs. `models/label_encoder.joblib` maps its output indices to class labels.
- **Model metadata:** `models/metadata.json` provides dataset counts, feature/class order, ensemble weights, evaluation metrics, and confusion matrix. `models/model_comparison.csv` provides the exported model comparison.
- **Target:** `Oxygen_Quality_Class`.
- **User inputs (in order):** `pH`, `Temperature_C`, `DO_mg_L`, `EC_uS_cm`, `Nitrate_as_N_mg_L`, `Turbidity`, `BOD_mg_L`.
- **Model features (in order):** those seven inputs followed by `Estimated_DO_Solubility` and `Estimated_DO_Saturation`.
- **Feature formulas:**

  ```text
  Estimated_DO_Solubility = 14.652 - 0.41022 * temp + 0.007991 * temp**2 - 0.000077774 * temp**3
  Estimated_DO_Saturation = DO_mg_L / Estimated_DO_Solubility * 100
  ```

  `temp` is `Temperature_C`; both features are calculated in the Python backend. The saved model metadata specifies the feature names and order. It was serialized with scikit-learn 1.6.1.

Metadata reports 354 international pretraining records from India and Montenegro combined, without country-level counts. The actual Mexico split is 8,184 training and 2,059 testing records out of 10,243 observations. The dashboard's **Proposed Dataset Split** shows a possible future allocation of 7,170 training, 1,536 validation, and 1,537 testing records. The exported model and evaluation use the actual split above. Fresh evaluation on held-out stations and regions is still pending.

## Exported model evaluation

The exported hybrid metrics come from `models/metadata.json` and its comparison CSV. Values are for the existing 2,059-record Mexico test split and are reported as supplied; the split has been used during model development.

| Measure | Hybrid ensemble |
| --- | ---: |
| Accuracy | 91.65% |
| Macro precision | 87.14% |
| Macro recall | 88.51% |
| Macro F1-score | 87.79% |
| Poor recall | 88.85% |
| Poor predicted as Good | 6 |
| Average prediction confidence | 90.68% |
| Log loss | 0.2192 |

The exported comparison reports Poor-to-Good errors falling from 10 for the original Random Forest to 6 for the hybrid. The hybrid confusion matrix (actual rows, predicted columns in Good, Moderate, Poor order) is:

```text
[[1311, 65, 6],
 [  36, 297, 30],
 [   6, 29, 279]]
```

The matrix contains 1,887 correct predictions out of 2,059. Ensemble probabilities are aligned to metadata class order, averaged at 50/50, checked, and normalized. Per-sample confidence is the probability assigned to the selected class and does not guarantee correctness.

## System features

- Responsive Flask dashboard with Mexico dataset totals, summaries, trends, verified parameter counts, hybrid confusion matrix, and searchable historical observations.
- Water Quality Prediction form with seven validated measurement inputs and 50/50 soft-voting inference.
- Scenario Lab for comparing original and hypothetical measurements using the same model; scenarios are not added to prediction history.
- Prediction results and browser-local prediction history (`localStorage`). History is stored in the user's browser, not in the packaged research CSV.
- About and methodology information, including model limitations and derived features.

## Project files for a runnable submission

The repository includes the application, six active hybrid files, and the integration tests:

```text
app.py
README.md
.gitignore
requirements.txt
templates/index.html
static/script.js
static/style.css
static/welcome-river.jpg
models/random_forest.joblib
models/fine_tuned_nn.keras
models/scaler.joblib
models/label_encoder.joblib
models/metadata.json
models/model_comparison.csv
tests/test_hybrid_integration.py
```

The dataset is supplied separately using the instructions above. Duplicate artifacts, prior training experiments, virtual environments, and local backups are excluded from the submission. The active comparison CSV in `models/` is part of the current evaluation display.

The local Home background, `static/welcome-river.jpg`, was generated for AquaCheck with OpenAI ImageGen from a text prompt. It is a generated scene, not a photograph of a monitoring site. OpenAI's terms assign its rights, if any, in generated output to the user to the extent permitted by law. See the [OpenAI Terms of Use](https://openai.com/policies/terms-of-use/#content).

## Installation and usage

Use 64-bit Python 3.11 on Windows. The app checks for Keras 3.13.2 and scikit-learn 1.6.1, as pinned in `requirements.txt`. Place the prepared dataset before running the integration tests. From the project root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m unittest discover -s tests -v
python app.py
```

On macOS/Linux, activate with `source .venv/bin/activate`, then install requirements and run `python app.py`. Open <http://127.0.0.1:5000/>. Do not commit the virtual environment. The development server is intended for local demonstration; cloud deployment has not been completed or verified.

Main routes:

| Route | Use |
| --- | --- |
| `GET /` | Website |
| `GET /api/dashboard` | Dataset statistics, metadata metrics, comparison, and hybrid confusion matrix |
| `GET /api/chart-data?measurement=pH` | Yearly averages for a selected input |
| `GET /api/history` | Paginated research observations from the CSV |
| `POST /predict` | Predicted category and selected-class confidence from seven JSON measurements |

## Limitations

- This is an experimental preliminary river oxygen-quality classifier, not a drinking-water safety tool or official compliance assessment.
- Mexico is the target fine-tuning/testing domain. The international pretraining records come from India and Montenegro; performance outside the reported evaluation remains unverified.
- The test set was repeatedly evaluated during model experimentation, and fresh independent validation remains necessary.
- Moderate-class performance is weaker than Good-class performance and needs improvement.
- Labels are research-defined adaptations of reference criteria, not official CONAGUA classifications.
- The dataset is historical, not a live sensor feed; output depends on user-provided measurements and can be affected by data quality and model limitations.
- The original training notebook and complete data-preparation log are unavailable in this snapshot.
- Model output probabilities are not guarantees of accuracy or safety.

## Group members

No group roster was present in the inspected project files. Add the verified member names and, if required by the school, their roles before submission. Do not guess or publish personal identifiers without the group's approval.

## References

1. Heinle, M., Lisniak, D., Saile, P., et al. *UNEP GEMS/Water Global Freshwater Quality Archive*, Version 3. Zenodo. <https://doi.org/10.5281/zenodo.18459694>.
2. UNEP GEMS/Water Data Centre. GEMStat data policy and source acknowledgement information. <https://gemstat.org/data-gemstat/data-submission/>.
3. Comisión Nacional del Agua (CONAGUA). *Generalidades de los Indicadores de Calidad del Agua* (official reference material). <https://www.gob.mx/cms/uploads/attachment/file/1015915/Generalidades_Indicadores_de_calidad_del_agua_15082025.pdf>.
4. Creative Commons. *Attribution 4.0 International (CC BY 4.0).* <https://creativecommons.org/licenses/by/4.0/>.

## AI usage disclosure

Generative AI assistance was used for frontend development, the Home background, documentation, and verification. The dataset and saved model artifacts were not created, retrained, or modified during submission preparation. Independent field performance remains unverified.
