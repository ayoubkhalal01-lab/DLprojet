"""Pydantic response schemas for the LSTM + EVT Financial Risk API."""

from __future__ import annotations

from pydantic import BaseModel


class ModelArtifactsSchema(BaseModel):
    available: bool
    reason: str
    model_path: str | None = None
    feature_scaler_path: str | None = None
    target_scaler_path: str | None = None


class StreamTelemetrySchema(BaseModel):
    status: str
    provider: str
    symbol: str
    last_error: str | None = None
    last_received_utc: str | None = None
    connected_since_utc: str | None = None
    reconnect_attempts: int
    total_ticks: int


class MarketTickSchema(BaseModel):
    symbol: str
    price: float
    volume: float
    timestamp_utc: str
    timestamp_ny: str
    provider: str


class IntradayBarSchema(BaseModel):
    date: str
    symbol: str
    provider: str
    open: float
    high: float
    low: float
    close: float
    tick_volume_sum: float
    tick_count: int
    latest_timestamp_utc: str


class HealthResponse(BaseModel):
    status: str
    timestamp_utc: str
    model_artifacts: ModelArtifactsSchema
    websocket: StreamTelemetrySchema
    latest_closed_date: str | None = None
    eod_status: str


class PredictionSchema(BaseModel):
    predicted_vol_20d: float
    target_date: str
    predicted_at_utc: str


class GateStatusSchema(BaseModel):
    ready: bool
    reason: str
    latest_closed_date: str | None = None
    feature_columns: list[str]
    window_size: int


class FreshnessSchema(BaseModel):
    label: str
    detail: str


class EVTRiskSchema(BaseModel):
    as_of_date: str
    refreshed_at_utc: str
    threshold_quantile: float
    threshold_u: float
    n_total: int
    n_exceedances: int
    xi: float
    beta: float
    var_95: float
    es_95: float
    var_99: float
    es_99: float
    var_995: float
    es_995: float
    cond_var_99: float | None = None
    cond_es_99: float | None = None
    refresh_policy: str


class DailyPointSchema(BaseModel):
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: int
    simple_return: float
    log_return: float
    neg_log_return: float
    rolling_vol_20d: float
    ma_20: float
    ma_50: float


class OverviewResponse(BaseModel):
    timestamp_utc: str
    sp500_latest: DailyPointSchema
    prediction: PredictionSchema | None = None
    freshness: FreshnessSchema
    gate: GateStatusSchema
    evt_risk: EVTRiskSchema
    websocket: StreamTelemetrySchema
    intraday_bar: IntradayBarSchema | None = None
    model_artifacts: ModelArtifactsSchema
    eod_status: str


class MarketHistoryResponse(BaseModel):
    range_key: str
    total_points: int
    latest_closed_date: str | None = None
    daily: list[DailyPointSchema]
    intraday_bar: IntradayBarSchema | None = None
    recent_ticks: list[MarketTickSchema]
    websocket: StreamTelemetrySchema


class ObservedVolatilityPointSchema(BaseModel):
    date: str
    rolling_vol_20d: float


class LSTMPredictionResponse(BaseModel):
    model_artifacts: ModelArtifactsSchema
    gate: GateStatusSchema
    prediction: PredictionSchema | None = None
    freshness: FreshnessSchema
    prediction_history: list[PredictionSchema]
    observed_volatility: list[ObservedVolatilityPointSchema]
    feature_columns: list[str]
    window_size: int


class TailHistogramBinSchema(BaseModel):
    bin_start: float
    bin_end: float
    count: int
    is_exceedance: bool


class EVTRiskResponse(BaseModel):
    evt_risk: EVTRiskSchema
    prediction: PredictionSchema | None = None
    tail_histogram: list[TailHistogramBinSchema]
    top_exceedances: list[dict[str, float | str]]


class ArtifactFileInfoSchema(BaseModel):
    name: str
    exists: bool
    size_bytes: int | None = None


class ModelMetricsResponse(BaseModel):
    model_artifacts: ModelArtifactsSchema
    artifact_files: list[ArtifactFileInfoSchema]
    feature_columns: list[str]
    target_column: str
    window_size: int
    input_shape: list[int | None] | None = None
    output_shape: list[int | None] | None = None
    total_parameters: int | None = None
    target_scaler_mean: float | None = None
    target_scaler_scale: float | None = None
    evaluation_metrics_available: bool
    evaluation_metrics_note: str
    data_source: str
    total_daily_observations: int
    latest_closed_date: str | None = None


class EODRefreshResponse(BaseModel):
    added_candles: int
    eod_status: str
    latest_closed_date: str | None = None
    triggered_prediction: PredictionSchema | None = None
