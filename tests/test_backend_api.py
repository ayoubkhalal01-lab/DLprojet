"""Backend FastAPI tests: endpoints, missing artifacts/keys, auth protection, WS, and concurrency."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.main import create_app
from backend.service import RiskMonitorService
from src.streaming.ws_client import MarketTick, MarketWebSocketClient


class TestBackendAPI(unittest.TestCase):
    def _make_service(
        self,
        models_dir: str = "models",
        ws_client: MarketWebSocketClient | None = None,
    ) -> RiskMonitorService:
        client = ws_client or MarketWebSocketClient(provider="finnhub", symbol="SPY", api_key="")
        return RiskMonitorService(
            csv_path="data/raw/sp500_daily_1985_2026.csv",
            models_dir=models_dir,
            auto_fetch_eod=False,
            start_ws=False,
            ws_client=client,
        )

    def test_rest_endpoints_with_real_artifacts_and_missing_api_key(self) -> None:
        svc = self._make_service()
        app = create_app(service=svc)

        with TestClient(app) as client:
            health = client.get("/api/health")
            self.assertEqual(health.status_code, 200)
            h_json = health.json()
            self.assertEqual(h_json["status"], "ok")
            self.assertTrue(h_json["model_artifacts"]["available"])
            self.assertEqual(h_json["websocket"]["status"], "NO_API_KEY")

            overview = client.get("/api/overview")
            self.assertEqual(overview.status_code, 200)
            ov = overview.json()
            self.assertIsNotNone(ov["prediction"])
            self.assertGreater(ov["prediction"]["predicted_vol_20d"], 0.0)
            self.assertIsNotNone(ov["evt_risk"]["cond_var_99"])
            self.assertIsNone(ov["intraday_bar"])

            history = client.get("/api/market/history?range=3M")
            self.assertEqual(history.status_code, 200)
            hist = history.json()
            self.assertEqual(hist["range_key"], "3M")
            self.assertGreater(len(hist["daily"]), 10)
            self.assertEqual(hist["recent_ticks"], [])

            lstm = client.get("/api/lstm/prediction")
            self.assertEqual(lstm.status_code, 200)
            l_json = lstm.json()
            self.assertEqual(l_json["feature_columns"], ["log_return", "rolling_vol_20d", "ma_20", "ma_50", "Volume"])
            self.assertEqual(l_json["window_size"], 60)
            self.assertEqual(len(l_json["prediction_history"]), 1)

            evt = client.get("/api/evt/risk")
            self.assertEqual(evt.status_code, 200)
            e_json = evt.json()
            self.assertGreater(e_json["evt_risk"]["var_99"], e_json["evt_risk"]["var_95"])
            self.assertGreater(e_json["evt_risk"]["es_99"], e_json["evt_risk"]["var_99"])
            self.assertGreater(len(e_json["tail_histogram"]), 0)

            metrics = client.get("/api/model/metrics")
            self.assertEqual(metrics.status_code, 200)
            m_json = metrics.json()
            self.assertFalse(m_json["evaluation_metrics_available"])
            self.assertEqual(m_json["input_shape"], [None, 60, 5])
            self.assertGreater(m_json["total_parameters"], 0)

    def test_missing_model_artifacts_never_fabricates_predictions(self) -> None:
        svc = self._make_service(models_dir="non_existent_models_dir")
        app = create_app(service=svc)

        with TestClient(app) as client:
            overview = client.get("/api/overview")
            self.assertEqual(overview.status_code, 200)
            ov = overview.json()
            self.assertFalse(ov["model_artifacts"]["available"])
            self.assertIsNone(ov["prediction"])
            self.assertEqual(ov["freshness"]["label"], "NO PREDICTION")
            self.assertIsNone(ov["evt_risk"]["cond_var_99"])
            self.assertIsNone(ov["evt_risk"]["cond_es_99"])

            lstm = client.get("/api/lstm/prediction")
            self.assertEqual(lstm.status_code, 200)
            self.assertEqual(lstm.json()["prediction_history"], [])

    def test_eod_refresh_endpoint_auth_and_disabled_by_default(self) -> None:
        svc = self._make_service()
        app = create_app(service=svc)

        with TestClient(app) as client:
            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("EOD_REFRESH_TOKEN", None)
                disabled = client.post("/api/market/refresh-eod")
                self.assertEqual(disabled.status_code, 503)

            with patch.dict(os.environ, {"EOD_REFRESH_TOKEN": "super-secret-token"}, clear=False):
                unauth = client.post("/api/market/refresh-eod")
                self.assertEqual(unauth.status_code, 401)

                wrong = client.post("/api/market/refresh-eod", headers={"X-Admin-Token": "wrong"})
                self.assertEqual(wrong.status_code, 401)

                with patch("backend.service.fetch_completed_sp500_eod", return_value=(svc._daily_raw_df, 0, "up-to-date")):
                    ok = client.post(
                        "/api/market/refresh-eod",
                        headers={"X-Admin-Token": "super-secret-token"},
                    )
                    self.assertEqual(ok.status_code, 200)
                    self.assertEqual(ok.json()["added_candles"], 0)

    def test_websocket_market_endpoint_streams_honest_state_and_ticks(self) -> None:
        ws_client = MarketWebSocketClient(provider="finnhub", symbol="SPY", api_key="")
        ws_client._state.ticks.append(
            MarketTick(
                symbol="SPY",
                price=598.42,
                volume=150.0,
                timestamp_utc=dt.datetime(2026, 12, 4, 15, 30, tzinfo=dt.timezone.utc),
                provider="finnhub",
            )
        )
        ws_client._state.total_ticks = 1
        svc = self._make_service(ws_client=ws_client)
        app = create_app(service=svc)

        with TestClient(app) as client:
            with client.websocket_connect("/ws/market") as ws:
                payload = ws.receive_json()
                self.assertEqual(payload["websocket"]["status"], "NO_API_KEY")
                self.assertEqual(payload["websocket"]["total_ticks"], 1)
                self.assertEqual(payload["intraday_bar"]["close"], 598.42)
                self.assertEqual(len(payload["recent_ticks"]), 1)

    def test_concurrent_service_access_is_thread_safe(self) -> None:
        svc = self._make_service()

        def worker(idx: int) -> tuple[str, float]:
            ov = svc.get_overview()
            evt = svc.get_evt_risk()
            lstm = svc.get_lstm_prediction(observed_days=60)
            hist = svc.get_market_history(range_key="1M")
            assert len(hist["daily"]) > 0
            assert len(lstm["observed_volatility"]) == 60
            return ov["sp500_latest"]["date"], evt["evt_risk"]["var_99"]

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(worker, range(16)))

        self.assertEqual(len(results), 16)
        dates = {r[0] for r in results}
        vars_99 = {r[1] for r in results}
        self.assertEqual(len(dates), 1)
        self.assertEqual(len(vars_99), 1)

    def test_on_demand_ws_lifecycle_and_multiple_clients(self) -> None:
        ws_client = MarketWebSocketClient(provider="finnhub", symbol="SPY", api_key="test-key")
        svc = self._make_service(ws_client=ws_client)
        app = create_app(service=svc)

        start_calls = 0
        stop_calls = 0

        def fake_start() -> None:
            nonlocal start_calls
            start_calls += 1
            ws_client._state.status = "CONNECTED"

        def fake_stop() -> None:
            nonlocal stop_calls
            stop_calls += 1
            ws_client._state.status = "DISCONNECTED"

        with patch.object(ws_client, "start", side_effect=fake_start), patch.object(
            ws_client, "stop", side_effect=fake_stop
        ):
            with TestClient(app) as client:
                # Boot with start_ws=False does not start upstream WS prematurely
                self.assertEqual(start_calls, 0)

                with client.websocket_connect("/ws/market") as ws1:
                    p1 = ws1.receive_json()
                    self.assertEqual(p1["websocket"]["status"], "CONNECTED")
                    self.assertEqual(start_calls, 1)

                    with client.websocket_connect("/ws/market") as ws2:
                        p2 = ws2.receive_json()
                        self.assertEqual(p2["websocket"]["status"], "CONNECTED")
                        self.assertEqual(svc._ws_subscribers, 2)
                        # Still only stopped when last client disconnects
                        self.assertEqual(stop_calls, 0)

                    # ws2 disconnected, ws1 still active -> do not stop upstream yet
                    self.assertEqual(svc._ws_subscribers, 1)
                    self.assertEqual(stop_calls, 0)

                # Both clients disconnected -> idle on-demand WS is stopped
                self.assertEqual(svc._ws_subscribers, 0)
                self.assertEqual(stop_calls, 1)

    def test_ws_upstream_connection_failure_sanitizes_key(self) -> None:
        import time

        secret = "finnhub-secret-xyz"
        ws_client = MarketWebSocketClient(
            provider="finnhub",
            symbol="SPY",
            api_key=secret,
            base_backoff_sec=0.05,
            max_backoff_sec=0.1,
        )
        svc = self._make_service(ws_client=ws_client)
        app = create_app(service=svc)

        def fail_connect(*args, **kwargs):
            raise ConnectionError(f"handshake failed for token={secret}")

        with patch("src.streaming.ws_client.websockets.connect", side_effect=fail_connect):
            with TestClient(app) as client:
                with client.websocket_connect("/ws/market") as ws:
                    payload = ws.receive_json()
                    for _ in range(3):
                        if payload["websocket"]["status"] == "RECONNECTING":
                            break
                        payload = ws.receive_json()
                    self.assertEqual(payload["websocket"]["status"], "RECONNECTING")
                    err = payload["websocket"]["last_error"] or ""
                    self.assertIn("Simulated" if "Simulated" in err else "handshake failed", err)
                    self.assertNotIn(secret, err)


if __name__ == "__main__":
    unittest.main()
