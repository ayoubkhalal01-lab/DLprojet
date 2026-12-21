"""Thread-safe service layer wrapping the existing LSTM + EVT + WebSocket pipeline."""

from __future__ import annotations

import datetime as dt
import os
from pathlib import Path
import threading
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from src.data.preprocessing import (
    FEATURE_COLS,
    TARGET_COL,
    WINDOW,
    GateVerificationResult,
    aggregate_live_ticks_to_intraday_bar,
    compute_training_features,
    fetch_completed_sp500_eod,
    load_daily_history,
    verify_and_build_model_window,
)
from src.models.evt_risk import EVTRiskSnapshot, compute_evt_risk
from src.models.inference import LSTMVolatilityPredictor, PredictionResult
from src.streaming.ws_client import MarketWebSocketClient


NY_TZ = ZoneInfo("America/New_York")
EOD_REFRESH_INTERVAL_SEC = 900

RANGE_DAYS_MAP: dict[str, int | None] = {
    "1M": 30,
    "3M": 90,
    "6M": 180,
    "1Y": 365,
    "3Y": 365 * 3,
    "5Y": 365 * 5,
    "MAX": None,
}


def _iso_utc(value: dt.datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=dt.timezone.utc)
    return value.astimezone(dt.timezone.utc).isoformat()


def _iso_date(value: dt.date | None) -> str | None:
    return value.isoformat() if value is not None else None


