"""Local CNN inference. No API key, patient persistence, or LLM is involved."""
import hashlib
import json
import threading
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

FEATURES = ["Pregnancies", "Glucose", "BloodPressure", "SkinThickness", "Insulin",
            "BMI", "DiabetesPedigreeFunction", "Age"]
ZERO_AS_MISSING = ["Glucose", "BloodPressure", "SkinThickness", "Insulin", "BMI"]
LABELS = ["Số lần mang thai", "Glucose", "Huyết áp tâm trương", "Nếp gấp da", "Insulin",
          "BMI", "Chỉ số phả hệ tiểu đường", "Tuổi"]


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    sex: Literal["female"]
    pregnancies: int = Field(ge=0, le=30)
    glucose: float = Field(gt=0, le=1000)
    blood_pressure: float | None = Field(default=None, gt=0, le=200)
    skin_thickness: float | None = Field(default=None, gt=0, le=150)
    insulin: float | None = Field(default=None, gt=0, le=3000)
    bmi: float = Field(gt=0, le=100)
    diabetes_pedigree_function: float | None = Field(default=None, gt=0, le=5)
    age: int = Field(ge=21, le=100)

    def values_in_order(self):
        return [self.pregnancies, self.glucose, self.blood_pressure, self.skin_thickness,
                self.insulin, self.bmi, self.diabetes_pedigree_function, self.age]


class PredictionResponse(BaseModel):
    probability: float = Field(ge=0, le=1)
    model_version: str
    target: str
    calibrated: bool
    imputed_features: list[str]
    warnings: list[str]
    interpretation: str


def build_cnn():
    """Notebook Basic CNN: (8,1), Conv32/64, pool2, Dense64, sigmoid logits."""
    import torch.nn as nn
    return nn.Sequential(
        nn.Conv1d(1, 32, 3, padding=1), nn.ReLU(),
        nn.Conv1d(32, 64, 3, padding=1), nn.ReLU(), nn.MaxPool1d(2),
        nn.Dropout(0.25), nn.Flatten(), nn.Linear(64 * 4, 64), nn.ReLU(),
        nn.Dropout(0.4), nn.Linear(64, 1),
    )


class PredictionUnavailable(RuntimeError):
    pass


class PredictionService:
    def __init__(self, directory: Path):
        self.directory = directory
        self.model: Any = None
        self.metadata: dict = {}
        self._lock = threading.Lock()

    def _load(self):
        if self.model is not None:
            return
        with self._lock:
            if self.model is not None:
                return
            try:
                import numpy as np
                import torch
                metadata = json.loads((self.directory / "metadata.json").read_text(encoding="utf-8"))
                weights = self.directory / "model.pt"
                if metadata["schema_version"] != 1 or metadata["features"] != FEATURES:
                    raise ValueError("Incompatible schema")
                if hashlib.sha256(weights.read_bytes()).hexdigest() != metadata["weights_sha256"]:
                    raise ValueError("Invalid weights digest")
                pre = metadata["preprocessing"]
                arrays = [np.asarray(pre[k], dtype=float) for k in ("median", "mean", "scale")]
                if any(a.shape != (8,) or not np.isfinite(a).all() for a in arrays) or (arrays[2] <= 0).any():
                    raise ValueError("Invalid preprocessing")
                if metadata["calibration"]["method"] != "sigmoid_logistic":
                    raise ValueError("Invalid calibration")
                if not all(np.isfinite(metadata["calibration"][k]) for k in ("coefficient", "intercept")):
                    raise ValueError("Invalid calibration parameters")
                model = build_cnn()
                model.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True))
                model.eval()
                self.metadata = metadata
                self.model = model
            except (ImportError, OSError, ValueError, KeyError, TypeError, RuntimeError):
                raise PredictionUnavailable("Mô hình dự đoán chưa sẵn sàng. Vui lòng kiểm tra bộ model đã cài đặt.") from None

    def info(self):
        self._load()
        meta = self.metadata
        return {"ready": True, "model_version": meta["model_version"], "architecture": "Basic CNN",
                "target": meta["target"], "population": meta["population"],
                "features": meta["features"], "metrics": meta["test_metrics"],
                "calibrated": True, "test_size": meta["split_sizes"]["test"]}

    def predict(self, request: PredictionRequest):
        self._load()
        import numpy as np
        import torch
        meta = self.metadata
        raw = np.array([np.nan if v is None else v for v in request.values_in_order()], dtype=float)
        missing = np.isnan(raw)
        pre = meta["preprocessing"]
        filled = np.where(missing, pre["median"], raw)
        scaled = ((filled - pre["mean"]) / pre["scale"]).astype("float32")
        with torch.inference_mode():
            logit = float(self.model(torch.from_numpy(scaled).reshape(1, 1, 8)).item())
        calibration = meta["calibration"]
        z = np.clip(calibration["coefficient"] * logit + calibration["intercept"], -700, 700)
        probability = float(1 / (1 + np.exp(-z)))
        if not np.isfinite(probability):
            raise PredictionUnavailable("Không thể tính kết quả từ model hiện tại.")
        imputed = [FEATURES[i] for i in range(8) if missing[i]]
        warnings = []
        if imputed:
            warnings.append("Một số chỉ số chưa có đã được điền bằng trung vị của tập huấn luyện: " +
                            ", ".join(LABELS[i] for i in range(8) if missing[i]) + ". Kết quả có thể kém phù hợp với cá nhân.")
        outside = [LABELS[i] for i in range(8) if not missing[i] and
                   (raw[i] < pre["min"][i] or raw[i] > pre["max"][i])]
        if outside:
            warnings.append("Chỉ số nằm ngoài khoảng đã gặp trong tập huấn luyện: " + ", ".join(outside) + ".")
        warnings.append("Mô hình được huấn luyện trên dữ liệu phụ nữ Pima từ 21 tuổi; chưa được kiểm chứng trên dân số Việt Nam.")
        return PredictionResponse(probability=probability, model_version=meta["model_version"],
            target=meta["target"], calibrated=True, imputed_features=imputed, warnings=warnings,
            interpretation="Ước lượng khả năng thuộc nhóm có tiểu đường theo mô hình, không phải chẩn đoán hoặc nguy cơ mắc bệnh trong một số năm tới.")
