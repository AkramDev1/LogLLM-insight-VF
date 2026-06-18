"""Stage 2 — XGBoost attack-type classifier.

Ported from the v1.1 branch. Takes a detected anomaly's log window + detection
scores and labels it into one of 6 MVP attack classes (BruteForce, PortScan,
AppError500, AuthFailureBurst, ServiceCrash, Unknown), with a confidence /
entropy gate that forces "Unknown" on low-confidence or high-entropy outputs.

The trained model + label encoder + feature names live in /app/models.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

import numpy as np
import xgboost as xgb

from feature_builder import build_features


MODELS_DIR = Path(os.getenv("LOGLLM_MODELS_DIR", "/app/models"))

CONF_THRESHOLD = float(os.getenv("XGB_CONF_THRESHOLD", "0.55"))
ENTROPY_MAX = float(os.getenv("XGB_ENTROPY_MAX", "1.5"))

UNKNOWN_LABEL = "Unknown"


# Map our ingestion source names (file basenames / test tags) onto the
# classifier's canonical source vocabulary used during training.
def map_source(source: str) -> str:
    s = (source or "").lower()
    if "auth" in s:
        return "auth"
    if "ssh" in s:
        return "sshd"
    if "nginx" in s or "access" in s:
        return "nginx"
    if "ufw" in s or "kernel" in s:
        return "kernel"
    if "hdfs" in s or "dfs" in s:
        return "hdfs"
    return "syslog"


class ClassifierService:
    def __init__(self, models_dir: Path = MODELS_DIR):
        self.models_dir = Path(models_dir)
        self.classes: list[str] = json.loads((self.models_dir / "label_encoder.json").read_text())
        self.feature_names: list[str] = json.loads((self.models_dir / "feature_names.json").read_text())
        self._unknown_idx: Optional[int] = (
            self.classes.index(UNKNOWN_LABEL) if UNKNOWN_LABEL in self.classes else None
        )
        self.model = xgb.XGBClassifier()
        self.model.load_model(str(self.models_dir / "xgb_classifier.json"))
        print(f"[XGB] Classifier charge ({len(self.classes)} classes): {self.classes}")

    @staticmethod
    def _entropy(probs: np.ndarray) -> float:
        eps = 1e-12
        return float(-np.sum(probs * np.log2(probs + eps)))

    def classify(
        self,
        raw_logs: list[str],
        *,
        source_type: str = "syslog",
        template_ids: Optional[list[int]] = None,
        anomaly_score: float = 0.0,
        lstm_score: float = 0.0,
        novel_template: bool = False,
    ) -> dict:
        vec = build_features(
            raw_logs,
            source_type=map_source(source_type),
            template_ids=template_ids,
            anomaly_score=anomaly_score,
            lstm_score=lstm_score,
            novel_template=novel_template,
        ).reshape(1, -1)
        probs = self.model.predict_proba(vec)[0]
        order = np.argsort(probs)[::-1]
        top1_idx = int(order[0])
        top1_p = float(probs[top1_idx])
        ent = self._entropy(probs)

        forced_unknown = False
        if (top1_p < CONF_THRESHOLD or ent > ENTROPY_MAX) and self._unknown_idx is not None:
            forced_unknown = True
            predicted_idx = self._unknown_idx
            confidence = float(probs[self._unknown_idx])
        else:
            predicted_idx = top1_idx
            confidence = top1_p

        top3 = [[self.classes[int(i)], float(probs[int(i)])] for i in order[:3]]
        return {
            "predicted_class": self.classes[predicted_idx],
            "confidence": confidence,
            "top3": top3,
            "entropy": ent,
            "forced_unknown": forced_unknown,
        }


_service: Optional[ClassifierService] = None


def get_service() -> Optional[ClassifierService]:
    """Lazy singleton. Returns None (degraded mode) if the model can't load."""
    global _service
    if _service is None:
        try:
            _service = ClassifierService()
        except Exception as e:
            print(f"[XGB] Classifier indisponible: {e}")
            return None
    return _service
