"""Reproduce the final KNL development refit recovered from local history.

This is NOT a reconstruction of the original rolling fitting algorithm.
It audits saved rolling predictions and refits final models on all 152 weeks.
No database connection, production promotion, or clinical validation.
"""
import argparse
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import tempfile
import math

import joblib
import numpy as np
import pandas as pd
import statsmodels
from statsmodels.tsa.statespace.sarimax import SARIMAX

EXPECTED_SHA = "40d6126b30249aa491d3c000dca5d73611126ad5dc209002f07af8b3bbc51405"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit_saved(df, metadata, metrics, predictions, targets, selected):
    require(metadata["evaluation_type"] == "ROLLING_ONE_WEEK_AHEAD_DEVELOPMENT",
            "Unexpected evaluation type")
    require(metadata["model_selection"] == "Lowest validation MAE, then RMSE",
            "Unexpected selection criterion")
    require([metadata[k] for k in ("training_weeks", "validation_weeks", "testing_weeks")] == [106,23,23],
            "Unexpected split")
    require(metadata["weather_lag_weeks"] == 1, "Unexpected weather lag")
    require(metadata["record_provenance"] == "UNVERIFIED" and
            metadata["reporting_completeness_verified"] is False and
            metadata["clinical_validation"] is False, "Unexpected provenance flags")
    require(df["week_start"].iloc[0].date().isoformat() == "2023-11-13" and
            df["week_start"].iloc[-1].date().isoformat() == "2026-10-05",
            "Unexpected history dates")
    counts = df[list(targets)].to_numpy(dtype=float)
    require((counts >= 0).all() and (counts == np.floor(counts)).all(), "Invalid case counts")
    current = ["avg_temperature","total_precipitation","avg_humidity"]
    lagged = ["temperature_lag1","precipitation_lag1","humidity_lag1"]
    require(np.allclose(df[lagged].iloc[1:].to_numpy(dtype=float),
                        df[current].iloc[:-1].to_numpy(dtype=float),
                        rtol=0, atol=0.00011),
            "Lagged weather does not match preceding week within rounding tolerance")
    print("WEATHER LAG: 151 internal week transitions verified")
    methods = {"NAIVE","SEASONAL_NAIVE","ARIMA","SARIMA","SARIMAX"}
    splits = {"VALIDATION": (106,129), "TEST": (129,152)}
    keys = ["disease_code","model","split"]
    require(not metrics.duplicated(keys).any(), "Duplicate metric groups")
    require(set(map(tuple, metrics[keys].to_numpy())) ==
            {(d,m,sp) for d in targets for m in methods for sp in splits},
            "Unexpected metric groups")
    require(set(map(tuple, predictions[keys].to_numpy())) ==
            set(map(tuple, metrics[keys].to_numpy())), "Unexpected prediction groups")
    results = []
    for code in targets:
        y = df[code].to_numpy(dtype=float)
        by_split = {}
        for split,(lo,hi) in splits.items():
            group = []
            for model in sorted(methods):
                mask = lambda f: ((f["disease_code"] == code) & (f["model"] == model) &
                                  (f["split"] == split))
                m = metrics.loc[mask(metrics)].iloc[0]
                p = predictions.loc[mask(predictions)].sort_values("week_start")
                require(len(p) == int(m["weeks"]) == 23, "Wrong number of predictions")
                require(list(pd.to_datetime(p["week_start"], errors="raise")) ==
                        list(df["week_start"].iloc[lo:hi]), f"Date mismatch {code}/{model}/{split}")
                a = p["actual"].to_numpy(dtype=float)
                b = p["predicted"].to_numpy(dtype=float)
                require(np.isfinite(b).all() and np.array_equal(a,y[lo:hi]), "Invalid predictions or actuals")
                error = a-b
                mae, rmse = float(np.abs(error).mean()), float(np.sqrt(np.square(error).mean()))
                require(math.isclose(mae,float(m["MAE"]),abs_tol=1e-6,rel_tol=0) and
                        math.isclose(rmse,float(m["RMSE"]),abs_tol=1e-6,rel_tol=0),
                        f"Metric mismatch {code}/{model}/{split}")
                if model in {"NAIVE","SEASONAL_NAIVE"}:
                    lag = 1 if model == "NAIVE" else 52
                    require(np.allclose(b,y[lo-lag:hi-lag],atol=1e-6,rtol=0),
                            f"Baseline prediction mismatch {code}/{model}/{split}")
                group.append((mae,rmse,model))
                results.append({"disease":code,"split":split,"model":model,"MAE":mae,"RMSE":rmse})
            by_split[split] = group
        best = min(by_split["VALIDATION"])
        choice = selected[code]
        require(best[2] == choice["selected_model"], f"Selection mismatch {code}")
        for split,prefix in (("VALIDATION","validation"),("TEST","test")):
            mae,rmse,_ = next(row for row in by_split[split] if row[2]==best[2])
            require(math.isclose(mae,choice[prefix+"_MAE"],abs_tol=1e-6,rel_tol=0) and
                    math.isclose(rmse,choice[prefix+"_RMSE"],abs_tol=1e-6,rel_tol=0),
                    f"Selected metric mismatch {code}/{split}")
    print("SAVED ROLLING METRICS: 40/40 groups matched (920 predictions)")
    print("BASELINE PREDICTIONS: 16/16 groups matched")
    print("MODEL SELECTION: 4/4 matched")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    reference = args.reference.resolve(strict=True)
    root = args.output_root.resolve(strict=True)
    # Refuse repository or source locations. Only the dedicated local backup tree is permitted.
    backup = Path("D:/HealthPredict_Backups").resolve(strict=True)
    require(root.is_dir() and (root == backup or backup in root.parents),
            "Output root must be inside D:/HealthPredict_Backups")
    require(source.is_dir() and source != root and source not in root.parents and
            reference.parent != root and reference.parent not in root.parents,
            "Output root must be separate from research inputs and active artifacts")
    input_paths = [source / n for n in (
        "Prepared_Weekly_Dataset.csv","Evaluation_Metadata.json",
        "Forecast_Model_Metrics.csv","Forecast_Predictions.csv")]
    input_paths += [reference] + sorted(reference.parent.glob("*.joblib"))
    before = {p:sha(p) for p in input_paths}
    require(before[input_paths[0]] == EXPECTED_SHA, "Original dataset checksum mismatch")
    original = json.loads(reference.read_text(encoding="utf-8-sig"))
    require(original["dataset_sha256"] == EXPECTED_SHA, "Reference dataset mismatch")
    require(original["record_provenance"] == "UNVERIFIED" and
            original["reporting_completeness_verified"] is False,
            "Unexpected reference provenance")
    print("DATASET SHA256: MATCH")
    destination = Path(tempfile.mkdtemp(prefix="KNL_Refit_", dir=root))
    print("ISOLATED OUTPUT:", destination)
    targets = {
        "DENGUE": "Dengue",
        "ARI": "Acute Respiratory Infection (ARI)",
        "ILI": "Influenza-like Illness (ILI)",
        "DIARRHEA_GASTROENTERITIS":
            "Diarrhea / Gastroenteritis"
    }

    lagged = [
        "temperature_lag1",
        "precipitation_lag1",
        "humidity_lag1"
    ]

    weather_columns = [
        "avg_temperature",
        "total_precipitation",
        "avg_humidity"
    ]

    dataset_file = (
        source / "Prepared_Weekly_Dataset.csv"
    )

    df = pd.read_csv(dataset_file)

    df["week_start"] = pd.to_datetime(
        df["week_start"],
        errors="raise"
    )

    df = df.sort_values(
        "week_start"
    ).reset_index(drop=True)

    assert len(df) == 152

    assert df["week_start"].diff().dropna().eq(
        pd.Timedelta(days=7)
    ).all()

    assert np.isfinite(
        df[list(targets) + lagged + weather_columns]
        .to_numpy(dtype=float)
    ).all()

    metadata = json.loads(
        (source / "Evaluation_Metadata.json")
        .read_text(encoding="utf-8-sig")
    )

    metrics = pd.read_csv(
        source / "Forecast_Model_Metrics.csv"
    )

    predictions = pd.read_csv(
        source / "Forecast_Predictions.csv"
    )

    assert len(metrics) == 40
    assert len(predictions) == 920

    selected = {
        item["disease_code"]: item
        for item in metadata["selected_models"]
    }

    assert set(selected) == set(targets)
    audit = audit_saved(df, metadata, metrics, predictions, targets, selected)
    require(set(original["diseases"]) == set(targets), "Unexpected reference diseases")
    for code in targets:
        ref = original["diseases"][code]
        require(ref["model_family"] == selected[code]["selected_model"] and
                ref["configuration"] == metadata["configurations"][selected[code]["selected_model"]],
                f"Reference configuration mismatch {code}")
        require(ref["evaluation"] == selected[code], f"Reference evaluation mismatch {code}")
        require(ref["forecast"]["week_start"] == "2026-10-12", "Unexpected reference forecast date")


    x = df[lagged].to_numpy(
        dtype=float
    )

    last_week = df["week_start"].iloc[-1]

    next_week = (
        last_week + pd.Timedelta(days=7)
    )

    report = {
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "dataset_sha256": hashlib.sha256(
            dataset_file.read_bytes()
        ).hexdigest(),

        "data_source":
            "SYSTEM_RECORDS_AND_ECMWF_ERA5",

        "record_provenance": "UNVERIFIED",

        "reporting_completeness_verified": False,

        "development_status":
            "DEVELOPMENT_TESTING_ONLY",

        "training_rows": len(df),

        "evaluation_training_weeks": 106,

        "evaluation_validation_weeks": 23,

        "evaluation_testing_weeks": 23,

        "forecast_horizon_weeks": 1,

        "history_start":
            df["week_start"].iloc[0]
            .date().isoformat(),

        "history_end":
            last_week.date().isoformat(),

        "forecast_week":
            next_week.date().isoformat(),

        "diseases": {}
    }

    for code, name in targets.items():

        choice = selected[code]

        assert choice["test_status"] == "PASSED"

        family = choice["selected_model"]

        assert family in {
            "ARIMA", "SARIMA", "SARIMAX"
        }

        configuration = metadata[
            "configurations"
        ][family]

        use_weather = family == "SARIMAX"

        y = df[code].to_numpy(
            dtype=float
        )

        mean = None
        std = None
        exog = None
        future_exog = None

        if use_weather:

            mean = x.mean(axis=0)
            std = x.std(axis=0)

            std = np.where(
                std == 0,
                1,
                std
            )

            exog = (x - mean) / std

            previous_weather = (
                df[weather_columns]
                .iloc[-1]
                .to_numpy(dtype=float)
                .reshape(1, -1)
            )

            future_exog = (
                previous_weather - mean
            ) / std

        print()
        print(
            "Refitting:",
            code,
            family,
            flush=True
        )

        model = SARIMAX(
            y,

            exog=exog,

            order=tuple(
                configuration["order"]
            ),

            seasonal_order=tuple(
                configuration["seasonal_order"]
            ),

            trend=configuration["trend"],

            enforce_stationarity=True,

            enforce_invertibility=True
        )

        fitted = model.fit(
            disp=False,
            maxiter=250
        )

        if not fitted.mle_retvals.get(
            "converged", False
        ):

            raise RuntimeError(
                f"Final refit failed: {code}"
            )

        assert np.isfinite(
            fitted.params
        ).all()

        forecast = fitted.get_forecast(
            steps=1,
            exog=future_exog
        )

        raw_prediction = float(
            np.asarray(
                forecast.predicted_mean
            )[0]
        )

        interval = np.asarray(
            forecast.conf_int(alpha=0.05)
        )[0]

        assert np.isfinite(
            [raw_prediction, *interval]
        ).all()

        predicted = max(
            0.0,
            raw_prediction
        )

        lower = max(
            0.0,
            float(interval[0])
        )

        upper = max(
            predicted,
            float(interval[1])
        )

        require(0 <= lower <= predicted <= upper, f"Invalid interval {code}")
        print("FINAL CONVERGENCE: PASS", flush=True)

        artifact_name = (
            code.lower() + ".joblib"
        )

        joblib.dump(
            {
                "model": fitted,
                "model_family": family,
                "disease_code": code,
                "configuration": configuration,
                "weather_mean": mean,
                "weather_std": std,
                "weather_columns": lagged,
                "history_end":
                    last_week.date().isoformat(),
                "dataset_sha256":
                    report["dataset_sha256"]
            },

            destination / artifact_name
        )

        model_metrics = metrics[
            metrics["disease_code"] == code
        ].to_dict(orient="records")

        selected_test = predictions[
            (predictions["disease_code"] == code)
            &
            (predictions["model"] == family)
            &
            (predictions["split"] == "TEST")
        ].sort_values("week_start")

        assert len(selected_test) == 23

        assert abs(
            np.mean(
                np.abs(
                    selected_test["actual"]
                    - selected_test["predicted"]
                )
            ) - choice["test_MAE"]
        ) < 0.000001

        report["diseases"][code] = {

            "disease_code": code,

            "disease_name": name,

            "model_family": family,

            "configuration": configuration,

            "uses_weather": use_weather,

            "weather_lag_weeks":
                1 if use_weather else None,

            "artifact": artifact_name,

            "evaluation": choice,

            "model_comparison": model_metrics,

            "historical_points": [
                {
                    "week_start":
                        row["week_start"]
                        .date().isoformat(),

                    "case_count":
                        int(row[code])
                }

                for _, row in df.iterrows()
            ],

            "test_predictions":
                selected_test[
                    [
                        "week_start",
                        "actual",
                        "predicted"
                    ]
                ].to_dict(orient="records"),

            "forecast": {
                "week_start":
                    next_week.date().isoformat(),

                "predicted_cases":
                    round(predicted, 3),

                "lower_95":
                    round(lower, 3),

                "upper_95":
                    round(upper, 3),

                "weather_inputs": (
                    {
                        column: float(
                            df[column].iloc[-1]
                        )
                        for column in weather_columns
                    }
                    if use_weather else None
                )
            }
        }

        print("Model:", family)
        print("Forecast week:", next_week.date())
        print("Predicted cases:", round(predicted, 3))
        print("95% model interval:", lower, upper)
        print("Artifact saved:", artifact_name)

    report_file = (
        destination / "knl_forecast_report.json"
    )

    temporary = (
        destination / "knl_forecast_report.tmp"
    )

    temporary.write_text(
        json.dumps(
            report,
            indent=2,
            allow_nan=False
        ),
        encoding="utf-8"
    )

    temporary.replace(report_file)


    comparisons = []
    for code, result in report["diseases"].items():
        old = original["diseases"][code]["forecast"]
        new = result["forecast"]
        deltas = {k: abs(float(new[k])-float(old[k])) for k in
                  ("predicted_cases","lower_95","upper_95")}
        matched = all(v <= 0.010000001 for v in deltas.values())
        comparisons.append({"disease":code,"model":result["model_family"],
                            "converged":True,"reference":old,"reproduced":new,
                            "absolute_differences":deltas,"within_0_01":matched})
        print(f"{code}: forecast/interval {'MATCH' if matched else 'REVIEW'}; "
              f"max absolute difference={max(deltas.values()):.6f}")
    unchanged = all(sha(p) == h for p,h in before.items())
    matched = all(c["within_0_01"] for c in comparisons)
    evidence = {"development_only":True,"clinical_validation":False,
                "record_provenance":"UNVERIFIED","reporting_completeness_verified":False,
                "rolling_fitting_reproduced":False,"saved_metrics_verified":audit,
                "final_refit_comparison":comparisons,"forecast_tolerance_cases":0.01,
                "statsmodels_version":statsmodels.__version__,
                "input_hashes_unchanged":unchanged,"input_hashes":{p.name:h for p,h in before.items()}}
    (destination/"refit_verification.json").write_text(
        json.dumps(evidence,indent=2,allow_nan=False),encoding="utf-8")
    print("ORIGINAL INPUTS AND REFERENCE ARTIFACTS:", "UNCHANGED" if unchanged else "REVIEW")
    print("ROLLING MODEL FITTING: NOT REPRODUCED")
    print("DATABASE: NOT ACCESSED")
    print("EVIDENCE:", destination/"refit_verification.json")
    print("FINAL REFIT:", "PASS" if matched and unchanged else "REVIEW")
    return 0 if matched and unchanged else 2


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without Python -O: validation assertions are required.")
    raise SystemExit(main())
