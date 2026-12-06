from pathlib import Path
import logging
import math

from flask import Flask, jsonify, render_template, request


app = Flask(__name__)
app.logger.setLevel(logging.INFO)

MODEL_PATH = Path(__file__).resolve().parent / "models_mexico" / "aquacheck_mexico_FINAL_model.joblib"
DATASET_PATH = Path(__file__).resolve().parent / "models_mexico" / "aquacheck_mexico_FINAL_dataset.csv"
FEATURES = [
    "pH",
    "Temperature_C",
    "DO_mg_L",
    "EC_uS_cm",
    "Nitrate_as_N_mg_L",
    "Turbidity",
    "BOD_mg_L",
]
ENGINEERED_FEATURES = ["Estimated_DO_Solubility", "Estimated_DO_Saturation"]
MODEL_FEATURES = FEATURES + ENGINEERED_FEATURES
EXPECTED_OBSERVATION_COUNT = 10_243
CLASSES = {"Good", "Moderate", "Poor"}
CLASS_ORDER = ["Good", "Moderate", "Poor"]
SEARCH_COLUMNS = ["GEMS Station Number", "Sample Date", "Country Name", "Water Type", "Water_Quality_Class"]
MEASUREMENT_LABELS = {
    "pH": "pH",
    "Temperature_C": "Temperature (°C)",
    "DO_mg_L": "Dissolved oxygen (mg/L)",
    "EC_uS_cm": "Electrical conductivity (µS/cm)",
    "Nitrate_as_N_mg_L": "Nitrate as N (mg/L)",
    "Turbidity": "Turbidity (NTU)",
    "BOD_mg_L": "Biological oxygen demand (mg/L)",
}


model_metadata = {}


def load_model():
    """Load the Mexico Random Forest and validate its saved model schema."""
    global model_metadata
    try:
        import joblib
        import sklearn
        from sklearn.ensemble import RandomForestClassifier

        artifact = joblib.load(MODEL_PATH)
        if not isinstance(artifact, dict):
            raise ValueError("Mexico model artifact must contain model and feature metadata.")
        app.logger.info("AquaCheck Mexico model artifact keys: %s", sorted(artifact.keys()))
        model = artifact.get("model")
        if not isinstance(model, RandomForestClassifier):
            raise TypeError("The final Mexico artifact does not contain a RandomForestClassifier.")
        saved_features = artifact.get("features")
        if saved_features is None:
            raise ValueError("The final Mexico artifact is missing its 'features' metadata.")
        saved_features = list(saved_features)
        if saved_features != MODEL_FEATURES:
            raise ValueError(
                f"Model feature order mismatch: expected {MODEL_FEATURES}, got {saved_features}"
            )
        estimator_features = list(getattr(model, "feature_names_in_", []))
        if estimator_features != MODEL_FEATURES:
            raise ValueError(
                f"Estimator feature order mismatch: expected {MODEL_FEATURES}, got {estimator_features}"
            )
        if int(getattr(model, "n_features_in_", 0)) != len(MODEL_FEATURES):
            raise ValueError(f"The Random Forest must accept exactly {len(MODEL_FEATURES)} features.")
        if list(artifact.get("input_features", [])) != FEATURES:
            raise ValueError(f"Model user-input metadata must match the seven form fields: {FEATURES}")
        if artifact.get("target") != "Oxygen_Quality_Class":
            raise ValueError("Unexpected target metadata in the final Mexico model.")
        saved_sklearn = str(artifact.get("sklearn_version", ""))
        if saved_sklearn != sklearn.__version__:
            raise RuntimeError(
                f"Model was saved with scikit-learn {saved_sklearn}; runtime has {sklearn.__version__}."
            )
        saved_classes = {str(label) for label in getattr(model, "classes_", [])}
        if saved_classes != CLASSES:
            raise ValueError(
                f"Model classes mismatch: expected {sorted(CLASSES)}, got {sorted(saved_classes)}"
            )
        if {str(label) for label in artifact.get("class_names", [])} != CLASSES:
            raise ValueError("Model class-name metadata does not match its trained classes.")
        if int(artifact.get("total_observations", -1)) != EXPECTED_OBSERVATION_COUNT:
            raise ValueError("Model observation-count metadata does not match the final Mexico dataset.")
        model_metadata = artifact
        app.logger.info("Loaded AquaCheck model from %s", MODEL_PATH.name)
        return model
    except Exception:
        app.logger.exception("Could not load AquaCheck model from %s", MODEL_PATH)
        return None


