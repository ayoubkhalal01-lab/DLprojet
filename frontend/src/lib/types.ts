export interface ModelArtifactsStatus {
  available: boolean;
  reason: string;
  model_path: string | null;
  feature_scaler_path: string | null;
  target_scaler_path: string | null;
}

export interface StreamTelemetry {
  status: string;
  provider: string;
  symbol: string;
  last_error: string | null;
  last_received_utc: string | null;
  connected_since_utc: string | null;
  reconnect_attempts: number;
  total_ticks: number;
}

export interface MarketTick {
  symbol: string;
  price: number;
  volume: number;
  timestamp_utc: string;
  timestamp_ny: string;
  provider: string;
}

export interface IntradayBar {
  date: string;
  symbol: string;
  provider: string;
  open: number;
  high: number;
  low: number;
  close: number;
  tick_volume_sum: number;
  tick_count: number;
  latest_timestamp_utc: string;
}

export interface PredictionResult {
  predicted_vol_20d: number;
  target_date: string;
  predicted_at_utc: string;
}

export interface GateStatus {
  ready: boolean;
  reason: string;
  latest_closed_date: string | null;
  feature_columns: string[];
  window_size: number;
}

export interface FreshnessStatus {
  label: string;
  detail: string;
}

export interface EVTRiskSnapshot {
  as_of_date: string;
  refreshed_at_utc: string;
  threshold_quantile: number;
  threshold_u: number;
  n_total: number;
  n_exceedances: number;
  xi: number;
  beta: number;
  var_95: number;
  es_95: number;
  var_99: number;
  es_99: number;
  var_995: number;
  es_995: number;
  cond_var_99: number | null;
  cond_es_99: number | null;
  refresh_policy: string;
}

export interface DailyPoint {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  simple_return: number;
  log_return: number;
  neg_log_return: number;
  rolling_vol_20d: number;
  ma_20: number;
  ma_50: number;
}

export interface HealthResponse {
  status: string;
  timestamp_utc: string;
  model_artifacts: ModelArtifactsStatus;
  websocket: StreamTelemetry;
  latest_closed_date: string | null;
  eod_status: string;
}

export interface OverviewResponse {
  timestamp_utc: string;
  sp500_latest: DailyPoint;
  prediction: PredictionResult | null;
  freshness: FreshnessStatus;
  gate: GateStatus;
  evt_risk: EVTRiskSnapshot;
  websocket: StreamTelemetry;
  intraday_bar: IntradayBar | null;
  model_artifacts: ModelArtifactsStatus;
  eod_status: string;
}

export interface MarketHistoryResponse {
  range_key: string;
  total_points: number;
  latest_closed_date: string | null;
  daily: DailyPoint[];
  intraday_bar: IntradayBar | null;
  recent_ticks: MarketTick[];
  websocket: StreamTelemetry;
}

export interface ObservedVolatilityPoint {
  date: string;
  rolling_vol_20d: number;
}

export interface LSTMPredictionResponse {
  model_artifacts: ModelArtifactsStatus;
  gate: GateStatus;
  prediction: PredictionResult | null;
  freshness: FreshnessStatus;
  prediction_history: PredictionResult[];
  observed_volatility: ObservedVolatilityPoint[];
  feature_columns: string[];
  window_size: number;
}

export interface TailHistogramBin {
  bin_start: number;
  bin_end: number;
  count: number;
  is_exceedance: boolean;
}

export interface TopExceedance {
  date: string;
  neg_log_return: number;
  exceedance: number;
  close: number;
}

export interface EVTRiskResponse {
  evt_risk: EVTRiskSnapshot;
  prediction: PredictionResult | null;
  tail_histogram: TailHistogramBin[];
  top_exceedances: TopExceedance[];
}

export interface ArtifactFileInfo {
  name: string;
  exists: boolean;
  size_bytes: number | null;
}

export interface ModelMetricsResponse {
  model_artifacts: ModelArtifactsStatus;
  artifact_files: ArtifactFileInfo[];
  feature_columns: string[];
  target_column: string;
  window_size: number;
  input_shape: Array<number | null> | null;
  output_shape: Array<number | null> | null;
  total_parameters: number | null;
  target_scaler_mean: number | null;
  target_scaler_scale: number | null;
  evaluation_metrics_available: boolean;
  evaluation_metrics_note: string;
  data_source: string;
  total_daily_observations: number;
  latest_closed_date: string | null;
}

export interface LiveWsPayload {
  timestamp_utc: string;
  websocket: StreamTelemetry;
  intraday_bar: IntradayBar | null;
  recent_ticks: MarketTick[];
}
