"""Exact training preprocessing, feature engineering, and daily-bar inference gate."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from src.streaming.ws_client import MarketTick


NY_TZ = ZoneInfo("America/New_York")

FEATURE_COLS: list[str] = ["log_return", "rolling_vol_20d", "ma_20", "ma_50", "Volume"]
TARGET_COL: str = "rolling_vol_20d"
WINDOW: int = 60


@dataclass(frozen=True)
class GateVerificationResult:
    """Result of verifying whether streaming data can produce a valid LSTM input window."""

    ready: bool
    reason: str
    latest_closed_date: dt.date | None
    feature_columns: list[str]
    window_size: int
    X_window_raw: np.ndarray | None = None


def load_daily_history(csv_path: str | Path = "data/raw/sp500_daily_1985_2026.csv") -> pd.DataFrame:
    """Load and clean daily S&P 500 EOD history using the exact notebook cleaning rules."""
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"Daily history CSV not found: {path}")

    df = pd.read_csv(path)
    df["Date"] = pd.to_datetime(df["Date"])
    df = df.drop_duplicates(subset=["Date"]).sort_values("Date").reset_index(drop=True)

    # Drop unfinished intraday bar if present
    now_ny = dt.datetime.now(NY_TZ)
    if not df.empty and df["Date"].iloc[-1].date() == now_ny.date() and (now_ny.hour, now_ny.minute) < (16, 15):
        df = df.iloc[:-1].copy()

    # Causal repair of zero or missing volume (20-day trailing median)
    zero_vol_mask = df["Volume"].isna() | (df["Volume"] <= 0)
    if zero_vol_mask.any():
        pos_vol = df["Volume"].where(df["Volume"] > 0)
        trailing_median = pos_vol.shift(1).rolling(20, min_periods=1).median()
        df.loc[zero_vol_mask, "Volume"] = trailing_median.loc[zero_vol_mask].round()

    df["Volume"] = df["Volume"].astype("int64")
    return df[["Date", "Open", "High", "Low", "Close", "Volume"]]


def fetch_completed_sp500_eod(
    existing_daily_df: pd.DataFrame,
    now_ny: dt.datetime | None = None,
) -> tuple[pd.DataFrame, int, str]:
    """Fetch completed daily ^GSPC candles from Yahoo Finance and merge without duplicates.

    Only appends strictly completed trading days (excludes today's intraday bar before 16:15 ET).
    Never fabricates candles; if Yahoo Finance fails, returns `existing_daily_df` unchanged.
    """
    cur_ny = now_ny or dt.datetime.now(NY_TZ)
    last_existing_date = pd.to_datetime(existing_daily_df["Date"].iloc[-1]).date() if not existing_daily_df.empty else dt.date(1985, 1, 1)
    start_str = (last_existing_date - dt.timedelta(days=7)).strftime("%Y-%m-%d")
    end_str = (cur_ny + dt.timedelta(days=1)).strftime("%Y-%m-%d")

    fetched_df: pd.DataFrame | None = None
    source_note = "aucune mise à jour"

    try:
        import yfinance as yf  # type: ignore

        dl = yf.download(
            "^GSPC",
            start=start_str,
            end=end_str,
            interval="1d",
            auto_adjust=True,
            progress=False,
            multi_level_index=False,
        )
        if not dl.empty:
            dl = dl.reset_index()
            dl["Date"] = pd.to_datetime(dl["Date"]).dt.tz_localize(None)
            fetched_df = dl[["Date", "Open", "High", "Low", "Close", "Volume"]].copy()
            source_note = "yfinance (^GSPC EOD)"
    except Exception as exc:
        source_note = f"yfinance indisponible ({type(exc).__name__})"

    if fetched_df is None:
        try:
            import requests

            start_ts = int(dt.datetime.strptime(start_str, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp())
            end_ts = int((cur_ny.astimezone(dt.timezone.utc) + dt.timedelta(days=1)).timestamp())
            resp = requests.get(
                "https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC",
                params={"period1": start_ts, "period2": end_ts, "interval": "1d"},
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=15,
            )
            resp.raise_for_status()
            res = resp.json()["chart"]["result"][0]
            q = res["indicators"]["quote"][0]
            dates = [dt.datetime.fromtimestamp(t, tz=NY_TZ).strftime("%Y-%m-%d") for t in res["timestamp"]]
            fetched_df = pd.DataFrame({
                "Date": pd.to_datetime(dates),
                "Open": q["open"],
                "High": q["high"],
                "Low": q["low"],
                "Close": q["close"],
                "Volume": q["volume"],
            })
            source_note = "Yahoo Finance API (^GSPC EOD)"
        except Exception as exc:
            return existing_daily_df, 0, f"Échec récupération EOD ^GSPC : {type(exc).__name__}"

    return merge_completed_eod_candles(existing_daily_df, fetched_df, cur_ny, source_note)


def merge_completed_eod_candles(
    existing_daily_df: pd.DataFrame,
    candidate_df: pd.DataFrame,
    now_ny: dt.datetime | None = None,
    source_note: str = "EOD",
) -> tuple[pd.DataFrame, int, str]:
    """Validate dates, drop unfinished intraday bars, prevent duplicates, and repair zero volume."""
    cur_ny = now_ny or dt.datetime.now(NY_TZ)
    cand = candidate_df.copy()
    cand["Date"] = pd.to_datetime(cand["Date"]).dt.tz_localize(None)
    cand = cand.dropna(subset=["Date", "Open", "High", "Low", "Close"])

    # Exclude weekend dates and unfinished intraday bar before 16:15 ET
    cand = cand[cand["Date"].dt.day_of_week < 5]
    if (cur_ny.hour, cur_ny.minute) < (16, 15):
        cand = cand[cand["Date"].dt.date < cur_ny.date()]
    else:
        cand = cand[cand["Date"].dt.date <= cur_ny.date()]

    if cand.empty:
        return existing_daily_df, 0, f"{source_note} : aucune nouvelle bougie clôturée."

    existing_dates = set(pd.to_datetime(existing_daily_df["Date"]).dt.date)
    new_rows = cand[~cand["Date"].dt.date.isin(existing_dates)].copy()
    if new_rows.empty:
        return existing_daily_df, 0, f"{source_note} : historique déjà à jour."

    merged = (
        pd.concat([existing_daily_df, new_rows[["Date", "Open", "High", "Low", "Close", "Volume"]]], ignore_index=True)
        .drop_duplicates(subset=["Date"])
        .sort_values("Date")
        .reset_index(drop=True)
    )
    zero_vol_mask = merged["Volume"].isna() | (merged["Volume"] <= 0)
    if zero_vol_mask.any():
        pos_vol = merged["Volume"].where(merged["Volume"] > 0)
        trailing_median = pos_vol.shift(1).rolling(20, min_periods=1).median()
        merged.loc[zero_vol_mask, "Volume"] = trailing_median.loc[zero_vol_mask].round()
    merged["Volume"] = merged["Volume"].astype("int64")

    return merged, len(new_rows), f"{source_note} : +{len(new_rows)} bougie(s) clôturée(s) ajoutée(s)."


def compute_training_features(raw_daily_df: pd.DataFrame) -> pd.DataFrame:
    """Compute exact training features and EVT loss series from daily OHLCV data."""
    df = raw_daily_df.copy()
    df["Date"] = pd.to_datetime(df["Date"])
    df = df.drop_duplicates(subset=["Date"]).sort_values("Date").reset_index(drop=True)

    df["simple_return"] = df["Close"].pct_change()
    df["log_return"] = np.log(df["Close"] / df["Close"].shift(1))
    df["neg_log_return"] = -df["log_return"]
    df["rolling_vol_20d"] = df["log_return"].rolling(20).std()
    df["ma_20"] = df["Close"].rolling(20).mean()
    df["ma_50"] = df["Close"].rolling(50).mean()

    return df.dropna().reset_index(drop=True)


def aggregate_live_ticks_to_intraday_bar(ticks: Iterable[MarketTick]) -> dict | None:
    """Aggregate incoming WebSocket ticks into the latest NY-date intraday bar for display only."""
    tick_list = list(ticks)
    if not tick_list:
        return None

    latest_date = tick_list[-1].timestamp_ny.date()
    day_ticks = [t for t in tick_list if t.timestamp_ny.date() == latest_date]
    prices = [t.price for t in day_ticks]
    volumes = [t.volume for t in day_ticks]

    return {
        "date": latest_date,
        "symbol": day_ticks[-1].symbol,
        "provider": day_ticks[-1].provider,
        "open": prices[0],
        "high": max(prices),
        "low": min(prices),
        "close": prices[-1],
        "tick_volume_sum": sum(volumes),
        "tick_count": len(day_ticks),
        "latest_timestamp_utc": day_ticks[-1].timestamp_utc,
    }


def verify_and_build_model_window(
    daily_features_df: pd.DataFrame,
    last_predicted_date: dt.date | None,
    streamed_symbol: str | None = None,
    intraday_bar: dict | None = None,
    now_ny: dt.datetime | None = None,
) -> GateVerificationResult:
    """Verify strict compatibility before triggering LSTM inference.

    Enforces:
    1. Daily EOD frequency only (raw intraday ticks are never fed to the LSTM).
    2. Exact 5 features in exact training order: FEATURE_COLS.
    3. Exact WINDOW=60 consecutive daily observations with 0 NaNs.
    4. Scale/symbol consistency: ETF ticks (e.g. SPY) are never mixed into ^GSPC features.
    5. Triggers only when a new closed daily observation newer than `last_predicted_date` exists.
    """
    if daily_features_df.empty or len(daily_features_df) < WINDOW:
        return GateVerificationResult(
            ready=False,
            reason=f"Historique quotidien insuffisant ({len(daily_features_df)} < {WINDOW}).",
            latest_closed_date=None,
            feature_columns=FEATURE_COLS,
            window_size=WINDOW,
        )

    latest_closed_date = pd.to_datetime(daily_features_df["Date"].iloc[-1]).date()

    # Check if intraday ticks are from a non-index proxy (e.g. SPY) vs ^GSPC
    if intraday_bar is not None and streamed_symbol and streamed_symbol.upper() not in {"^GSPC", "GSPC", "SPX"}:
        # We still allow inference if a newer closed ^GSPC daily bar exists in daily_features_df,
        # but we never inject SPY ticks into ^GSPC daily features.
        pass

    if intraday_bar is not None:
        bar_date = intraday_bar["date"]
        cur_ny = now_ny or dt.datetime.now(NY_TZ)
        is_market_closed = (cur_ny.date() > bar_date) or (
            cur_ny.date() == bar_date and (cur_ny.hour, cur_ny.minute) >= (16, 15)
        )
        if bar_date > latest_closed_date and not is_market_closed:
            # Market is still intraday; if we haven't predicted on latest_closed_date yet, we can
            # still predict for latest_closed_date, otherwise wait for daily close.
            if last_predicted_date is not None and latest_closed_date <= last_predicted_date:
                return GateVerificationResult(
                    ready=False,
                    reason=(
                        f"Séance intraday en cours ({bar_date}) : les ticks bruts ne sont pas injectés "
                        f"dans le LSTM quotidien (clôture attendue après 16h15 ET)."
                    ),
                    latest_closed_date=latest_closed_date,
                    feature_columns=FEATURE_COLS,
                    window_size=WINDOW,
                )

    if last_predicted_date is not None and latest_closed_date <= last_predicted_date:
        return GateVerificationResult(
            ready=False,
            reason=f"Aucune nouvelle bougie quotidienne clôturée depuis {last_predicted_date}.",
            latest_closed_date=latest_closed_date,
            feature_columns=FEATURE_COLS,
            window_size=WINDOW,
        )

    window_df = daily_features_df[FEATURE_COLS].iloc[-WINDOW:]
    if window_df.isna().any().any():
        return GateVerificationResult(
            ready=False,
            reason="Valeurs manquantes détectées dans la fenêtre de 60 jours.",
            latest_closed_date=latest_closed_date,
            feature_columns=FEATURE_COLS,
            window_size=WINDOW,
        )

    X_raw = window_df.to_numpy(dtype=np.float64)
    if X_raw.shape != (WINDOW, len(FEATURE_COLS)):
        return GateVerificationResult(
            ready=False,
            reason=f"Dimensions incompatibles : {X_raw.shape} != ({WINDOW}, {len(FEATURE_COLS)}).",
            latest_closed_date=latest_closed_date,
            feature_columns=FEATURE_COLS,
            window_size=WINDOW,
        )

    return GateVerificationResult(
        ready=True,
        reason=f"Fenêtre quotidienne valide ({WINDOW}, {len(FEATURE_COLS)}) prête pour la date {latest_closed_date}.",
        latest_closed_date=latest_closed_date,
        feature_columns=FEATURE_COLS,
        window_size=WINDOW,
        X_window_raw=X_raw,
    )