model = load_model()


def load_dataset():
    """Load the Mexico labeled dataset for dashboard statistics and browsing."""
    try:
        import pandas as pd

        frame = pd.read_csv(DATASET_PATH)
        required_columns = FEATURES + ["Sample Date", "GEMS Station Number", "Country Name", "Water Type", "Oxygen_Quality_Class"]
        missing = sorted(set(required_columns).difference(frame.columns))
        if missing:
            raise ValueError(f"CSV is missing required columns: {missing}")
        if len(frame) != EXPECTED_OBSERVATION_COUNT:
            raise ValueError(
                f"Expected {EXPECTED_OBSERVATION_COUNT} Mexico observations, found {len(frame)}."
            )
        frame["_sample_date"] = pd.to_datetime(frame["Sample Date"], errors="coerce")
        for feature in FEATURES:
            frame[feature] = pd.to_numeric(frame[feature], errors="coerce")
        # This label is for dataset display/statistics only, never a model input.
        frame["Water_Quality_Class"] = frame["Oxygen_Quality_Class"].astype("string").str.strip()
        app.logger.info(
            "Loaded AquaCheck Mexico dataset: %s rows, %s columns",
            len(frame), len(frame.columns) - 1,
        )
        return frame
    except Exception:
        app.logger.exception("Could not load AquaCheck research dataset from %s", DATASET_PATH)
        return None


dataset = load_dataset()


@app.route("/")
def home():
    """Show the AquaCheck dashboard."""
    return render_template("index.html")


def dataset_unavailable():
    return jsonify({"error": "The Mexico water-quality dataset is unavailable."}), 503


@app.route("/api/dashboard", methods=["GET"])
def dashboard_data():
    """Return observed counts, averages, and class distribution from the CSV."""
    if dataset is None:
        return dataset_unavailable()

    averages = {}
    for feature in FEATURES:
        mean_value = dataset[feature].mean()
        averages[feature] = float(mean_value) if math.isfinite(mean_value) else None

    raw_counts = dataset["Water_Quality_Class"].value_counts(dropna=False)
    counts = {label: int(raw_counts.get(label, 0)) for label in CLASS_ORDER}
    valid_dates = dataset["_sample_date"].dropna()
    return jsonify({
        "source": "Mexico water-quality research dataset",
        "source_note": "Mexico dataset: 10,243 observations, with 8,184 training and 2,059 testing observations.",
        "total_observations": int(len(dataset)),
        "training_observations": model_metadata.get("training_observations"),
        "testing_observations": model_metadata.get("testing_observations"),
        "model_name": model_metadata.get("model_name"),
        "model_accuracy": model_metadata.get("accuracy"),
        "model_macro_f1": model_metadata.get("macro_f1"),
        "class_counts": counts,
        "averages": averages,
        "date_range": {
            "start": valid_dates.min().date().isoformat() if not valid_dates.empty else None,
            "end": valid_dates.max().date().isoformat() if not valid_dates.empty else None,
        },
    })


@app.route("/api/chart-data", methods=["GET"])
def chart_data():
    """Return yearly observed averages for one selected CSV measurement."""
    if dataset is None:
        return dataset_unavailable()

    measurement = request.args.get("measurement", "pH")
    if measurement not in FEATURES:
        return jsonify({"error": "Unknown measurement.", "allowed": FEATURES}), 400

    dated = dataset.loc[dataset["_sample_date"].notna(), ["_sample_date", measurement]].copy()
    dated["year"] = dated["_sample_date"].dt.year
    yearly = dated.groupby("year", sort=True)[measurement].mean().dropna()
    return jsonify({
        "measurement": measurement,
        "label": MEASUREMENT_LABELS[measurement],
        "points": [{"year": int(year), "value": float(value)} for year, value in yearly.items()],
    })


