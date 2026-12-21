"""FastAPI application exposing the S&P 500 LSTM + EVT Risk Monitor API."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import hmac
import os
import threading
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from fastapi.middleware.cors import CORSMiddleware

from backend.schemas import (
    EODRefreshResponse,
    EVTRiskResponse,
    HealthResponse,
    LSTMPredictionResponse,
    MarketHistoryResponse,
    ModelMetricsResponse,
    OverviewResponse,
)
from backend.service import RiskMonitorService


def _get_cors_origins() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
    origins = [o.strip() for o in raw.split(",") if o.strip()]
    vercel_url = os.getenv("VERCEL_URL", "").strip()
    if vercel_url:
        origins.append(f"https://{vercel_url}")
    return origins or ["http://localhost:3000"]


def _require_eod_admin_token(
    authorization: str | None = Header(default=None),
    x_admin_token: str | None = Header(default=None),
) -> None:
    """Require EOD_REFRESH_TOKEN for manual EOD refresh; disable endpoint if unconfigured."""
    expected = os.getenv("EOD_REFRESH_TOKEN", "").strip()
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Manual EOD refresh endpoint is disabled (EOD_REFRESH_TOKEN not configured on server).",
        )
    provided = (x_admin_token or "").strip()
    if not provided and authorization and authorization.lower().startswith("bearer "):
        provided = authorization[7:].strip()
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing admin token for EOD refresh.",
        )


_service_lock = threading.Lock()


def create_app(service: RiskMonitorService | None = None) -> FastAPI:
    """Application factory enabling clean dependency injection for tests and production."""

    def _get_or_init_service(target_app: FastAPI) -> RiskMonitorService:
        svc = getattr(target_app.state, "risk_service", None)
        if svc is not None:
            return svc
        with _service_lock:
            svc = getattr(target_app.state, "risk_service", None)
            if svc is None:
                is_vercel = os.getenv("VERCEL") == "1"
                svc = service or RiskMonitorService(start_ws=not is_vercel)
                target_app.state.risk_service = svc
            return svc

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        svc = _get_or_init_service(app)
        svc.start()
        try:
            yield
        finally:
            svc.stop()

    app = FastAPI(
        title="S&P 500 LSTM + EVT Risk Monitor API",
        version="1.0.0",
        description="Real-time SPY WebSocket telemetry + strictly gated daily ^GSPC LSTM & EVT risk API.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_get_cors_origins(),
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Admin-Token"],
    )

    def get_service() -> RiskMonitorService:
        return _get_or_init_service(app)

    @app.get("/api/health", response_model=HealthResponse)
    def api_health(svc: RiskMonitorService = Depends(get_service)) -> dict[str, Any]:
        return svc.get_health()

    @app.get("/api/overview", response_model=OverviewResponse)
    def api_overview(svc: RiskMonitorService = Depends(get_service)) -> dict[str, Any]:
        return svc.get_overview()

    @app.get("/api/market/history", response_model=MarketHistoryResponse)
    def api_market_history(
        range: str = Query(default="1Y", alias="range"),
        start: str | None = Query(default=None),
        end: str | None = Query(default=None),
        max_points: int = Query(default=1500, ge=10, le=5000),
        svc: RiskMonitorService = Depends(get_service),
    ) -> dict[str, Any]:
        return svc.get_market_history(
            range_key=range,
            start_date=start,
            end_date=end,
            max_points=max_points,
        )

    @app.post(
        "/api/market/refresh-eod",
        response_model=EODRefreshResponse,
        dependencies=[Depends(_require_eod_admin_token)],
    )
    def api_refresh_eod(svc: RiskMonitorService = Depends(get_service)) -> dict[str, Any]:
        return svc.refresh_eod()

    @app.get("/api/lstm/prediction", response_model=LSTMPredictionResponse)
    def api_lstm_prediction(
        observed_days: int = Query(default=252, ge=30, le=2500),
        svc: RiskMonitorService = Depends(get_service),
    ) -> dict[str, Any]:
        return svc.get_lstm_prediction(observed_days=observed_days)

    @app.get("/api/evt/risk", response_model=EVTRiskResponse)
    def api_evt_risk(svc: RiskMonitorService = Depends(get_service)) -> dict[str, Any]:
        return svc.get_evt_risk()

    @app.get("/api/model/metrics", response_model=ModelMetricsResponse)
    def api_model_metrics(svc: RiskMonitorService = Depends(get_service)) -> dict[str, Any]:
        return svc.get_model_metrics()

    @app.websocket("/ws/market")
    async def ws_market(websocket: WebSocket) -> None:
        svc: RiskMonitorService = _get_or_init_service(websocket.app)
        await websocket.accept()
        svc.register_ws_subscriber()
        try:
            while True:
                await websocket.send_json(svc.get_live_ws_payload())
                await asyncio.sleep(1.0)
        except WebSocketDisconnect:
            return
        except Exception:
            return
        finally:
            svc.unregister_ws_subscriber()

    return app


app = create_app()
