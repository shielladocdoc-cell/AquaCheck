from pathlib import Path
import csv
import json
import logging
import math
import sys
from numbers import Integral

from flask import Flask, jsonify, render_template, request


app = Flask(__name__)
app.logger.setLevel(logging.INFO)

MODEL_DIR = Path(__file__).resolve().parent / "models"
RF_MODEL_PATH = MODEL_DIR / "random_forest.joblib"
NN_MODEL_PATH = MODEL_DIR / "fine_tuned_nn.keras"
SCALER_PATH = MODEL_DIR / "scaler.joblib"
LABEL_ENCODER_PATH = MODEL_DIR / "label_encoder.joblib"
MODEL_METADATA_PATH = MODEL_DIR / "metadata.json"
MODEL_COMPARISON_PATH = MODEL_DIR / "model_comparison.csv"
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
CONFIDENCE_WARNING_THRESHOLD = 60.0
EXPORTED_KERAS_VERSION = "3.13.2"
EXPORTED_SKLEARN_VERSION = "1.6.1"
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


def load_metadata():
    """Read the exported evaluation and model configuration as JSON."""
    try:
        with MODEL_METADATA_PATH.open("r", encoding="utf-8-sig") as metadata_file:
            metadata = json.load(metadata_file)
        if not isinstance(metadata, dict):
            raise ValueError("Expected a metadata JSON object.")
        return metadata
    except (OSError, ValueError):
        app.logger.exception("Could not read AquaCheck metadata from %s", MODEL_METADATA_PATH)
        return {}


model_metadata = load_metadata()


class SoftVotingEnsemble:
    """Combine RF and NN probabilities in the metadata's Good/Moderate/Poor order."""

    def __init__(self, random_forest, neural_network, scaler, label_encoder, metadata):
        import numpy as np

        self.random_forest = random_forest
        self.neural_network = neural_network
        self.scaler = scaler
        self.label_encoder = label_encoder
        self.metadata = metadata
        self.classes_ = list(metadata["classes"])
        self.rf_weight = float(metadata["rf_weight"])
        self.nn_weight = float(metadata["nn_weight"])
        if not math.isclose(self.rf_weight + self.nn_weight, 1.0, rel_tol=0, abs_tol=1e-9):
            raise ValueError("Soft-voting weights must sum to 1.")
        if not np.allclose([self.rf_weight, self.nn_weight], [0.5, 0.5], rtol=0, atol=1e-9):
            raise ValueError("This application expects the exported 50/50 soft-voting configuration.")

    @staticmethod
    def _class_name(value, label_encoder):
        if isinstance(value, Integral):
            try:
                return str(label_encoder.inverse_transform([int(value)])[0])
            except (ValueError, TypeError, IndexError):
                pass
        return str(value)

    def _feature_frame(self, features):
        import pandas as pd

        if isinstance(features, pd.DataFrame):
            frame = features.loc[:, MODEL_FEATURES]
        else:
            frame = pd.DataFrame(features, columns=MODEL_FEATURES)
        if list(frame.columns) != MODEL_FEATURES or frame.shape[1] != len(MODEL_FEATURES):
            raise ValueError("The ensemble requires the seven input and two engineered features in saved order.")
        return frame

    def predict_proba(self, features):
        import numpy as np

        frame = self._feature_frame(features)
        class_to_index = {name: index for index, name in enumerate(self.classes_)}
        rf_raw = np.asarray(self.random_forest.predict_proba(frame), dtype=float)
        if rf_raw.shape != (len(frame), len(self.random_forest.classes_)):
            raise ValueError(f"Random Forest probability shape {rf_raw.shape} is invalid.")
        if not np.isfinite(rf_raw).all() or (rf_raw < 0).any() or not np.allclose(rf_raw.sum(axis=1), 1.0, atol=1e-5):
            raise ValueError("Random Forest returned invalid class probabilities.")
        rf_aligned = np.zeros((len(frame), len(self.classes_)), dtype=float)
        for source_index, label in enumerate(self.random_forest.classes_):
            name = self._class_name(label, self.label_encoder)
            if name not in class_to_index:
                raise ValueError(f"Random Forest contains unexpected class {name!r}.")
            rf_aligned[:, class_to_index[name]] = rf_raw[:, source_index]

        # Scale only the neural-network branch; the Random Forest sees original feature values.
        nn_inputs = self.scaler.transform(frame.to_numpy(dtype=float))
        nn_raw = np.asarray(self.neural_network.predict(nn_inputs, verbose=0), dtype=float)
        if nn_raw.ndim != 2 or nn_raw.shape != (len(frame), len(self.classes_)):
            raise ValueError(f"Neural network probability shape {nn_raw.shape} is invalid.")
        if not np.isfinite(nn_raw).all() or (nn_raw < 0).any() or not np.allclose(nn_raw.sum(axis=1), 1.0, atol=1e-5):
            raise ValueError("Neural network returned invalid class probabilities.")
        encoder_classes = [str(value) for value in self.label_encoder.classes_]
        if set(encoder_classes) != set(self.classes_):
            raise ValueError("Label encoder classes do not match metadata classes.")
        nn_aligned = np.zeros_like(nn_raw)
        for source_index, name in enumerate(encoder_classes):
            nn_aligned[:, class_to_index[name]] = nn_raw[:, source_index]

        combined = self.rf_weight * rf_aligned + self.nn_weight * nn_aligned
        if not np.isfinite(combined).all() or (combined < 0).any():
            raise ValueError("An ensemble member returned invalid class probabilities.")
        totals = combined.sum(axis=1, keepdims=True)
        if (totals <= 0).any():
            raise ValueError("Combined class probabilities have a non-positive total.")
        return combined / totals

    def predict(self, features):
        import numpy as np

        probabilities = self.predict_proba(features)
        return np.asarray(self.classes_, dtype=object)[probabilities.argmax(axis=1)]


