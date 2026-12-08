"""S&P 500 (^GSPC) data extraction, quality auditing, cleaning, and feature engineering.

Designed for downstream financial extreme risk modeling using:
- Long Short-Term Memory (LSTM) sequence models
- Extreme Value Theory (EVT: Peaks Over Threshold / Generalized Pareto Distribution)
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests
from scipy import stats

NY_TZ = ZoneInfo("America/New_York")
YAHOO_CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC"
OHLC_COLS = ["Open", "High", "Low", "Close"]
NUMERIC_COLS = ["Open", "High", "Low", "Close", "Volume"]

# Chronological split boundaries (zero look-ahead leakage)
TRAIN_END_DATE = "2014-12-31"
VAL_END_DATE = "2020-12-31"


def fetch_sp500_yahoo(
    start_date: str = "1985-01-01",
    end_date: str | None = None,
    timeout: int = 20,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Fetch daily S&P 500 (^GSPC) OHLCV bars from Yahoo Finance chart API.

    Parameters
    ----------
    start_date : str
        Inclusive start date (YYYY-MM-DD).
    end_date : str | None
        Exclusive end date (YYYY-MM-DD). Defaults to tomorrow UTC so today's
        session is included if available.
    timeout : int
        HTTP request timeout in seconds.

    Returns
    -------
    tuple[pd.DataFrame, dict[str, Any]]
        DataFrame with columns [Date, Open, High, Low, Close, Volume] and
        Yahoo metadata dict.
    """
    start_ts = int(
        dt.datetime.strptime(start_date, "%Y-%m-%d")
        .replace(tzinfo=dt.timezone.utc)
        .timestamp()
    )
    if end_date is None:
        end_dt = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)
    else:
        end_dt = dt.datetime.strptime(end_date, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc)
    end_ts = int(end_dt.timestamp())

    resp = requests.get(
        YAHOO_CHART_URL,
        params={"period1": start_ts, "period2": end_ts, "interval": "1d"},
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=timeout,
    )
    resp.raise_for_status()
    payload = resp.json()
    results = payload.get("chart", {}).get("result")
    if not results:
        raise ValueError(f"Empty Yahoo Finance response: {payload.get('chart', {}).get('error')}")

    result = results[0]
    meta = result.get("meta", {})
    timestamps = result.get("timestamp", [])
    quote = result.get("indicators", {}).get("quote", [{}])[0]

    dates = [
        dt.datetime.fromtimestamp(ts, tz=NY_TZ).strftime("%Y-%m-%d")
        for ts in timestamps
    ]
    df = pd.DataFrame(
        {
            "Date": dates,
            "Open": quote.get("open"),
            "High": quote.get("high"),
            "Low": quote.get("low"),
            "Close": quote.get("close"),
            "Volume": quote.get("volume"),
        }
    )
    df["Date"] = pd.to_datetime(df["Date"])
    df = df.sort_values("Date").reset_index(drop=True)
    return df, meta