class RiskMonitorService:
    """Thread-safe coordinator for ^GSPC EOD history, gated LSTM inference, EVT risk, and live SPY WS."""

    def __init__(
        self,
        csv_path: str | Path = "data/raw/sp500_daily_1985_2026.csv",
        models_dir: str | Path = "models",
        auto_fetch_eod: bool = True,
        start_ws: bool = True,
        ws_client: MarketWebSocketClient | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self.csv_path = Path(csv_path)
        self.models_dir = Path(models_dir)
        self.auto_fetch_eod = auto_fetch_eod
        self.start_ws = start_ws

        base_df = load_daily_history(self.csv_path)
        if auto_fetch_eod:
            updated_df, _, eod_msg = fetch_completed_sp500_eod(base_df)
        else:
            updated_df, eod_msg = base_df, "Chargement historique local uniquement."

        self._daily_raw_df: pd.DataFrame = updated_df
        self._daily_features_df: pd.DataFrame = compute_training_features(updated_df)
        self._last_eod_check_utc: dt.datetime = dt.datetime.now(dt.timezone.utc)
        self._last_eod_status: str = eod_msg

        self._predictor = LSTMVolatilityPredictor(models_dir=self.models_dir)
        self._last_prediction: PredictionResult | None = None
        self._prediction_history: list[PredictionResult] = []
        self._evt_snapshot: EVTRiskSnapshot = compute_evt_risk(
            self._daily_features_df,
            threshold_quantile=0.95,
            lstm_predicted_vol=None,
        )

        self._ws_client = ws_client or self._build_ws_client_from_env()
        self._started = False
        self._ws_subscribers = 0
        self._stop_ws_when_idle = not start_ws

        # Trigger initial gated prediction if a valid closed daily window & artifacts exist
        self._evaluate_gate_and_predict_locked()

    @staticmethod
    def _build_ws_client_from_env() -> MarketWebSocketClient:
        provider = os.getenv("MARKET_WS_PROVIDER", "finnhub").lower().strip()
        symbol = os.getenv("MARKET_WS_SYMBOL", "SPY").strip()
        if provider == "alpaca":
            api_key = os.getenv("ALPACA_API_KEY", "").strip()
            api_secret = os.getenv("ALPACA_API_SECRET", "").strip()
        else:
            api_key = os.getenv("FINNHUB_API_KEY", "").strip()
            api_secret = ""

        return MarketWebSocketClient(
            provider=provider,
            symbol=symbol,
            api_key=api_key,
            api_secret=api_secret,
        )

    def start(self) -> None:
        with self._lock:
            if self._started:
                return
            if self.start_ws and self._ws_client.api_key:
                self._ws_client.start()
            self._started = True

    def stop(self) -> None:
        with self._lock:
            self._ws_subscribers = 0
            self._ws_client.stop()
            self._started = False

    def register_ws_subscriber(self) -> None:
        """Start the upstream WebSocket on demand when a frontend client connects."""
        with self._lock:
            self._ws_subscribers += 1
            if self._ws_client.api_key:
                self._ws_client.start()

    def unregister_ws_subscriber(self) -> None:
        """Decrement active subscribers and stop idle on-demand WS when none remain."""
        with self._lock:
            self._ws_subscribers = max(0, self._ws_subscribers - 1)
            if self._ws_subscribers == 0 and self._stop_ws_when_idle:
                self._ws_client.stop()

    def _maybe_refresh_eod_locked(self) -> None:
        if not self.auto_fetch_eod:
            return
        now_utc = dt.datetime.now(dt.timezone.utc)
        if (now_utc - self._last_eod_check_utc).total_seconds() < EOD_REFRESH_INTERVAL_SEC:
            return
        updated_df, added, eod_msg = fetch_completed_sp500_eod(self._daily_raw_df)
        self._last_eod_check_utc = now_utc
        self._last_eod_status = eod_msg
        if added > 0:
            self._daily_raw_df = updated_df
            self._daily_features_df = compute_training_features(updated_df)
            self._evt_snapshot = compute_evt_risk(
                self._daily_features_df,
                threshold_quantile=0.95,
                lstm_predicted_vol=self._last_prediction.predicted_vol_20d
                if self._last_prediction
                else None,
            )

    def _evaluate_gate_and_predict_locked(
        self,
        streamed_symbol: str | None = None,
        intraday_bar: dict[str, Any] | None = None,
    ) -> GateVerificationResult:
        gate = verify_and_build_model_window(
            daily_features_df=self._daily_features_df,
            last_predicted_date=self._last_prediction.target_date if self._last_prediction else None,
            streamed_symbol=streamed_symbol,
            intraday_bar=intraday_bar,
        )
        if (
            gate.ready
            and self._predictor.status.available
            and gate.X_window_raw is not None
            and gate.latest_closed_date is not None
        ):
            new_pred = self._predictor.predict(gate.X_window_raw, target_date=gate.latest_closed_date)
            self._last_prediction = new_pred
            self._prediction_history.append(new_pred)
            self._evt_snapshot = compute_evt_risk(
                daily_features_df=self._daily_features_df,
                threshold_quantile=0.95,
                lstm_predicted_vol=new_pred.predicted_vol_20d,
            )
            # Re-evaluate gate so callers see up-to-date gated state for latest_closed_date
            gate = verify_and_build_model_window(
                daily_features_df=self._daily_features_df,
                last_predicted_date=self._last_prediction.target_date,
                streamed_symbol=streamed_symbol,
                intraday_bar=intraday_bar,
            )
        return gate

    @staticmethod
    def _compute_freshness(
        last_pred: PredictionResult | None,
        latest_closed_date: dt.date | None,
        intraday_bar: dict[str, Any] | None,
    ) -> dict[str, str]:
        if last_pred is None:
            return {
                "label": "NO PREDICTION",
                "detail": "Aucune inférence LSTM valide exécutée.",
            }
        now_utc = dt.datetime.now(dt.timezone.utc)
        age_min = (now_utc - last_pred.predicted_at_utc).total_seconds() / 60.0
        if intraday_bar is not None and latest_closed_date is not None and intraday_bar["date"] > latest_closed_date:
            return {
                "label": "STALE (Intraday en cours)",
                "detail": f"Basée sur la dernière clôture ^GSPC ({last_pred.target_date}) — il y a {age_min:.1f} min.",
            }
        if latest_closed_date is not None and last_pred.target_date >= latest_closed_date:
            return {
                "label": "FRESH (Dernière clôture)",
                "detail": f"À jour sur la bougie quotidienne ^GSPC du {last_pred.target_date} (il y a {age_min:.1f} min).",
            }
        return {
            "label": "STALE (Nouvelle clôture disponible)",
            "detail": f"Dernière prédiction pour {last_pred.target_date}, nouvelle bougie {latest_closed_date} disponible.",
        }

    def _serialize_artifacts_status(self) -> dict[str, Any]:
        st = self._predictor.status
        return {
            "available": st.available,
            "reason": st.reason,
            "model_path": str(st.model_path) if st.model_path else None,
            "feature_scaler_path": str(st.feature_scaler_path) if st.feature_scaler_path else None,
            "target_scaler_path": str(st.target_scaler_path) if st.target_scaler_path else None,
        }

    @staticmethod
    def _serialize_ws_telemetry(ws_snap: dict[str, Any]) -> dict[str, Any]:
        return {
            "status": ws_snap["status"],
            "provider": ws_snap["provider"],
            "symbol": ws_snap["symbol"],
            "last_error": ws_snap["last_error"],
            "last_received_utc": _iso_utc(ws_snap["last_received_utc"]),
            "connected_since_utc": _iso_utc(ws_snap["connected_since_utc"]),
            "reconnect_attempts": ws_snap["reconnect_attempts"],
            "total_ticks": ws_snap["total_ticks"],
        }

    @staticmethod
    def _serialize_intraday_bar(bar: dict[str, Any] | None) -> dict[str, Any] | None:
        if bar is None:
            return None
        return {
            "date": bar["date"].isoformat(),
            "symbol": bar["symbol"],
            "provider": bar["provider"],
            "open": float(bar["open"]),
            "high": float(bar["high"]),
            "low": float(bar["low"]),
            "close": float(bar["close"]),
            "tick_volume_sum": float(bar["tick_volume_sum"]),
            "tick_count": int(bar["tick_count"]),
            "latest_timestamp_utc": _iso_utc(bar["latest_timestamp_utc"]) or "",
        }

    @staticmethod
    def _serialize_prediction(pred: PredictionResult | None) -> dict[str, Any] | None:
        if pred is None:
            return None
        return {
            "predicted_vol_20d": float(pred.predicted_vol_20d),
            "target_date": pred.target_date.isoformat(),
            "predicted_at_utc": _iso_utc(pred.predicted_at_utc) or "",
        }

    @staticmethod
    def _serialize_evt(evt: EVTRiskSnapshot) -> dict[str, Any]:
        return {
            "as_of_date": evt.as_of_date.isoformat(),
            "refreshed_at_utc": _iso_utc(evt.refreshed_at_utc) or "",
            "threshold_quantile": float(evt.threshold_quantile),
            "threshold_u": float(evt.threshold_u),
            "n_total": int(evt.n_total),
            "n_exceedances": int(evt.n_exceedances),
            "xi": float(evt.xi),
            "beta": float(evt.beta),
            "var_95": float(evt.var_95),
            "es_95": float(evt.es_95),
            "var_99": float(evt.var_99),
            "es_99": float(evt.es_99),
            "var_995": float(evt.var_995),
            "es_995": float(evt.es_995),
            "cond_var_99": float(evt.cond_var_99) if evt.cond_var_99 is not None else None,
            "cond_es_99": float(evt.cond_es_99) if evt.cond_es_99 is not None else None,
            "refresh_policy": evt.refresh_policy,
        }

    @staticmethod
    def _serialize_daily_row(row: pd.Series) -> dict[str, Any]:
        return {
            "date": pd.to_datetime(row["Date"]).date().isoformat(),
            "open": float(row["Open"]),
            "high": float(row["High"]),
            "low": float(row["Low"]),
            "close": float(row["Close"]),
            "volume": int(row["Volume"]),
            "simple_return": float(row["simple_return"]),
            "log_return": float(row["log_return"]),
            "neg_log_return": float(row["neg_log_return"]),
            "rolling_vol_20d": float(row["rolling_vol_20d"]),
            "ma_20": float(row["ma_20"]),
            "ma_50": float(row["ma_50"]),
        }

    def get_health(self) -> dict[str, Any]:
        ws_snap = self._ws_client.snapshot()
        with self._lock:
            latest_date = (
                pd.to_datetime(self._daily_features_df["Date"].iloc[-1]).date()
                if not self._daily_features_df.empty
                else None
            )
            return {
                "status": "ok",
                "timestamp_utc": _iso_utc(dt.datetime.now(dt.timezone.utc)),
                "model_artifacts": self._serialize_artifacts_status(),
                "websocket": self._serialize_ws_telemetry(ws_snap),
                "latest_closed_date": _iso_date(latest_date),
                "eod_status": self._last_eod_status,
            }

    def get_overview(self) -> dict[str, Any]:
        ws_snap = self._ws_client.snapshot()
        intraday_bar = aggregate_live_ticks_to_intraday_bar(ws_snap["ticks"])
        with self._lock:
            self._maybe_refresh_eod_locked()
            gate = self._evaluate_gate_and_predict_locked(
                streamed_symbol=ws_snap["symbol"],
                intraday_bar=intraday_bar,
            )
            latest_row = self._daily_features_df.iloc[-1]
            freshness = self._compute_freshness(
                self._last_prediction,
                gate.latest_closed_date,
                intraday_bar,
            )
            return {
                "timestamp_utc": _iso_utc(dt.datetime.now(dt.timezone.utc)),
                "sp500_latest": self._serialize_daily_row(latest_row),
                "prediction": self._serialize_prediction(self._last_prediction),
                "freshness": freshness,
                "gate": {
                    "ready": gate.ready,
                    "reason": gate.reason,
                    "latest_closed_date": _iso_date(gate.latest_closed_date),
                    "feature_columns": list(gate.feature_columns),
                    "window_size": int(gate.window_size),
                },
                "evt_risk": self._serialize_evt(self._evt_snapshot),
                "websocket": self._serialize_ws_telemetry(ws_snap),
                "intraday_bar": self._serialize_intraday_bar(intraday_bar),
                "model_artifacts": self._serialize_artifacts_status(),
                "eod_status": self._last_eod_status,
            }

    def get_market_history(
        self,
        range_key: str = "1Y",
        start_date: str | None = None,
        end_date: str | None = None,
        max_points: int = 1500,
    ) -> dict[str, Any]:
        ws_snap = self._ws_client.snapshot()
        intraday_bar = aggregate_live_ticks_to_intraday_bar(ws_snap["ticks"])
        with self._lock:
            self._maybe_refresh_eod_locked()
            df = self._daily_features_df.copy()
            latest_date = pd.to_datetime(df["Date"].iloc[-1]).date() if not df.empty else None

            norm_key = range_key.upper().strip()
            if start_date or end_date:
                if start_date:
                    df = df[df["Date"] >= pd.to_datetime(start_date)]
                if end_date:
                    df = df[df["Date"] <= pd.to_datetime(end_date)]
                norm_key = "CUSTOM"
            else:
                days = RANGE_DAYS_MAP.get(norm_key, 365)
                if days is not None and latest_date is not None:
                    cutoff = pd.Timestamp(latest_date - dt.timedelta(days=days))
                    df = df[df["Date"] >= cutoff]
                elif norm_key not in RANGE_DAYS_MAP:
                    norm_key = "1Y"
                    if latest_date is not None:
                        cutoff = pd.Timestamp(latest_date - dt.timedelta(days=365))
                        df = df[df["Date"] >= cutoff]

            if len(df) > max_points:
                step = max(1, len(df) // max_points)
                df = df.iloc[::step].copy()

            daily_points = [self._serialize_daily_row(row) for _, row in df.iterrows()]
            recent_ticks = [
                {
                    "symbol": t.symbol,
                    "price": float(t.price),
                    "volume": float(t.volume),
                    "timestamp_utc": _iso_utc(t.timestamp_utc) or "",
                    "timestamp_ny": t.timestamp_ny.isoformat(),
                    "provider": t.provider,
                }
                for t in ws_snap["ticks"][-300:]
            ]
            return {
                "range_key": norm_key,
                "total_points": len(daily_points),
                "latest_closed_date": _iso_date(latest_date),
                "daily": daily_points,
                "intraday_bar": self._serialize_intraday_bar(intraday_bar),
                "recent_ticks": recent_ticks,
                "websocket": self._serialize_ws_telemetry(ws_snap),
            }

    def get_lstm_prediction(self, observed_days: int = 252) -> dict[str, Any]:
        ws_snap = self._ws_client.snapshot()
        intraday_bar = aggregate_live_ticks_to_intraday_bar(ws_snap["ticks"])
        with self._lock:
            self._maybe_refresh_eod_locked()
            gate = self._evaluate_gate_and_predict_locked(
                streamed_symbol=ws_snap["symbol"],
                intraday_bar=intraday_bar,
            )
            freshness = self._compute_freshness(
                self._last_prediction,
                gate.latest_closed_date,
                intraday_bar,
            )
            obs_df = self._daily_features_df[["Date", "rolling_vol_20d"]].tail(max(10, min(observed_days, 2500)))
            observed = [
                {
                    "date": pd.to_datetime(row["Date"]).date().isoformat(),
                    "rolling_vol_20d": float(row["rolling_vol_20d"]),
                }
                for _, row in obs_df.iterrows()
            ]
            return {
                "model_artifacts": self._serialize_artifacts_status(),
                "gate": {
                    "ready": gate.ready,
                    "reason": gate.reason,
                    "latest_closed_date": _iso_date(gate.latest_closed_date),
                    "feature_columns": list(gate.feature_columns),
                    "window_size": int(gate.window_size),
                },
                "prediction": self._serialize_prediction(self._last_prediction),
                "freshness": freshness,
                "prediction_history": [
                    self._serialize_prediction(p) for p in self._prediction_history if p is not None
                ],
                "observed_volatility": observed,
                "feature_columns": list(FEATURE_COLS),
                "window_size": int(WINDOW),
            }

    def get_evt_risk(self) -> dict[str, Any]:
        with self._lock:
            self._maybe_refresh_eod_locked()
            losses = self._daily_features_df["neg_log_return"].dropna().to_numpy(dtype=np.float64)
            u = float(self._evt_snapshot.threshold_u)

            # Build empirical loss distribution histogram (focused on positive losses & tail)
            pos_losses = losses[losses > 0]
            if len(pos_losses) > 0:
                hi = float(np.quantile(pos_losses, 0.999))
                counts, edges = np.histogram(np.clip(pos_losses, 0.0, hi), bins=24)
                histogram = [
                    {
                        "bin_start": float(edges[i]),
                        "bin_end": float(edges[i + 1]),
                        "count": int(counts[i]),
                        "is_exceedance": bool(edges[i + 1] > u),
                    }
                    for i in range(len(counts))
                ]
            else:
                histogram = []

            exc_df = self._daily_features_df[self._daily_features_df["neg_log_return"] > u].copy()
            exc_df = exc_df.sort_values("neg_log_return", ascending=False).head(15)
            top_exc = [
                {
                    "date": pd.to_datetime(row["Date"]).date().isoformat(),
                    "neg_log_return": float(row["neg_log_return"]),
                    "exceedance": float(row["neg_log_return"] - u),
                    "close": float(row["Close"]),
                }
                for _, row in exc_df.iterrows()
            ]

            return {
                "evt_risk": self._serialize_evt(self._evt_snapshot),
                "prediction": self._serialize_prediction(self._last_prediction),
                "tail_histogram": histogram,
                "top_exceedances": top_exc,
            }

    def get_model_metrics(self) -> dict[str, Any]:
        with self._lock:
            artifact_names = [
                "lstm_vol_model.keras",
                "feature_scaler.pkl",
                "target_scaler.pkl",
            ]
            artifact_files = []
            for name in artifact_names:
                p = self.models_dir / name
                artifact_files.append({
                    "name": name,
                    "exists": p.exists(),
                    "size_bytes": int(p.stat().st_size) if p.exists() else None,
                })

            model = getattr(self._predictor, "_model", None)
            tgt_scaler = getattr(self._predictor, "_target_scaler", None)
            input_shape = list(getattr(model, "input_shape", [])) if model is not None else None
            output_shape = list(getattr(model, "output_shape", [])) if model is not None else None
            total_params = int(model.count_params()) if model is not None else None
            tgt_mean = float(tgt_scaler.mean_[0]) if tgt_scaler is not None and hasattr(tgt_scaler, "mean_") else None
            tgt_scale = float(tgt_scaler.scale_[0]) if tgt_scaler is not None and hasattr(tgt_scaler, "scale_") else None
            latest_date = (
                pd.to_datetime(self._daily_features_df["Date"].iloc[-1]).date()
                if not self._daily_features_df.empty
                else None
            )

            return {
                "model_artifacts": self._serialize_artifacts_status(),
                "artifact_files": artifact_files,
                "feature_columns": list(FEATURE_COLS),
                "target_column": TARGET_COL,
                "window_size": int(WINDOW),
                "input_shape": input_shape,
                "output_shape": output_shape,
                "total_parameters": total_params,
                "target_scaler_mean": tgt_mean,
                "target_scaler_scale": tgt_scale,
                "evaluation_metrics_available": False,
                "evaluation_metrics_note": (
                    "Aucun fichier de métriques d'évaluation hors-échantillon (RMSE/MAE/R²) n'est "
                    "sauvegardé dans `results/metrics/`. Seules les métadonnées vérifiées des artéfacts "
                    "et l'état d'inférence réel sont affichés (aucune métrique inventée)."
                ),
                "data_source": str(self.csv_path).replace("\\", "/"),
                "total_daily_observations": int(len(self._daily_features_df)),
                "latest_closed_date": _iso_date(latest_date),
            }

    def refresh_eod(self) -> dict[str, Any]:
        ws_snap = self._ws_client.snapshot()
        intraday_bar = aggregate_live_ticks_to_intraday_bar(ws_snap["ticks"])
        with self._lock:
            updated_df, added, eod_msg = fetch_completed_sp500_eod(self._daily_raw_df)
            self._last_eod_check_utc = dt.datetime.now(dt.timezone.utc)
            self._last_eod_status = eod_msg
            triggered_pred: PredictionResult | None = None
            if added > 0:
                self._daily_raw_df = updated_df
                self._daily_features_df = compute_training_features(updated_df)
                prev_pred = self._last_prediction
                self._evaluate_gate_and_predict_locked(
                    streamed_symbol=ws_snap["symbol"],
                    intraday_bar=intraday_bar,
                )
                if self._last_prediction is not None and self._last_prediction != prev_pred:
                    triggered_pred = self._last_prediction
                else:
                    self._evt_snapshot = compute_evt_risk(
                        self._daily_features_df,
                        threshold_quantile=0.95,
                        lstm_predicted_vol=self._last_prediction.predicted_vol_20d
                        if self._last_prediction
                        else None,
                    )
            latest_date = (
                pd.to_datetime(self._daily_features_df["Date"].iloc[-1]).date()
                if not self._daily_features_df.empty
                else None
            )
            return {
                "added_candles": int(added),
                "eod_status": eod_msg,
                "latest_closed_date": _iso_date(latest_date),
                "triggered_prediction": self._serialize_prediction(triggered_pred),
            }

    def get_live_ws_payload(self) -> dict[str, Any]:
        ws_snap = self._ws_client.snapshot()
        intraday_bar = aggregate_live_ticks_to_intraday_bar(ws_snap["ticks"])
        recent_ticks = [
            {
                "symbol": t.symbol,
                "price": float(t.price),
                "volume": float(t.volume),
                "timestamp_utc": _iso_utc(t.timestamp_utc) or "",
                "timestamp_ny": t.timestamp_ny.isoformat(),
                "provider": t.provider,
            }
            for t in ws_snap["ticks"][-100:]
        ]
        return {
            "timestamp_utc": _iso_utc(dt.datetime.now(dt.timezone.utc)),
            "websocket": self._serialize_ws_telemetry(ws_snap),
            "intraday_bar": self._serialize_intraday_bar(intraday_bar),
            "recent_ticks": recent_ticks,
        }