def load_model():
    """Load and validate all exported artifacts for the hybrid model."""
    try:
        import joblib
        import keras
        import sklearn
        from sklearn.ensemble import RandomForestClassifier

        if sys.version_info < (3, 11):
            raise RuntimeError("The exported Keras 3.13.2 model requires Python 3.11 or newer.")
        if str(keras.__version__) != EXPORTED_KERAS_VERSION:
            raise RuntimeError(
                f"Keras artifact was saved with {EXPORTED_KERAS_VERSION}; runtime has {keras.__version__}."
            )
        if str(sklearn.__version__) != EXPORTED_SKLEARN_VERSION:
            raise RuntimeError(
                f"Random Forest runtime is pinned to scikit-learn {EXPORTED_SKLEARN_VERSION}; "
                f"runtime has {sklearn.__version__}."
            )
        metadata = model_metadata.copy()
        if metadata.get("features") != MODEL_FEATURES or metadata.get("classes") != CLASS_ORDER:
            raise ValueError("Metadata features/classes do not match AquaCheck's expected model schema.")
        if metadata.get("method") != "Soft Voting Ensemble":
            raise ValueError("The exported model metadata does not specify soft voting.")
        if int(metadata.get("mexico_records", -1)) != EXPECTED_OBSERVATION_COUNT:
            raise ValueError("Metadata does not match the expected Mexico dataset size.")
        if int(metadata.get("training_records", -1)) + int(metadata.get("testing_records", -1)) != EXPECTED_OBSERVATION_COUNT:
            raise ValueError("Mexico training and testing counts do not sum to the original dataset size.")

        matrix = metadata.get("confusion_matrix")
        matrix_labels = metadata.get("confusion_matrix_labels")
        if matrix_labels != CLASS_ORDER or not isinstance(matrix, list) or len(matrix) != len(CLASS_ORDER):
            raise ValueError("Evaluation confusion matrix labels or dimensions are invalid.")
        if any(not isinstance(row, list) or len(row) != len(CLASS_ORDER) for row in matrix):
            raise ValueError("Evaluation confusion matrix must be a 3 by 3 matrix.")
        if any(isinstance(value, bool) or int(value) != value or value < 0 for row in matrix for value in row):
            raise ValueError("Evaluation confusion matrix entries must be non-negative integer counts.")
        if sum(sum(row) for row in matrix) != int(metadata["testing_records"]):
            raise ValueError("Confusion matrix counts do not match the Mexico testing split.")
        metrics = metadata.get("metrics", {})
        total_test = sum(sum(row) for row in matrix)
        accuracy = sum(matrix[index][index] for index in range(len(CLASS_ORDER))) / total_test * 100
        poor_support = sum(matrix[2])
        poor_recall = matrix[2][2] / poor_support * 100
        if not math.isclose(accuracy, float(metrics["Accuracy (%)"]), abs_tol=0.01):
            raise ValueError("Reported accuracy does not match the supplied confusion matrix.")
        if not math.isclose(poor_recall, float(metrics["Poor Recall (%)"]), abs_tol=0.01):
            raise ValueError("Reported Poor recall does not match the supplied confusion matrix.")
        if matrix[2][0] != int(metrics["Poor to Good"]):
            raise ValueError("Reported Poor-to-Good count does not match the supplied confusion matrix.")
        macro_precision = 0.0
        macro_recall = 0.0
        macro_f1 = 0.0
        for class_index in range(len(CLASS_ORDER)):
            tp = matrix[class_index][class_index]
            predicted_count = sum(matrix[row_index][class_index] for row_index in range(len(CLASS_ORDER)))
            actual_count = sum(matrix[class_index])
            precision = tp / predicted_count if predicted_count else 0.0
            recall = tp / actual_count if actual_count else 0.0
            f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
            macro_precision += precision
            macro_recall += recall
            macro_f1 += f1
        macro_precision *= 100 / len(CLASS_ORDER)
        macro_recall *= 100 / len(CLASS_ORDER)
        macro_f1 *= 100 / len(CLASS_ORDER)
        for key, calculated in (("Precision (%)", macro_precision), ("Recall (%)", macro_recall), ("F1 Score (%)", macro_f1)):
            if not math.isclose(calculated, float(metrics[key]), abs_tol=0.02):
                raise ValueError(f"Reported {key} does not match the supplied confusion matrix.")

        random_forest = joblib.load(RF_MODEL_PATH)
        scaler = joblib.load(SCALER_PATH)
        label_encoder = joblib.load(LABEL_ENCODER_PATH)
        neural_network = keras.models.load_model(NN_MODEL_PATH, compile=False)
        if not isinstance(random_forest, RandomForestClassifier):
            raise TypeError("random_forest.joblib is not a RandomForestClassifier.")
        rf_feature_count = int(getattr(random_forest, "n_features_in_", -1))
        if rf_feature_count != len(MODEL_FEATURES):
            raise ValueError(f"Random Forest expects {rf_feature_count} features, not nine.")
        rf_features = list(getattr(random_forest, "feature_names_in_", []))
        if rf_features and rf_features != MODEL_FEATURES:
            raise ValueError("Random Forest feature names/order differ from metadata.")
        if int(getattr(scaler, "n_features_in_", -1)) != len(MODEL_FEATURES):
            raise ValueError("Neural-network scaler must be fitted for exactly nine features.")
        input_shape = getattr(neural_network, "input_shape", None)
        output_shape = getattr(neural_network, "output_shape", None)
        if not input_shape or int(input_shape[-1]) != len(MODEL_FEATURES):
            raise ValueError("Neural network must accept exactly nine features.")
        if not output_shape or int(output_shape[-1]) != len(CLASS_ORDER):
            raise ValueError("Neural network must output exactly three class probabilities.")
        if {str(label) for label in label_encoder.classes_} != set(CLASS_ORDER):
            raise ValueError("Label encoder classes differ from Good, Moderate, and Poor.")
        rf_classes = {SoftVotingEnsemble._class_name(label, label_encoder) for label in random_forest.classes_}
        if rf_classes != set(CLASS_ORDER):
            raise ValueError("Random Forest classes differ from Good, Moderate, and Poor.")
        metadata["runtime_versions"] = {
            "python": sys.version.split()[0],
            "scikit_learn": sklearn.__version__,
            "keras": keras.__version__,
        }
        ensemble = SoftVotingEnsemble(random_forest, neural_network, scaler, label_encoder, metadata)
        app.logger.info("Loaded AquaCheck 50/50 ensemble with Random Forest and neural network artifacts.")
        return ensemble
    except Exception:
        app.logger.exception("Could not load AquaCheck model artifacts from %s", MODEL_DIR)
        return None


