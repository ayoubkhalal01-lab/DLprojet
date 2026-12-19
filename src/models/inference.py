"""Trained LSTM artifact loader and inference runner (no fabricated predictions)."""

from __future__ import annotations

from dataclasses import dataclass
import datetime as dt
from pathlib import Path
import pickle
from typing import Any

import numpy as np
import pandas as pd

from src.data.preprocessing import FEATURE_COLS, WINDOW


@dataclass(frozen=True)
class ModelArtifactsStatus:
    """Availability status of the trained LSTM model and original scalers."""

    available: bool
    reason: str
    model_path: Path | None = None
    feature_scaler_path: Path | None = None
    target_scaler_path: Path | None = None


@dataclass(frozen=True)
class PredictionResult:
    """Single valid LSTM volatility prediction on a closed daily window."""

    predicted_vol_20d: float
    target_date: dt.date
    predicted_at_utc: dt.datetime


class LSTMVolatilityPredictor:
    """Loads the existing trained LSTM model and original scalers unchanged."""

    def __init__(self, models_dir: str | Path = "models") -> None:
        self.models_dir = Path(models_dir)
        self._model: Any = None
        self._feature_scaler: Any = None
        self._target_scaler: Any = None
        self.status = self._load_artifacts()

    def _load_artifacts(self) -> ModelArtifactsStatus:
        model_candidates = [
            self.models_dir / "lstm_vol_model.keras",
            self.models_dir / "lstm_vol_model.h5",
        ]
        model_path = next((p for p in model_candidates if p.exists()), None)
        feat_scaler_path = self.models_dir / "feature_scaler.pkl"
        tgt_scaler_path = self.models_dir / "target_scaler.pkl"

        if model_path is None or not feat_scaler_path.exists() or not tgt_scaler_path.exists():
            return ModelArtifactsStatus(
                available=False,
                reason=(
                    "Artéfacts entraînés manquants dans `models/` "
                    "(attendus : `lstm_vol_model.keras` ou `.h5`, `feature_scaler.pkl`, `target_scaler.pkl`). "
                    "Aucune prédiction LSTM ne sera fabriquée."
                ),
                model_path=model_path,
                feature_scaler_path=feat_scaler_path if feat_scaler_path.exists() else None,
                target_scaler_path=tgt_scaler_path if tgt_scaler_path.exists() else None,
            )

        try:
            import tensorflow as tf  # type: ignore
        except ImportError:
            return ModelArtifactsStatus(
                available=False,
                reason="Runtime TensorFlow absent dans cet environnement Python (aucune prédiction fabriquée).",
                model_path=model_path,
                feature_scaler_path=feat_scaler_path,
                target_scaler_path=tgt_scaler_path,
            )

        try:
            self._model = tf.keras.models.load_model(model_path)
            with open(feat_scaler_path, "rb") as f:
                self._feature_scaler = pickle.load(f)
            with open(tgt_scaler_path, "rb") as f:
                self._target_scaler = pickle.load(f)
            expected_shape = (None, WINDOW, len(FEATURE_COLS))
            if getattr(self._model, "input_shape", None) != expected_shape:
                raise ValueError(
                    f"Input shape incompatible : {getattr(self._model, 'input_shape', None)} != {expected_shape}"
                )
        except Exception as exc:
            self._model = None
            return ModelArtifactsStatus(
                available=False,
                reason=f"Erreur lors du chargement des artéfacts : {type(exc).__name__}: {exc}",
                model_path=model_path,
                feature_scaler_path=feat_scaler_path,
                target_scaler_path=tgt_scaler_path,
            )

        return ModelArtifactsStatus(
            available=True,
            reason="Modèle LSTM et scalers originaux chargés sans modification.",
            model_path=model_path,
            feature_scaler_path=feat_scaler_path,
            target_scaler_path=tgt_scaler_path,
        )

    def predict(self, X_window_raw: np.ndarray, target_date: dt.date) -> PredictionResult:
        """Run LSTM inference using the exact original feature_scaler and target_scaler."""
        if not self.status.available or self._model is None:
            raise RuntimeError(self.status.reason)

        if hasattr(self._feature_scaler, "feature_names_in_"):
            X_input_df = pd.DataFrame(X_window_raw, columns=FEATURE_COLS)
            X_scaled = self._feature_scaler.transform(X_input_df)
        else:
            X_scaled = self._feature_scaler.transform(X_window_raw)

        if not np.isfinite(X_scaled).all():
            raise ValueError("Valeurs NaN ou infinies détectées après normalisation des features.")

        X_input = np.expand_dims(X_scaled, axis=0)  # (1, 60, 5)
        y_pred_scaled = self._model.predict(X_input, verbose=0)
        y_pred_orig = self._target_scaler.inverse_transform(np.asarray(y_pred_scaled).reshape(-1, 1))
        pred_val = float(y_pred_orig[0, 0])

        if not np.isfinite(pred_val) or pred_val < 0:
            raise ValueError(f"Prédiction LSTM invalide (NaN/Inf/négative) : {pred_val}")

        return PredictionResult(
            predicted_vol_20d=pred_val,
            target_date=target_date,
            predicted_at_utc=dt.datetime.now(dt.timezone.utc),
        )
