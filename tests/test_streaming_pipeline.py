"""Tests for live WebSocket streaming, ^GSPC EOD merge, daily-bar LSTM gate, EVT risk, and Render config."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
import time
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from src.data.preprocessing import (
    FEATURE_COLS,
    WINDOW,
    aggregate_live_ticks_to_intraday_bar,
    compute_training_features,
    load_daily_history,
    merge_completed_eod_candles,
    verify_and_build_model_window,
)
from src.models.evt_risk import compute_evt_risk
from src.models.inference import LSTMVolatilityPredictor
from src.streaming.ws_client import MarketTick, MarketWebSocketClient


NY_TZ = ZoneInfo("America/New_York")


class TestStreamingPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.raw_df = load_daily_history("data/raw/sp500_daily_1985_2026.csv")
        cls.feat_df = compute_training_features(cls.raw_df)

    def test_exact_feature_definitions_and_window(self) -> None:
        self.assertEqual(FEATURE_COLS, ["log_return", "rolling_vol_20d", "ma_20", "ma_50", "Volume"])
        self.assertEqual(WINDOW, 60)
        for col in FEATURE_COLS:
            self.assertIn(col, self.feat_df.columns)
        self.assertEqual(int(self.feat_df[FEATURE_COLS].isna().sum().sum()), 0)

    def test_eod_merge_validation_and_duplicate_prevention(self) -> None:
        last_date = pd.to_datetime(self.raw_df["Date"].iloc[-1]).date()
        # Next Monday/weekday after last_date
        next_weekday = last_date + dt.timedelta(days=3)
        while next_weekday.weekday() >= 5:
            next_weekday += dt.timedelta(days=1)

        # Candidate includes: duplicate last_date, a weekend date, and next_weekday
        weekend_date = last_date + dt.timedelta(days=(5 - last_date.weekday()) % 7)
        cand = pd.DataFrame([
            {"Date": pd.Timestamp(last_date), "Open": 6000.0, "High": 6010.0, "Low": 5990.0, "Close": 6005.0, "Volume": 4_000_000_000},
            {"Date": pd.Timestamp(weekend_date), "Open": 6000.0, "High": 6010.0, "Low": 5990.0, "Close": 6005.0, "Volume": 4_000_000_000},
            {"Date": pd.Timestamp(next_weekday), "Open": 6010.0, "High": 6030.0, "Low": 6000.0, "Close": 6025.0, "Volume": 4_100_000_000},
        ])

        # Before 16:15 ET on next_weekday -> unfinished intraday candle must be rejected
        before_close = dt.datetime(next_weekday.year, next_weekday.month, next_weekday.day, 14, 0, tzinfo=NY_TZ)
        merged_before, added_before, _ = merge_completed_eod_candles(self.raw_df, cand, now_ny=before_close)
        self.assertEqual(added_before, 0)
        self.assertEqual(len(merged_before), len(self.raw_df))

        # After 16:15 ET on next_weekday -> only next_weekday is added (duplicate & weekend excluded)
        after_close = dt.datetime(next_weekday.year, next_weekday.month, next_weekday.day, 16, 20, tzinfo=NY_TZ)
        merged_after, added_after, _ = merge_completed_eod_candles(self.raw_df, cand, now_ny=after_close)
        self.assertEqual(added_after, 1)
        self.assertEqual(len(merged_after), len(self.raw_df) + 1)
        self.assertEqual(pd.to_datetime(merged_after["Date"].iloc[-1]).date(), next_weekday)

    def test_gate_triggers_on_new_closed_daily_bar_and_blocks_intraday_repeats(self) -> None:
        gate_ok = verify_and_build_model_window(
            daily_features_df=self.feat_df,
            last_predicted_date=None,
            streamed_symbol="SPY",
            intraday_bar=None,
        )
        self.assertTrue(gate_ok.ready)
        self.assertIsNotNone(gate_ok.X_window_raw)
        self.assertEqual(gate_ok.X_window_raw.shape, (WINDOW, len(FEATURE_COLS)))

        latest_date = gate_ok.latest_closed_date
        assert latest_date is not None
        next_day = latest_date + dt.timedelta(days=1)
        intraday_now = dt.datetime(next_day.year, next_day.month, next_day.day, 11, 30, tzinfo=NY_TZ)
        tick = MarketTick(
            symbol="SPY",
            price=605.25,
            volume=100.0,
            timestamp_utc=intraday_now.astimezone(dt.timezone.utc),
            provider="finnhub",
        )
        intraday_bar = aggregate_live_ticks_to_intraday_bar([tick])

        gate_blocked = verify_and_build_model_window(
            daily_features_df=self.feat_df,
            last_predicted_date=latest_date,
            streamed_symbol="SPY",
            intraday_bar=intraday_bar,
            now_ny=intraday_now,
        )
        self.assertFalse(gate_blocked.ready)
        self.assertIsNone(gate_blocked.X_window_raw)

    def test_ws_client_no_api_key_and_message_parsing(self) -> None:
        client = MarketWebSocketClient(provider="finnhub", symbol="SPY", api_key="")
        client.start()
        snap = client.snapshot()
        self.assertEqual(snap["status"], "NO_API_KEY")
        self.assertEqual(snap["total_ticks"], 0)

        finnhub_msg = json.dumps({
            "type": "trade",
            "data": [{"s": "SPY", "p": 601.5, "t": 1700000000000, "v": 25}],
        })
        ticks = client._parse_finnhub(finnhub_msg)
        self.assertEqual(len(ticks), 1)
        self.assertEqual(ticks[0].price, 601.5)
        self.assertEqual(ticks[0].volume, 25.0)

        alpaca_msg = json.dumps([
            {"T": "t", "S": "SPY", "p": 602.1, "s": 10, "t": "2026-12-14T14:30:00Z"}
        ])
        alpaca_ticks = client._parse_alpaca(alpaca_msg)
        self.assertEqual(len(alpaca_ticks), 1)
        self.assertEqual(alpaca_ticks[0].price, 602.1)

    def test_ws_client_auto_reconnect_on_connection_error(self) -> None:
        client = MarketWebSocketClient(
            provider="finnhub",
            symbol="SPY",
            api_key="dummy-key",
            base_backoff_sec=0.1,
            max_backoff_sec=0.2,
        )

        def failing_connect(*args, **kwargs):
            raise ConnectionError("Simulated socket drop")

        with patch("src.streaming.ws_client.websockets.connect", side_effect=failing_connect):
            client.start()
            time.sleep(0.35)
            snap = client.snapshot()
            client.stop()

        self.assertGreaterEqual(snap["reconnect_attempts"], 1)
        self.assertIn("Simulated socket drop", snap["last_error"] or "")

    def test_evt_risk_unconditional_and_conditional(self) -> None:
        evt_uncond = compute_evt_risk(self.feat_df, threshold_quantile=0.95, lstm_predicted_vol=None)
        self.assertGreater(evt_uncond.var_99, evt_uncond.var_95)
        self.assertGreater(evt_uncond.es_99, evt_uncond.var_99)
        self.assertIsNone(evt_uncond.cond_var_99)
        self.assertIsNone(evt_uncond.cond_es_99)

        evt_cond = compute_evt_risk(self.feat_df, threshold_quantile=0.95, lstm_predicted_vol=0.015)
        self.assertIsNotNone(evt_cond.cond_var_99)
        self.assertIsNotNone(evt_cond.cond_es_99)

    def test_predictor_does_not_fabricate_when_artifacts_missing(self) -> None:
        predictor = LSTMVolatilityPredictor(models_dir="non_existent_models_dir")
        self.assertFalse(predictor.status.available)
        with self.assertRaises(RuntimeError):
            predictor.predict(np.zeros((WINDOW, len(FEATURE_COLS))), dt.date(2026, 12, 4))

    def test_real_artifacts_inference_if_present(self) -> None:
        models_dir = Path("models")
        has_artifacts = (
            (models_dir / "lstm_vol_model.keras").exists()
            and (models_dir / "feature_scaler.pkl").exists()
            and (models_dir / "target_scaler.pkl").exists()
        )
        if not has_artifacts:
            self.skipTest("Trained artifacts not yet placed in models/ (exported from Colab).")

        predictor = LSTMVolatilityPredictor(models_dir=models_dir)
        if not predictor.status.available:
            self.skipTest(f"Predictor runtime unavailable: {predictor.status.reason}")

        gate = verify_and_build_model_window(self.feat_df, last_predicted_date=None)
        self.assertTrue(gate.ready)
        assert gate.X_window_raw is not None and gate.latest_closed_date is not None
        res = predictor.predict(gate.X_window_raw, gate.latest_closed_date)
        self.assertGreater(res.predicted_vol_20d, 0.0)
        self.assertLess(res.predicted_vol_20d, 0.5)

    def test_render_deployment_and_healthcheck_files(self) -> None:
        render_yaml = Path("render.yaml").read_text(encoding="utf-8")
        self.assertIn("healthCheckPath: /_stcore/health", render_yaml)
        self.assertIn("streamlit run app.py", render_yaml)
        self.assertTrue(Path(".streamlit/config.toml").exists())
        self.assertTrue(Path(".python-version").exists())


if __name__ == "__main__":
    unittest.main()