def read_model_comparison():
    """Read the exported evaluation comparison without altering its reported values."""
    try:
        with MODEL_COMPARISON_PATH.open("r", encoding="utf-8-sig", newline="") as comparison_file:
            rows = list(csv.DictReader(comparison_file))
        return rows
    except (OSError, csv.Error):
        app.logger.exception("Could not read model comparison from %s", MODEL_COMPARISON_PATH)
        return []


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
model = load_model()


@app.route("/")
def home():
    """Show the AquaCheck dashboard."""
    return render_template("index.html")


def dataset_unavailable():
    return jsonify({"error": "The Mexico water-quality dataset is unavailable."}), 503


def accuracy_rating(accuracy_percent):
    if accuracy_percent >= 90:
        return "Very High"
    if accuracy_percent >= 80:
        return "High"
    if accuracy_percent >= 70:
        return "Moderate"
    if accuracy_percent >= 60:
        return "Low"
    return "Very Low"


@app.route("/api/dashboard", methods=["GET"])
def dashboard_data():
    """Return dataset statistics independently of whether the hybrid model loaded."""
    response = {
        "source": "Mexico water-quality research dataset",
        "total_observations": None,
        "available_record_counts": None,
        "averages": None,
        "date_range": {"start": None, "end": None},
        "class_counts": None,
        "confidence_warning_threshold_percent": CONFIDENCE_WARNING_THRESHOLD,
        "model_status": "available" if model is not None else "unavailable",
    }
    if dataset is not None:
        averages = {}
        for feature in FEATURES:
            mean_value = dataset[feature].mean()
            averages[feature] = float(mean_value) if math.isfinite(mean_value) else None

        raw_counts = dataset["Water_Quality_Class"].value_counts(dropna=False)
        valid_dates = dataset["_sample_date"].dropna()
        response.update({
            "total_observations": len(dataset),
            "available_record_counts": {feature: int(dataset[feature].count()) for feature in FEATURES},
            "averages": averages,
            "date_range": {
                "start": valid_dates.min().date().isoformat() if not valid_dates.empty else None,
                "end": valid_dates.max().date().isoformat() if not valid_dates.empty else None,
            },
            "class_counts": {label: int(raw_counts.get(label, 0)) for label in CLASS_ORDER},
        })
    if not model_metadata:
        response.update({
            "source_note": "Dataset statistics are calculated from the original Mexico CSV; model evaluation details are unavailable.",
            "dataset_split": None,
            "model_name": None,
            "model_performance": None,
            "accuracy_rating": None,
            "confusion_matrix": None,
            "performance_comparison": [],
        })
        return jsonify(response)

    source_records = int(model_metadata["source_records"])
    mexico_training = int(model_metadata["training_records"])
    mexico_testing = int(model_metadata["testing_records"])
    mexico_total = int(model_metadata["mexico_records"])
    raw_metrics = model_metadata["metrics"]
    performance = {
        "accuracy_percent": float(raw_metrics["Accuracy (%)"]),
        "macro_precision_percent": float(raw_metrics["Precision (%)"]),
        "macro_recall_percent": float(raw_metrics["Recall (%)"]),
        "macro_f1_percent": float(raw_metrics["F1 Score (%)"]),
        "poor_recall_percent": float(raw_metrics["Poor Recall (%)"]),
        "poor_to_good_count": int(raw_metrics["Poor to Good"]),
        "average_prediction_confidence_percent": float(raw_metrics["Average Confidence (%)"]),
        "log_loss": float(raw_metrics["Log Loss"]),
    }
    matrix = {
        "labels": model_metadata["confusion_matrix_labels"],
        "values": model_metadata["confusion_matrix"],
    }
    comparison = read_model_comparison()
    model_name = model_metadata["model_name"]
    hybrid_row = {"Model": model_name, **raw_metrics}
    for index, row in enumerate(comparison):
        if row.get("Model") == model_name:
            comparison[index] = hybrid_row
            break
    else:
        comparison.append(hybrid_row)

    response.update({
        "source_note": "India and Montenegro pretraining records are reported separately from the Mexico fine-tuning/testing split.",
        "dataset_split": {
            "total": mexico_total + source_records,
            "mexico_total": mexico_total,
            "training": mexico_training,
            "testing": mexico_testing,
            "international_pretraining": source_records,
            "source_countries": model_metadata["source_countries"],
        },
        "model_name": model_name,
        "model_performance": performance,
        "accuracy_rating": accuracy_rating(performance["accuracy_percent"]),
        "confusion_matrix": matrix,
        "performance_comparison": comparison,
    })
    return jsonify(response)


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
    """Validate seven water measurements and return class plus model probability confidence."""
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
        model_classes = [str(label) for label in model.classes_]
        if prediction not in model_classes:
            raise ValueError(f"Predicted class {prediction} is missing from model classes.")
        probabilities = model.predict_proba(sample)[0]
        confidence_percent = float(probabilities[model_classes.index(prediction)]) * 100.0
        if not math.isfinite(confidence_percent) or not 0.0 <= confidence_percent <= 100.0:
            raise ValueError("The model returned an invalid prediction confidence.")
    except Exception:
        app.logger.exception("AquaCheck model prediction failed")
        return jsonify({"error": "The model could not classify these measurements."}), 500

    return jsonify({
        "prediction": prediction,
        "confidence_percent": confidence_percent,
        "model_accuracy_percent": float(model_metadata["metrics"]["Accuracy (%)"]),
        "model_name": model_metadata["model_name"],
        "uncertainty_warning": confidence_percent < CONFIDENCE_WARNING_THRESHOLD,
        "confidence_warning_threshold_percent": CONFIDENCE_WARNING_THRESHOLD,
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