@app.route("/api/history", methods=["GET"])
def research_history():
    """Return a searchable, paginated slice of the historical CSV only."""
    if dataset is None:
        return dataset_unavailable()

    try:
        page = max(1, int(request.args.get("page", "1")))
        per_page = int(request.args.get("per_page", "25"))
    except (TypeError, ValueError):
        return jsonify({"error": "page and per_page must be integers."}), 400
    if not 1 <= per_page <= 100:
        return jsonify({"error": "per_page must be between 1 and 100."}), 400

    query = request.args.get("q", "").strip()
    class_filter = request.args.get("class", "").strip()
    filtered = dataset
    if class_filter:
        if class_filter not in CLASS_ORDER:
            return jsonify({"error": "class must be Good, Moderate, or Poor."}), 400
        filtered = filtered.loc[filtered["Water_Quality_Class"] == class_filter]
    if query:
        import re

        search_text = filtered[SEARCH_COLUMNS].fillna("").astype(str).agg(" ".join, axis=1)
        filtered = filtered.loc[search_text.str.contains(re.escape(query), case=False, na=False)]

    filtered = filtered.sort_values("_sample_date", ascending=False, na_position="last")
    total = len(filtered)
    start = (page - 1) * per_page
    rows = filtered.iloc[start:start + per_page]
    records = []
    for _, row in rows.iterrows():
        records.append({
            "station": _json_value(row["GEMS Station Number"]),
            "sample_date": row["_sample_date"].date().isoformat() if not pd_is_missing(row["_sample_date"]) else None,
            "sample_time": _json_value(row["Sample Time"]),
            "country": _json_value(row["Country Name"]),
            "water_type": _json_value(row["Water Type"]),
            "classification": _json_value(row["Water_Quality_Class"]),
            "measurements": {feature: _json_value(row[feature]) for feature in FEATURES},
        })
    return jsonify({
        "source": "Mexico water-quality research dataset; not official monitoring records.",
        "page": page,
        "per_page": per_page,
        "total": int(total),
        "pages": math.ceil(total / per_page),
        "items": records,
    })


def _json_value(value):
    """Convert pandas/NumPy scalar values to JSON-safe builtins or null."""
    import pandas as pd

    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        value = value.item()
    return value


def pd_is_missing(value):
    import pandas as pd

    return pd.isna(value)


@app.route("/predict", methods=["POST"])
def predict():
    """Validate seven water measurements and return the saved model's class."""
    if model is None:
        return jsonify({"error": "The AquaCheck research model is unavailable."}), 503

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Send the seven measurements as a JSON object."}), 400

    missing = [name for name in FEATURES if name not in payload or payload[name] is None or payload[name] == ""]
    if missing:
        return jsonify({"error": "Some measurements are missing.", "fields": missing}), 400

    values = {}
    errors = {}
    for name in FEATURES:
        value = payload[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            errors[name] = "Enter a numeric measurement."
            continue
        number = float(value)
        if not math.isfinite(number):
            errors[name] = "Enter a finite measurement."
            continue
        if name == "pH" and not 0 <= number <= 14:
            errors[name] = "pH must be between 0 and 14."
        elif name != "Temperature_C" and number < 0:
            errors[name] = "This measurement cannot be negative."
        else:
            values[name] = number

    if errors:
        return jsonify({"error": "Check the highlighted measurements.", "fields": errors}), 400

    try:
        import pandas as pd

        temperature = values["Temperature_C"]
        try:
            estimated_solubility = (
                14.652
                - 0.41022 * temperature
                + 0.007991 * temperature ** 2
                - 0.000077774 * temperature ** 3
            )
        except OverflowError:
            estimated_solubility = math.nan
        if not math.isfinite(estimated_solubility) or estimated_solubility <= 0:
            return jsonify({"error": "Temperature produces invalid estimated dissolved oxygen solubility.", "fields": {"Temperature_C": "Enter a temperature that produces positive estimated DO solubility."}}), 400
        estimated_saturation = values["DO_mg_L"] / estimated_solubility * 100
        if not math.isfinite(estimated_saturation):
            return jsonify({"error": "Could not calculate estimated dissolved oxygen saturation."}), 400
        model_values = {
            **values,
            "Estimated_DO_Solubility": estimated_solubility,
            "Estimated_DO_Saturation": estimated_saturation,
        }
        sample = pd.DataFrame([model_values], columns=MODEL_FEATURES)
        prediction = str(model.predict(sample)[0])
        if prediction not in CLASSES:
            raise ValueError(f"Unexpected model class: {prediction}")
    except Exception:
        app.logger.exception("AquaCheck model prediction failed")
        return jsonify({"error": "The model could not classify these measurements."}), 500

    return jsonify({
        "prediction": prediction,
        "measurements": values,
        "engineered_features": {
            "Estimated_DO_Solubility": estimated_solubility,
            "Estimated_DO_Saturation": estimated_saturation,
        },
        "input_feature_order": FEATURES,
        "feature_order": MODEL_FEATURES,
        "disclaimer": "Experimental Mexico research output only; independent validation is pending. Not an official agency classification or safety certification.",
    })


if __name__ == "__main__":
    app.run(debug=True)
