"""Versioned model registry with provenance metadata."""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass, field
from typing import TYPE_CHECKING, Any, Dict, List, Optional

import joblib

if TYPE_CHECKING:
    from ml.training.trainers import TrainedModel


@dataclass
class ModelRecord:
    model_name: str
    version: str
    kind: str
    artifact_path: str
    training_dataset: str
    training_timestamp: str
    hyperparameters: Dict[str, Any]
    feature_names: List[str]
    preprocessing_config: Dict[str, Any]
    validation_performance: Dict[str, Any]
    independent_test_performance: Dict[str, Any] = field(default_factory=dict)
    status: str = "validated"
    notes: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


class ModelRegistry:
    def __init__(self, artifact_dir: str):
        self.artifact_dir = artifact_dir
        try:
            os.makedirs(self.artifact_dir, exist_ok=True)
        except Exception:
            pass
        self.index_path = os.path.join(self.artifact_dir, "registry_index.json")
        self.records: List[ModelRecord] = self._load_index()

    def _load_index(self) -> List[ModelRecord]:
        if os.path.exists(self.index_path):
            with open(self.index_path, encoding="utf-8") as f:
                data = json.load(f)
            return [ModelRecord(**r) for r in data]
        return []

    def _save_index(self) -> None:
        os.makedirs(self.artifact_dir, exist_ok=True)
        with open(self.index_path, "w", encoding="utf-8") as f:
            json.dump([r.to_dict() for r in self.records], f, indent=2)

    def register(
        self,
        model: TrainedModel,
        training_dataset: str,
        cfg,
        validation_perf: Dict[str, Any],
        independent_perf: Optional[Dict[str, Any]] = None,
        version: Optional[str] = None,
        status: str = "validated",
        notes: str = "",
    ) -> ModelRecord:
        os.makedirs(self.artifact_dir, exist_ok=True)
        version = version or f"v{int(time.time())}"
        safe_name = model.name.replace("/", "_")
        artifact_path = os.path.join(self.artifact_dir, f"{safe_name}_{version}.joblib")
        joblib.dump({
            "estimator": model.estimator,
            "name": model.name,
            "kind": model.kind,
            "hyperparameters": model.hyperparameters,
            "feature_names": model.feature_names,
            "classes": model.classes,
            "needs_raw_windows": model.needs_raw_windows,
            "train_mean": model.train_mean,
            "train_std": model.train_std,
            "train_median": model.train_median,
        }, artifact_path)
        rec = ModelRecord(
            model_name=model.name,
            version=version,
            kind=model.kind,
            artifact_path=artifact_path,
            training_dataset=training_dataset,
            training_timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            hyperparameters=model.hyperparameters,
            feature_names=model.feature_names,
            preprocessing_config={
                "sampling_period_s": cfg.sampling_period_s,
                "window_samples": cfg.window.window_samples,
                "step_samples": cfg.window.step_samples,
                "signal_cols": list(cfg.window.signal_cols),
            },
            validation_performance=validation_perf,
            independent_test_performance=independent_perf or {},
            status=status,
            notes=notes,
        )
        self.records.append(rec)
        self._save_index()
        return rec

    def list_models(self, status: Optional[str] = None) -> List[ModelRecord]:
        if status:
            return [r for r in self.records if r.status == status]
        return list(self.records)

    def get(self, model_name: str, version: Optional[str] = None) -> ModelRecord:
        matches = [
            r for r in self.records
            if r.model_name == model_name and (version is None or r.version == version)
        ]
        if not matches:
            raise KeyError(f"No registered model '{model_name}' (version={version})")
        matches.sort(key=lambda r: r.version, reverse=True)
        return matches[0]

    def load_model(self, model_name: str, version: Optional[str] = None) -> "TrainedModel":
        from ml.training.trainers import TrainedModel

        rec = self.get(model_name, version)
        if rec.status != "validated":
            raise ValueError(f"Model {model_name}@{rec.version} is not validated (status={rec.status}).")
        art_path = rec.artifact_path
        if not os.path.exists(art_path):
            # Fallback to basename inside self.artifact_dir if serialized on another host
            alt = os.path.join(self.artifact_dir, os.path.basename(art_path))
            if os.path.exists(alt):
                art_path = alt
        blob = joblib.load(art_path)
        return TrainedModel(
            name=blob["name"],
            kind=blob["kind"],
            estimator=blob["estimator"],
            hyperparameters=blob["hyperparameters"],
            feature_names=blob["feature_names"],
            classes=blob["classes"],
            needs_raw_windows=blob["needs_raw_windows"],
            train_mean=blob.get("train_mean"),
            train_std=blob.get("train_std"),
            train_median=blob.get("train_median"),
            notes=f"Loaded from registry {rec.version}",
        )

    def best_model(self, metric: str = "f1_macro") -> Optional[ModelRecord]:
        validated = [r for r in self.records if r.status == "validated"]
        if not validated:
            return None
        validated.sort(key=lambda r: r.validation_performance.get(metric, -1), reverse=True)
        return validated[0]

    def compare(self) -> List[dict]:
        return [r.to_dict() for r in self.records]
