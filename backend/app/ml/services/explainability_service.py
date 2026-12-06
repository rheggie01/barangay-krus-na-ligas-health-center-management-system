from __future__ import annotations

import math
import pandas as pd

from app.ml.preprocessing.disease_preprocessor import (
    NUMERIC_FEATURES,
    BINARY_SYMPTOM_FEATURES,
)


def explain_prediction(model, frame, disease_code):
    classes = [str(value) for value in model.classes_]

    if disease_code not in classes:
        raise ValueError("Unknown target disease.")

    class_index = classes.index(disease_code)

    original = float(
        model.predict_proba(frame)[0][class_index]
    )

    preprocessor = model.named_steps["preprocessor"]

    numeric_pipeline = (
        preprocessor.named_transformers_["numeric"]
    )

    medians = numeric_pipeline.named_steps[
        "imputer"
    ].statistics_

    references = dict(zip(NUMERIC_FEATURES, medians))

    row = frame.iloc[0]
    factors = []

    for feature in frame.columns:

        current = row[feature]

        if pd.isna(current):
            continue

        if feature in NUMERIC_FEATURES:
            reference = float(references[feature])

        elif feature == "sex":
            reference = "F" if current == "M" else "M"

        elif feature in BINARY_SYMPTOM_FEATURES:
            reference = 1 - int(current)

        else:
            continue

        if current == reference:
            continue

        modified = frame.copy(deep=True)

        if feature in NUMERIC_FEATURES:
            modified[feature] = modified[feature].astype(float)

        modified.loc[modified.index[0], feature] = reference

        alternative = float(
            model.predict_proba(modified)[0][class_index]
        )

        difference = original - alternative

        if not math.isfinite(difference):
            continue

        if abs(difference) < 0.000001:
            continue

        factors.append({
            "feature": feature,
            "label": feature.replace("_", " ").title(),
            "current_value": str(current),
            "reference_value": str(reference),
            "score_difference": round(difference, 6),
            "percentage_point_change": round(
                difference * 100, 4
            ),
            "direction": (
                "SUPPORTS_MODEL_OUTPUT"
                if difference > 0
                else "REDUCES_MODEL_OUTPUT"
            ),
        })

    factors.sort(
        key=lambda item: abs(item["score_difference"]),
        reverse=True
    )

    return {
        "method": "LOCAL_FEATURE_SENSITIVITY",
        "target_disease": disease_code,
        "original_model_score": round(original, 6),
        "factors": factors,
        "notice": (
            "Simulated-data model sensitivity analysis only. "
            "Changes are relative to selected reference values. "
            "These are not causal effects, clinical risk factors, "
            "or validated diagnostic probabilities."
        )
    }
