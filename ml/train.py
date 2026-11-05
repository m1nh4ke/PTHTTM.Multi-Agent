"""Train the notebook's Basic CNN on the approved dataset; never fit on test."""
import argparse
import copy
import hashlib
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import numpy as np
import pandas as pd
import torch
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score, brier_score_loss,
                             confusion_matrix, log_loss, precision_score, recall_score, roc_auc_score)
from sklearn.calibration import calibration_curve
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from app.prediction import FEATURES, ZERO_AS_MISSING, build_cnn


def metrics(y, p):
    predicted = p >= 0.5
    tn, fp, fn, tp = confusion_matrix(y, predicted, labels=[0, 1]).ravel()
    fraction, mean = calibration_curve(y, p, n_bins=5, strategy="quantile")
    return {"accuracy": float(accuracy_score(y, predicted)), "roc_auc": float(roc_auc_score(y, p)),
            "average_precision": float(average_precision_score(y, p)),
            "recall": float(recall_score(y, predicted, zero_division=0)),
            "precision": float(precision_score(y, predicted, zero_division=0)),
            "specificity": float(tn / (tn + fp)), "brier_score": float(brier_score_loss(y, p)),
            "log_loss": float(log_loss(y, p)), "threshold": 0.5,
            "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
            "reliability_diagram": {"mean_probability": mean.tolist(), "fraction_positive": fraction.tolist()}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=ROOT / "ml/data/diabetes.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "ml/artifacts")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    df = pd.read_csv(args.dataset)
    if list(df.columns) != FEATURES + ["Outcome"] or not set(df.Outcome.unique()) <= {0, 1}:
        raise ValueError("Unexpected dataset schema")
    X = df[FEATURES].astype(float).copy()
    X[ZERO_AS_MISSING] = X[ZERO_AS_MISSING].replace(0, np.nan)
    y = df.Outcome.to_numpy(dtype="float32")
    indices = np.arange(len(df))
    development, test = train_test_split(indices, test_size=0.2, stratify=y, random_state=args.seed)
    trainval, calibration = train_test_split(development, test_size=0.2, stratify=y[development], random_state=args.seed + 1)
    train, validation = train_test_split(trainval, test_size=0.2, stratify=y[trainval], random_state=args.seed + 2)
    imputer = SimpleImputer(strategy="median").fit(X.iloc[train])
    scaler = StandardScaler().fit(imputer.transform(X.iloc[train]))

    def tensor(ids):
        return torch.tensor(scaler.transform(imputer.transform(X.iloc[ids])), dtype=torch.float32).unsqueeze(1)

    tr, va = tensor(train), tensor(validation)
    yt, yv = torch.tensor(y[train]).reshape(-1, 1), torch.tensor(y[validation]).reshape(-1, 1)
    model = build_cnn()
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, factor=0.5, patience=8, min_lr=1e-5)
    counts = np.bincount(y[train].astype(int), minlength=2)
    weights = torch.tensor(len(train) / (2 * counts), dtype=torch.float32)
    best_loss, stale, best_epoch = float("inf"), 0, 0
    best = copy.deepcopy(model.state_dict())
    history = []
    for epoch in range(200):
        model.train()
        total = 0.0
        for batch in torch.randperm(len(train)).split(32):
            optimizer.zero_grad()
            logits = model(tr[batch])
            loss = torch.nn.functional.binary_cross_entropy_with_logits(logits, yt[batch],
                         weight=weights[yt[batch].long()])
            loss.backward()
            optimizer.step()
            total += loss.item() * len(batch)
        model.eval()
        with torch.inference_mode():
            val_loss = torch.nn.functional.binary_cross_entropy_with_logits(model(va), yv).item()
        scheduler.step(val_loss)
        history.append({"epoch": epoch + 1, "train_loss": total / len(train), "validation_loss": val_loss})
        if val_loss < best_loss:
            best_loss, stale, best_epoch = val_loss, 0, epoch + 1
            best = copy.deepcopy(model.state_dict())
        else:
            stale += 1
        if stale >= 25:
            break
    model.load_state_dict(best)
    model.eval()
    with torch.inference_mode():
        cal_logits = model(tensor(calibration)).numpy().ravel()
        test_logits = model(tensor(test)).numpy().ravel()
    calibrator = LogisticRegression(C=1.0, solver="lbfgs", random_state=args.seed).fit(cal_logits.reshape(-1, 1), y[calibration])
    calibrated = calibrator.predict_proba(test_logits.reshape(-1, 1))[:, 1]
    raw = 1 / (1 + np.exp(-test_logits))
    args.output.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), args.output / "model.pt")
    dataset_hash = hashlib.sha256(args.dataset.read_bytes()).hexdigest()
    weights_hash = hashlib.sha256((args.output / "model.pt").read_bytes()).hexdigest()
    metadata = {
        "schema_version": 1, "model_version": "pima-basic-cnn-v1-" + weights_hash[:12],
        "architecture": "Basic CNN (notebook architecture ported from Keras to PyTorch)",
        "parameter_count": sum(p.numel() for p in model.parameters()),
        "target": "P(Outcome=1 | các đặc trưng đầu vào) theo dataset Pima; không có thời hạn dự báo",
        "population": "Phụ nữ Pima từ 21 tuổi; chưa thẩm định cho dân số Việt Nam",
        "features": FEATURES, "zero_as_missing": ZERO_AS_MISSING,
        "units": ["count", "mg/dL (2h OGTT)", "mmHg (diastolic)", "mm", "microU/mL (2h)", "kg/m2", "index", "years"],
        "preprocessing": {"median": imputer.statistics_.tolist(), "mean": scaler.mean_.tolist(),
                          "scale": scaler.scale_.tolist(), "min": X.iloc[train].min().tolist(), "max": X.iloc[train].max().tolist()},
        "calibration": {"method": "sigmoid_logistic", "coefficient": float(calibrator.coef_[0, 0]),
                        "intercept": float(calibrator.intercept_[0]), "fit_split": "calibration"},
        "dataset_sha256": dataset_hash, "weights_sha256": weights_hash, "seed": args.seed,
        "split_sizes": {k: len(v) for k, v in {"train": train, "validation": validation, "calibration": calibration, "test": test}.items()},
        "split_indices": {k: v.tolist() for k, v in {"train": train, "validation": validation, "calibration": calibration, "test": test}.items()},
        "best_epoch": best_epoch, "epochs_run": len(history),
        "test_metrics": metrics(y[test], calibrated), "uncalibrated_test_metrics": metrics(y[test], raw),
        "versions": {"torch": torch.__version__, "numpy": np.__version__, "pandas": pd.__version__},
        "limitations": ["154 test samples; no external clinical validation", "Architecture selected using previously inspected notebook results; test is not a new external blind benchmark", "Threshold 0.5 has not been optimized for clinical utility", "Calibration fitted separately, reliability on small test remains uncertain"],
    }
    (args.output / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.output / "history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
    eligible = [position for position, index in enumerate(test)
                if X.iloc[index][["Glucose", "BMI"]].notna().all()][:5]
    from app.prediction import PredictionRequest, PredictionService
    service = PredictionService(args.output)
    for position in eligible:
        index, probability = test[position], calibrated[position]
        row = X.iloc[index]
        values = {key: None if pd.isna(value) else float(value) for key, value in row.items()}
        request = PredictionRequest(sex="female", pregnancies=int(values["Pregnancies"]), glucose=values["Glucose"],
            blood_pressure=values["BloodPressure"], skin_thickness=values["SkinThickness"], insulin=values["Insulin"],
            bmi=values["BMI"], diabetes_pedigree_function=values["DiabetesPedigreeFunction"], age=int(values["Age"]))
        np.testing.assert_allclose(service.predict(request).probability, probability, atol=1e-6)
    print(json.dumps({"model_version": metadata["model_version"], "splits": metadata["split_sizes"],
        "best_epoch": best_epoch, "metrics": metadata["test_metrics"], "reload_equivalence": True}, indent=2))


if __name__ == "__main__":
    main()
