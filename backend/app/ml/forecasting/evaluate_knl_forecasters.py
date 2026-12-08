"""Reconstructed KNL rolling one-week evaluation, not recovered original code.

Read-only inputs; no DB or artifact promotion. Fit once per split, extend
state after each observation, and compare against saved historical predictions.
"""
import argparse
import hashlib
import json
import tempfile
from pathlib import Path
import warnings
import sys
import numpy as np
import pandas as pd
import statsmodels
from statsmodels.tsa.statespace.sarimax import SARIMAX

SHA = "40d6126b30249aa491d3c000dca5d73611126ad5dc209002f07af8b3bbc51405"
TARGETS = ["DENGUE", "ARI", "ILI", "DIARRHEA_GASTROENTERITIS"]
METHODS = ["NAIVE", "SEASONAL_NAIVE", "ARIMA", "SARIMA", "SARIMAX"]
SPLITS = {"VALIDATION": (106, 129), "TEST": (129, 152)}
LAGS = ["temperature_lag1", "precipitation_lag1", "humidity_lag1"]
WEATHER = ["avg_temperature", "total_precipitation", "avg_humidity"]
KEYS = ["disease_code", "model", "split", "week_start"]
CONFIGS = {
    "ARIMA": {"order":[1,1,1], "seasonal_order":[0,0,0,0], "trend":"n"},
    "SARIMA": {"order":[1,0,0], "seasonal_order":[1,0,0,52], "trend":"c"},
    "SARIMAX":{"order":[1,0,0], "seasonal_order":[1,0,0,52], "trend":"c"},
}

def check(ok, msg):
    if not ok:
        raise ValueError(msg)

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def errors(a,b):
    e=np.asarray(a)-np.asarray(b)
    return float(np.abs(e).mean()), float(np.sqrt(np.square(e).mean()))