def load_raw_csv(path: str | Path) -> pd.DataFrame:
    """Load a raw S&P 500 CSV file and standardize column order and dtypes."""
    df = pd.read_csv(path)
    df["Date"] = pd.to_datetime(df["Date"])
    expected = ["Date", "Open", "High", "Low", "Close", "Volume"]
    missing = [c for c in expected if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns in {path}: {missing}")
    df = df[expected].sort_values("Date").reset_index(drop=True)
    return df


def is_last_bar_incomplete(df: pd.DataFrame, meta: dict[str, Any] | None = None) -> bool:
    """Check whether the final row represents an active (incomplete) intraday session."""
    if df.empty:
        return False

    last_date = pd.Timestamp(df["Date"].iloc[-1]).date()

    if meta and "regularMarketTime" in meta:
        mkt_dt = dt.datetime.fromtimestamp(meta["regularMarketTime"], tz=NY_TZ)
        regular_period = meta.get("currentTradingPeriod", {}).get("regular", {})
        reg_end = regular_period.get("end")
        if reg_end is not None:
            reg_end_dt = dt.datetime.fromtimestamp(reg_end, tz=NY_TZ)
            if last_date == mkt_dt.date() and mkt_dt < reg_end_dt:
                return True
        # Fallback if regular period end is missing: NY market closes at 16:00 ET
        if last_date == mkt_dt.date() and (mkt_dt.hour, mkt_dt.minute) < (16, 15):
            return True
    else:
        now_ny = dt.datetime.now(tz=NY_TZ)
        if last_date == now_ny.date() and (now_ny.hour, now_ny.minute) < (16, 15):
            return True

    return False


def audit_raw_data(df: pd.DataFrame, meta: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run a comprehensive data quality audit on raw S&P 500 OHLCV data."""
    work = df.copy()
    work["Date"] = pd.to_datetime(work["Date"])
    work = work.sort_values("Date").reset_index(drop=True)

    null_counts = {col: int(work[col].isna().sum()) for col in ["Date", *NUMERIC_COLS]}
    dup_dates = int(work["Date"].duplicated().sum())
    dup_rows = int(work.duplicated().sum())
    weekend_rows = int((work["Date"].dt.dayofweek >= 5).sum())

    non_pos_prices = {col: int((work[col] <= 0).sum()) for col in OHLC_COLS}
    zero_vol_dates = work.loc[work["Volume"] == 0, "Date"].dt.strftime("%Y-%m-%d").tolist()
    neg_vol_count = int((work["Volume"] < 0).sum())

    ohlc_violations = int(
        (
            (work["High"] < work["Low"])
            | (work["High"] < work["Open"])
            | (work["High"] < work["Close"])
            | (work["Low"] > work["Open"])
            | (work["Low"] > work["Close"])
        ).sum()
    )

    incomplete_last = is_last_bar_incomplete(work, meta)
    last_bar_info = {
        "date": work["Date"].iloc[-1].strftime("%Y-%m-%d"),
        "close": float(work["Close"].iloc[-1]),
        "volume": int(work["Volume"].iloc[-1]),
        "is_incomplete_intraday": incomplete_last,
    }

    return {
        "row_count": int(len(work)),
        "date_min": work["Date"].min().strftime("%Y-%m-%d"),
        "date_max": work["Date"].max().strftime("%Y-%m-%d"),
        "is_monotonic_increasing": bool(work["Date"].is_monotonic_increasing),
        "null_counts": null_counts,
        "duplicate_dates": dup_dates,
        "duplicate_rows": dup_rows,
        "weekend_rows": weekend_rows,
        "non_positive_prices": non_pos_prices,
        "zero_volume_count": len(zero_vol_dates),
        "zero_volume_dates": zero_vol_dates,
        "negative_volume_count": neg_vol_count,
        "ohlc_invariant_violations": ohlc_violations,
        "last_bar": last_bar_info,
    }


def clean_sp500_eod(
    df: pd.DataFrame,
    meta: dict[str, Any] | None = None,
    drop_incomplete_today: bool = True,
    volume_lookback: int = 20,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clean raw S&P 500 OHLCV data without introducing look-ahead bias.

    - Deduplicates by Date and sorts chronologically.
    - Drops any incomplete intraday bar at the tail if `drop_incomplete_today=True`.
    - Validates strictly positive OHLC prices and OHLC ordering invariants.
    - Causally imputes zero/negative Volume using the trailing median of
      positive volumes over `volume_lookback` prior trading days, and sets
      `is_volume_imputed = 1`.
    - Preserves all genuine extreme returns (crashes and rallies) for EVT.
    """
    clean = df.copy()
    clean["Date"] = pd.to_datetime(clean["Date"])
    clean = clean.drop_duplicates(subset=["Date"], keep="last")
    clean = clean.sort_values("Date").reset_index(drop=True)

    dropped_intraday_date = None
    if drop_incomplete_today and is_last_bar_incomplete(clean, meta):
        dropped_intraday_date = clean["Date"].iloc[-1].strftime("%Y-%m-%d")
        clean = clean.iloc[:-1].copy()

    # Drop rows with missing OHLC values if any exist in future pulls
    before_na = len(clean)
    clean = clean.dropna(subset=["Date", *OHLC_COLS]).reset_index(drop=True)
    dropped_na_rows = before_na - len(clean)

    # Validate OHLC integrity
    if (clean[OHLC_COLS] <= 0).any().any():
        raise ValueError("Found non-positive OHLC prices after cleaning.")
    invalid_ohlc = (
        (clean["High"] < clean["Low"])
        | (clean["High"] < clean["Open"])
        | (clean["High"] < clean["Close"])
        | (clean["Low"] > clean["Open"])
        | (clean["Low"] > clean["Close"])
    )
    if invalid_ohlc.any():
        bad_dates = clean.loc[invalid_ohlc, "Date"].dt.strftime("%Y-%m-%d").tolist()
        raise ValueError(f"OHLC invariant violations on dates: {bad_dates[:5]}")

    # Causal imputation for missing / zero Volume
    vol_mask = clean["Volume"].isna() | (clean["Volume"] <= 0)
    clean["is_volume_imputed"] = vol_mask.astype("int8")
    if vol_mask.any():
        pos_vol = clean["Volume"].where(clean["Volume"] > 0)
        trailing_med = pos_vol.shift(1).rolling(volume_lookback, min_periods=1).median()
        clean.loc[vol_mask, "Volume"] = trailing_med.loc[vol_mask].round()

    clean["Volume"] = clean["Volume"].astype("int64")

    report = {
        "clean_row_count": int(len(clean)),
        "clean_date_min": clean["Date"].min().strftime("%Y-%m-%d"),
        "clean_date_max": clean["Date"].max().strftime("%Y-%m-%d"),
        "dropped_intraday_date": dropped_intraday_date,
        "dropped_na_rows": int(dropped_na_rows),
        "imputed_volume_count": int(clean["is_volume_imputed"].sum()),
        "imputed_volume_dates": clean.loc[
            clean["is_volume_imputed"] == 1, "Date"
        ].dt.strftime("%Y-%m-%d").tolist(),
    }
    return clean, report


def _compute_ewma_vol(log_returns: pd.Series, lam: float = 0.94) -> pd.Series:
    """Compute strictly causal RiskMetrics EWMA daily volatility."""
    var = np.full(len(log_returns), np.nan, dtype=float)
    vals = log_returns.to_numpy(dtype=float)

    first_valid = int(np.argmax(~np.isnan(vals)))
    if np.isnan(vals[first_valid]):
        return pd.Series(var, index=log_returns.index)

    var[first_valid] = vals[first_valid] ** 2
    for i in range(first_valid + 1, len(vals)):
        var[i] = lam * var[i - 1] + (1.0 - lam) * (vals[i] ** 2)

    return pd.Series(np.sqrt(var), index=log_returns.index)


def assign_chronological_split(dates: pd.Series) -> pd.Series:
    """Assign chronological train / val / test labels without shuffling."""
    train_end = pd.Timestamp(TRAIN_END_DATE)
    val_end = pd.Timestamp(VAL_END_DATE)
    return pd.Series(
        np.where(dates <= train_end, "train", np.where(dates <= val_end, "val", "test")),
        index=dates.index,
    )


def engineer_lstm_evt_features(clean_df: pd.DataFrame) -> pd.DataFrame:
    """Build strictly causal returns, volatility proxies, and drawdown features.

    All rolling/recursive quantities at row t use information up to close of day t.
    To avoid look-ahead bias, downstream LSTM models should predict day t+1 from
    windows ending at day t.
    """
    feat = clean_df.copy()
    close = feat["Close"]

    feat["simple_return"] = close.pct_change()
    feat["log_return"] = np.log(close / close.shift(1))
    feat["neg_log_return"] = -feat["log_return"]  # Daily loss L_t for EVT POT/GPD
    feat["abs_log_return"] = feat["log_return"].abs()
    feat["squared_log_return"] = feat["log_return"] ** 2

    feat["intraday_range"] = np.log(feat["High"] / feat["Low"])
    feat["close_to_open_ret"] = np.log(feat["Close"] / feat["Open"])
    feat["overnight_gap"] = np.log(feat["Open"] / close.shift(1))

    feat["realized_vol_5d"] = feat["log_return"].rolling(5).std()
    feat["realized_vol_20d"] = feat["log_return"].rolling(20).std()
    feat["realized_vol_60d"] = feat["log_return"].rolling(60).std()

    parkinson_sq = (feat["intraday_range"] ** 2) / (4.0 * np.log(2.0))
    feat["parkinson_vol_20d"] = np.sqrt(parkinson_sq.rolling(20).mean())

    feat["ewma_vol"] = _compute_ewma_vol(feat["log_return"], lam=0.94)
    feat["rolling_mean_20d"] = feat["log_return"].rolling(20).mean()

    feat["log_volume"] = np.log(feat["Volume"])
    vol_mean_20 = feat["log_volume"].rolling(20).mean()
    vol_std_20 = feat["log_volume"].rolling(20).std()
    feat["volume_zscore_20d"] = (feat["log_volume"] - vol_mean_20) / vol_std_20

    running_peak = close.cummax()
    feat["drawdown"] = (close / running_peak) - 1.0

    feat["split"] = assign_chronological_split(feat["Date"])
    return feat


def compute_evt_baseline_summary(feat_df: pd.DataFrame, quantile: float = 0.95) -> dict[str, Any]:
    """Compute distribution diagnostics and a train-only POT/GPD baseline summary."""
    ready = feat_df.dropna().copy()
    train_losses = ready.loc[ready["split"] == "train", "neg_log_return"].to_numpy()
    all_ret = ready["log_return"].to_numpy()

    threshold = float(np.quantile(train_losses, quantile))
    exceedances = train_losses[train_losses > threshold] - threshold
    xi, _, sigma = stats.genpareto.fit(exceedances, floc=0)

    n_total = len(train_losses)
    n_exc = len(exceedances)
    p_u = n_exc / n_total

    def evt_var_es(alpha: float) -> tuple[float, float]:
        var_a = threshold + (sigma / xi) * (((1.0 - alpha) / p_u) ** (-xi) - 1.0)
        es_a = (var_a + sigma - xi * threshold) / (1.0 - xi)
        return float(var_a), float(es_a)

    var_99, es_99 = evt_var_es(0.99)
    jb_stat, jb_p = stats.jarque_bera(all_ret)

    return {
        "model_ready_rows": int(len(ready)),
        "model_ready_date_min": ready["Date"].min().strftime("%Y-%m-%d"),
        "model_ready_date_max": ready["Date"].max().strftime("%Y-%m-%d"),
        "split_counts": {k: int(v) for k, v in ready["split"].value_counts().to_dict().items()},
        "log_return_stats": {
            "mean": float(np.mean(all_ret)),
            "std": float(np.std(all_ret, ddof=1)),
            "skewness": float(stats.skew(all_ret)),
            "excess_kurtosis": float(stats.kurtosis(all_ret)),
            "min": float(np.min(all_ret)),
            "max": float(np.max(all_ret)),
            "jarque_bera_stat": float(jb_stat),
            "jarque_bera_pvalue": float(jb_p),
        },
        "train_pot_gpd_baseline": {
            "threshold_quantile": quantile,
            "threshold_u": threshold,
            "num_exceedances": int(n_exc),
            "gpd_shape_xi": float(xi),
            "gpd_scale_sigma": float(sigma),
            "evt_var_99_loss": var_99,
            "evt_es_99_loss": es_99,
        },
    }


def save_processed_datasets(
    clean_df: pd.DataFrame,
    feat_df: pd.DataFrame,
    summary: dict[str, Any],
    output_dir: str | Path = "data/processed",
) -> dict[str, Path]:
    """Save cleaned EOD dataset, model-ready LSTM/EVT features, and JSON summary."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    eod_path = out_dir / "sp500_clean_eod_1985_2026.csv"
    clean_out = clean_df.copy()
    clean_out["Date"] = clean_out["Date"].dt.strftime("%Y-%m-%d")
    clean_out.to_csv(eod_path, index=False)

    model_ready = feat_df.dropna().reset_index(drop=True)
    model_ready_out = model_ready.copy()
    model_ready_out["Date"] = model_ready_out["Date"].dt.strftime("%Y-%m-%d")

    feat_csv_path = out_dir / "sp500_features_lstm_evt_1985_2026.csv"
    feat_parquet_path = out_dir / "sp500_features_lstm_evt_1985_2026.parquet"
    model_ready_out.to_csv(feat_csv_path, index=False)
    model_ready_out.to_parquet(feat_parquet_path, index=False)

    summary_path = out_dir / "sp500_cleaning_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    return {
        "clean_eod_csv": eod_path,
        "features_csv": feat_csv_path,
        "features_parquet": feat_parquet_path,
        "summary_json": summary_path,
    }


def run_pipeline(
    raw_fallback_path: str | Path = "data/raw/sp500_daily_1985_2026.csv",
    raw_snapshot_dir: str | Path = "data/raw",
    processed_dir: str | Path = "data/processed",
) -> dict[str, Any]:
    """Execute end-to-end extraction (with fallback), audit, cleaning, and export."""
    meta: dict[str, Any] | None = None
    source_used = "yahoo_finance_live"
    try:
        raw_df, meta = fetch_sp500_yahoo(start_date="1985-01-01")
        snapshot_name = f"sp500_daily_1985_{dt.datetime.now(tz=NY_TZ).strftime('%Y_%m_%d')}.csv"
        snapshot_path = Path(raw_snapshot_dir) / snapshot_name
        raw_out = raw_df.copy()
        raw_out["Date"] = raw_out["Date"].dt.strftime("%Y-%m-%d")
        raw_out.to_csv(snapshot_path, index=False)
    except Exception as exc:
        source_used = f"local_fallback ({exc})"
        raw_df = load_raw_csv(raw_fallback_path)

    audit = audit_raw_data(raw_df, meta=meta)
    clean_df, clean_report = clean_sp500_eod(raw_df, meta=meta, drop_incomplete_today=True)
    feat_df = engineer_lstm_evt_features(clean_df)
    evt_summary = compute_evt_baseline_summary(feat_df)

    full_summary = {
        "source_used": source_used,
        "audit": audit,
        "cleaning": clean_report,
        "modeling_ready": evt_summary,
        "feature_columns": [c for c in feat_df.columns if c not in ("Date", "split")],
    }
    paths = save_processed_datasets(clean_df, feat_df, full_summary, output_dir=processed_dir)
    full_summary["output_paths"] = {k: str(v) for k, v in paths.items()}
    return full_summary


if __name__ == "__main__":
    result = run_pipeline()
    print(json.dumps(result, indent=2))
