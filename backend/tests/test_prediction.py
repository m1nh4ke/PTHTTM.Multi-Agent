import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from app.config import ROOT
from app.prediction import FEATURES, ZERO_AS_MISSING, PredictionRequest, PredictionService

PROFILE = {"sex": "female", "pregnancies": 2, "glucose": 120, "blood_pressure": 70,
           "skin_thickness": 25, "insulin": 85, "bmi": 28.5,
           "diabetes_pedigree_function": 0.4, "age": 35}


def test_real_model_api_and_no_patient_persistence(client):
    before = client.get("/api/conversations").json()
    info = client.get("/api/predictions/model")
    assert info.status_code == 200, info.text
    assert info.json()["architecture"] == "Basic CNN"
    result = client.post("/api/predictions", json=PROFILE)
    assert result.status_code == 200, result.text
    body = result.json()
    assert 0 < body["probability"] < 1
    assert body["calibrated"] and body["imputed_features"] == []
    assert body["model_version"] == info.json()["model_version"]
    assert client.post("/api/predictions", json=PROFILE).json() == body
    assert client.get("/api/conversations").json() == before
    # Requests use the existing deterministic test adapter; prediction never calls it.
    assert "usage" not in body and "trace" not in body


@pytest.mark.parametrize("change", [{"age": 20}, {"sex": "male"}, {"glucose": 0}, {"bmi": -1},
    {"insulin": 0}, {"pregnancies": 1.5}, {"Outcome": 1}, {"glucose": None}, {"bmi": "NaN"}])
def test_invalid_or_inapplicable_inputs(client, change):
    assert client.post("/api/predictions", json={**PROFILE, **change}).status_code == 422


def test_missing_optional_features_and_range_warning(client):
    profile = {k: v for k, v in PROFILE.items() if k not in ("insulin", "blood_pressure", "skin_thickness", "diabetes_pedigree_function")}
    response = client.post("/api/predictions", json=profile)
    assert response.status_code == 200
    assert set(response.json()["imputed_features"]) == {"Insulin", "BloodPressure", "SkinThickness", "DiabetesPedigreeFunction"}
    outside = client.post("/api/predictions", json={**PROFILE, "glucose": 250})
    assert any("ngoài khoảng" in warning for warning in outside.json()["warnings"])


def test_missing_or_corrupted_model_does_not_break_chat_health(client, tmp_path):
    client.app.state.predictor = PredictionService(tmp_path)
    assert client.post("/api/predictions", json=PROFILE).status_code == 503
    assert client.get("/api/health/live").status_code == 200
    metadata = json.loads((ROOT / "ml/artifacts/metadata.json").read_text(encoding="utf-8"))
    (tmp_path / "metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
    (tmp_path / "model.pt").write_bytes(b"invalid")
    assert client.get("/api/predictions/model").status_code == 503


def test_training_splits_preprocessing_and_artifact_integrity():
    directory = ROOT / "ml/artifacts"
    metadata = json.loads((directory / "metadata.json").read_text(encoding="utf-8"))
    dataset = ROOT / "ml/data/diabetes.csv"
    assert hashlib.sha256(dataset.read_bytes()).hexdigest() == metadata["dataset_sha256"]
    assert hashlib.sha256((directory / "model.pt").read_bytes()).hexdigest() == metadata["weights_sha256"]
    splits = [set(indices) for indices in metadata["split_indices"].values()]
    assert len(set.union(*splits)) == 768
    for i, first in enumerate(splits):
        for second in splits[i + 1:]:
            assert not first & second
    X = pd.read_csv(dataset)[FEATURES].astype(float)
    X[ZERO_AS_MISSING] = X[ZERO_AS_MISSING].replace(0, np.nan)
    train = X.iloc[metadata["split_indices"]["train"]]
    median = train.median().to_numpy()
    np.testing.assert_allclose(median, metadata["preprocessing"]["median"])
    filled = train.fillna(train.median())
    np.testing.assert_allclose(filled.mean(), metadata["preprocessing"]["mean"])
    np.testing.assert_allclose(filled.std(ddof=0), metadata["preprocessing"]["scale"])


def test_fresh_load_produces_identical_probability():
    request = PredictionRequest(**PROFILE)
    directory = ROOT / "ml/artifacts"
    first = PredictionService(directory).predict(request)
    second = PredictionService(directory).predict(request)
    assert first.probability == second.probability
