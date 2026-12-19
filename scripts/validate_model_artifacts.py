"""Validate real exported LSTM model and scalers against historical ^GSPC data."""

from __future__ import annotations

import os
from pathlib import Path
import sys

# Ensure project root is on sys.path when executed as `python scripts/validate_model_artifacts.py`
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import numpy as np

from src.data.preprocessing import (
    FEATURE_COLS,
    WINDOW,
    compute_training_features,
    load_daily_history,
    verify_and_build_model_window,
)
from src.models.inference import LSTMVolatilityPredictor


def main() -> int:
    models_dir = ROOT_DIR / "models"
    required_files = [
        models_dir / "lstm_vol_model.keras",
        models_dir / "feature_scaler.pkl",
        models_dir / "target_scaler.pkl",
    ]

    print("=== Model Artifacts Validation Report ===")
    missing = [p for p in required_files if not p.exists()]
    if missing:
        for p in missing:
            print(f"[FAIL] Missing artifact: {p}")
        print("RESULT: FAIL (artifacts not yet present in models/)")
        return 1

    for p in required_files:
        print(f"[OK] Found artifact: {p.name} ({p.stat().st_size:,} bytes)")

    predictor = LSTMVolatilityPredictor(models_dir=models_dir)
    if not predictor.status.available:
        print(f"[FAIL] Artifact loader error: {predictor.status.reason}")
        print("RESULT: FAIL")
        return 1

    model = predictor._model
    feat_scaler = predictor._feature_scaler
    tgt_scaler = predictor._target_scaler

    expected_input_shape = (None, WINDOW, len(FEATURE_COLS))
    actual_input_shape = getattr(model, "input_shape", None)
    if actual_input_shape != expected_input_shape:
        print(f"[FAIL] Input shape mismatch: {actual_input_shape} != {expected_input_shape}")
        print("RESULT: FAIL")
        return 1
    print(f"[OK] Model input_shape: {actual_input_shape}")

    n_feat_in = getattr(feat_scaler, "n_features_in_", None)
    if n_feat_in != len(FEATURE_COLS):
        print(f"[FAIL] feature_scaler.n_features_in_={n_feat_in} != {len(FEATURE_COLS)}")
        print("RESULT: FAIL")
        return 1
    feat_names = list(getattr(feat_scaler, "feature_names_in_", FEATURE_COLS))
    if feat_names != FEATURE_COLS:
        print(f"[FAIL] feature_scaler feature order mismatch: {feat_names} != {FEATURE_COLS}")
        print("RESULT: FAIL")
        return 1
    print(f"[OK] feature_scaler verified ({n_feat_in} features: {feat_names})")

    n_tgt_in = getattr(tgt_scaler, "n_features_in_", None)
    if n_tgt_in != 1:
        print(f"[FAIL] target_scaler.n_features_in_={n_tgt_in} != 1")
        print("RESULT: FAIL")
        return 1
    print(f"[OK] target_scaler verified (mean={float(tgt_scaler.mean_[0]):.6f}, scale={float(tgt_scaler.scale_[0]):.6f})")

    raw_df = load_daily_history(ROOT_DIR / "data" / "raw" / "sp500_daily_1985_2026.csv")
    feat_df = compute_training_features(raw_df)
    gate = verify_and_build_model_window(feat_df, last_predicted_date=None)
    if not gate.ready or gate.X_window_raw is None or gate.latest_closed_date is None:
        print(f"[FAIL] Historical ^GSPC window gate failed: {gate.reason}")
        print("RESULT: FAIL")
        return 1
    print(f"[OK] Historical ^GSPC window built: shape={gate.X_window_raw.shape}, date={gate.latest_closed_date}")

    try:
        pred = predictor.predict(gate.X_window_raw, gate.latest_closed_date)
    except Exception as exc:
        print(f"[FAIL] Inference/validation failed: {type(exc).__name__}: {exc}")
        print("RESULT: FAIL")
        return 1

    if not np.isfinite(pred.predicted_vol_20d) or pred.predicted_vol_20d <= 0 or pred.predicted_vol_20d >= 0.5:
        print(f"[FAIL] Invalid predicted volatility (NaN/Inf/out-of-range): {pred.predicted_vol_20d}")
        print("RESULT: FAIL")
        return 1

    print(f"[OK] Real inference + inverse_transform succeeded: {pred.predicted_vol_20d:.6f} (for {pred.target_date})")
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