def rolling(y, x, family, lo, hi, maxiter=250):
    if family in ("NAIVE", "SEASONAL_NAIVE"):
        lag = 1 if family == "NAIVE" else 52
        return y[lo-lag:hi-lag].copy(), None, []
    cfg=CONFIGS[family]
    exog=None
    if family=="SARIMAX":
        # Scaling is estimated from the prefix only, then frozen.
        mu=x[:lo].mean(axis=0)
        sd=x[:lo].std(axis=0)
        exog=(x-mu)/np.where(sd==0,1,sd)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        fitted=SARIMAX(
            y[:lo], exog=None if exog is None else exog[:lo],
            order=tuple(cfg["order"]), seasonal_order=tuple(cfg["seasonal_order"]),
            trend=cfg["trend"], enforce_stationarity=True,
            enforce_invertibility=True,
        ).fit(disp=False,maxiter=maxiter)
        converged=bool(fitted.mle_retvals.get("converged",False))
        check(np.isfinite(fitted.params).all(), "Nonfinite fitted parameters")
        forecasts=[]
        for t in range(lo,hi):
            next_x=None if exog is None else exog[t:t+1]
            pred=float(np.asarray(fitted.get_forecast(steps=1,exog=next_x).predicted_mean)[0])
            check(np.isfinite(pred), "Nonfinite forecast")
            forecasts.append(max(0.0,pred))
            # Reveal target actual only AFTER predicting; no parameter refit.
            if t+1<hi:
                fitted=fitted.extend(y[t:t+1],exog=next_x)
    return np.asarray(forecasts), converged, sorted({str(w.message) for w in caught})

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source",type=Path,required=True)
    ap.add_argument("--output-root",type=Path,required=True)
    args=ap.parse_args()
    source=args.source.resolve(strict=True)
    root=args.output_root.resolve(strict=True)
    backup=Path("D:/HealthPredict_Backups").resolve(strict=True)
    check(root.is_dir() and (root==backup or backup in root.parents),
          "Output root must be inside D:/HealthPredict_Backups")
    check(source!=root and source not in root.parents,"Output must be outside source")
    paths=[source/n for n in ("Prepared_Weekly_Dataset.csv","Evaluation_Metadata.json",
                              "Forecast_Model_Metrics.csv","Forecast_Predictions.csv")]
    before={str(p):sha(p) for p in paths}
    check(before[str(paths[0])]==SHA,"Dataset checksum mismatch")
    df=pd.read_csv(paths[0]).sort_values("week_start").reset_index(drop=True)
    dates=pd.to_datetime(df.week_start,errors="raise")
    check(len(df)==152 and dates.equals(pd.Series(pd.date_range("2023-11-13",periods=152,freq="7D"),name="week_start")),
          "Unexpected weekly sequence")
    ymat=df[TARGETS].to_numpy(float)
    x=df[LAGS].to_numpy(float)
    weather=df[WEATHER].to_numpy(float)
    check(np.isfinite(ymat).all() and (ymat>=0).all() and (ymat==np.floor(ymat)).all(),
          "Invalid disease counts")
    check(np.isfinite(x).all() and np.isfinite(weather).all() and
          np.allclose(x[1:],weather[:-1],atol=0.00011,rtol=0),"Invalid weather lag")
    meta=json.loads(paths[1].read_text(encoding="utf-8-sig"))
    check(meta["configurations"]==CONFIGS and
          [meta[k] for k in ("training_weeks","validation_weeks","testing_weeks")]==[106,23,23] and
          meta["weather_lag_weeks"]==1 and
          meta["model_selection"]=="Lowest validation MAE, then RMSE" and
          meta["evaluation_type"]=="ROLLING_ONE_WEEK_AHEAD_DEVELOPMENT",
          "Metadata configuration mismatch")
    check(meta["record_provenance"]=="UNVERIFIED" and
          meta["reporting_completeness_verified"] is False and meta["clinical_validation"] is False,
          "Unexpected provenance flags")
    saved=pd.read_csv(paths[3])
    metrics=pd.read_csv(paths[2])
    expected={(d,m,s) for d in TARGETS for m in METHODS for s in SPLITS}
    groupkeys=KEYS[:3]
    check(len(saved)==920 and not saved.duplicated(KEYS).any() and
          set(map(tuple,saved[groupkeys].to_numpy()))==expected,"Unexpected saved prediction keys")
    check(len(metrics)==40 and not metrics.duplicated(groupkeys).any() and
          set(map(tuple,metrics[groupkeys].to_numpy()))==expected,"Unexpected metric keys")
    selected={r["disease_code"]:r["selected_model"] for r in meta["selected_models"]}
    check(set(selected)==set(TARGETS),"Unexpected selected models")
    # Validate reference observations and metrics before running any fitting.
    for d,m,s in sorted(expected):
        lo,hi=SPLITS[s]
        g=saved[(saved.disease_code==d)&(saved.model==m)&(saved.split==s)].sort_values("week_start")
        r=metrics[(metrics.disease_code==d)&(metrics.model==m)&(metrics.split==s)].iloc[0]
        a=g.actual.to_numpy(float); b=g.predicted.to_numpy(float)
        check(len(g)==23 and list(pd.to_datetime(g.week_start))==list(dates.iloc[lo:hi]) and
              np.array_equal(a,df[d].to_numpy(float)[lo:hi]) and np.isfinite(b).all(),
              f"Invalid saved group {d}/{m}/{s}")
        check(np.allclose(errors(a,b),[float(r.MAE),float(r.RMSE)],atol=1e-6,rtol=0),
              f"Saved metric mismatch {d}/{m}/{s}")
    dest=Path(tempfile.mkdtemp(prefix="KNL_Rolling_",dir=root))
    print("DATASET SHA256: MATCH",flush=True)
    print("ISOLATED OUTPUT:",dest,flush=True)
    print("VERSIONS:",sys.version.split()[0],np.__version__,pd.__version__,statsmodels.__version__,flush=True)
    rows=[]; groups=[]; failures=[]
    for d in TARGETS:
        y=df[d].to_numpy(float)
        for split,(lo,hi) in SPLITS.items():
            for family in METHODS:
                print(f"Evaluating {d} {split} {family}",flush=True)
                try:
                    preds,converged,notes=rolling(y,x,family,lo,hi)
                    g=saved[(saved.disease_code==d)&(saved.model==family)&(saved.split==split)].sort_values("week_start")
                    old=g.predicted.to_numpy(float); a=y[lo:hi]
                    diffs=np.abs(preds-old)
                    mae,rmse=errors(a,preds)
                    old_mae,old_rmse=errors(a,old)
                    tol=1e-6 if family in ("NAIVE","SEASONAL_NAIVE") else 0.01
                    matched=bool((diffs<=tol).all())
                    metric_match=bool(abs(mae-old_mae)<=tol and abs(rmse-old_rmse)<=tol)
                    groups.append(dict(disease_code=d,model=family,split=split,weeks=23,
                      MAE=mae,RMSE=rmse,saved_MAE=old_mae,saved_RMSE=old_rmse,
                      max_abs_difference=float(diffs.max()),matched_predictions=int((diffs<=tol).sum()),
                      tolerance=tol,prediction_match=matched,metric_match=metric_match,
                      converged=converged,warnings=notes))
                    for j,t in enumerate(range(lo,hi)):
                        rows.append(dict(disease_code=d,model=family,split=split,
                          week_start=dates.iloc[t].date().isoformat(),actual=float(a[j]),
                          predicted=float(preds[j]),saved_predicted=float(old[j]),
                          absolute_difference=float(diffs[j])))
                    print(f"  {'MATCH' if matched and metric_match else 'REVIEW'} | "
                          f"MAE={mae:.6f} RMSE={rmse:.6f} max_diff={diffs.max():.6f} "
                          f"converged={converged}",flush=True)
                except Exception as e:
                    failures.append(dict(disease_code=d,model=family,split=split,error=str(e)))
                    print("  FAILED:",type(e).__name__,str(e),flush=True)
    selections={}
    for d in TARGETS:
        choices=[g for g in groups if g["disease_code"]==d and g["split"]=="VALIDATION"]
        if len(choices)==5 and all(g["converged"] is not False for g in choices):
            best=min(choices,key=lambda g:(g["MAE"],g["RMSE"],g["model"]))["model"]
        else:
            best=None
        selections[d]={"reconstructed":best,"saved":selected[d],"match":best==selected[d]}
    unchanged=all(sha(Path(k))==v for k,v in before.items())
    matches=sum(g["prediction_match"] and g["metric_match"] for g in groups)
    baseline=sum(g["prediction_match"] and g["metric_match"] for g in groups
                 if g["model"] in ("NAIVE","SEASONAL_NAIVE"))
    convergence=sum(g["converged"] is True for g in groups)
    selection_count=sum(s["match"] for s in selections.values())
    passed=(matches==40 and baseline==16 and convergence==24 and len(rows)==920 and
            selection_count==4 and not failures and unchanged)
    pd.DataFrame(rows).to_csv(dest/"Reconstructed_Rolling_Predictions.csv",index=False)
    pd.DataFrame(groups).to_csv(dest/"Reconstructed_Rolling_Metrics.csv",index=False)
    report=dict(status="PASS" if passed else "REVIEW",implementation="RECONSTRUCTED_NOT_ORIGINAL",
      algorithm="Fit once per split, extend state after each actual, clip predictions at zero",
      maxiter=250,stationarity_enforced=True,invertibility_enforced=True,
      source_sha256=before,versions=dict(python=sys.version,numpy=np.__version__,
      pandas=pd.__version__,statsmodels=statsmodels.__version__),groups=groups,failures=failures,
      selections=selections,inputs_unchanged=unchanged,groups_matched=matches,
      baseline_groups_matched=baseline,converged_fits=convergence,predictions_generated=len(rows),
      record_provenance="UNVERIFIED",reporting_completeness_verified=False,
      clinical_validation=False,database_accessed=False)
    evidence=dest/"rolling_verification.json"
    evidence.write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    print("ROLLING PREDICTIONS:",len(rows),"/ 920")
    print("MATCHED PREDICTION AND METRIC GROUPS:",matches,"/ 40")
    print("BASELINE GROUPS:",baseline,"/ 16")
    print("CONVERGED STATISTICAL FITS:",convergence,"/ 24")
    print("MODEL SELECTION:",selection_count,"/ 4")
    print("FAILED GROUPS:",len(failures))
    print("INPUTS UNCHANGED:",unchanged)
    print("DATABASE: NOT ACCESSED")
    print("EVIDENCE:",evidence)
    print("ROLLING REPRODUCTION:",report["status"])
    return 0 if passed else 2

if __name__=="__main__":
    sys.exit(main())
