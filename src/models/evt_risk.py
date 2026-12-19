"""Extreme Value Theory (EVT - POT / GPD) risk indicators for daily S&P 500 losses."""

from __future__ import annotations

from dataclasses import dataclass
import datetime as dt

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class EVTRiskSnapshot:
    """Unconditional and LSTM-conditional EVT risk indicators (VaR & Expected Shortfall)."""

    as_of_date: dt.date
    refreshed_at_utc: dt.datetime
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
    refresh_policy: str = (
        "Paramètres GPD (POT) recalculés uniquement à la clôture d'une nouvelle séance quotidienne ; "
        "indicateurs conditionnels VaR/ES mis à jour à chaque nouvelle prédiction LSTM valide."
    )


def _fit_gpd_pwm(exceedances: np.ndarray) -> tuple[float, float]:
    """Fit Generalized Pareto Distribution (xi, beta) via Probability Weighted Moments."""
    x = np.sort(exceedances)
    n = len(x)
    if n < 5:
        mean_exc = float(np.mean(x)) if n > 0 else 0.01
        return 0.1, max(mean_exc, 1e-6)

    ranks = np.arange(n, dtype=np.float64)
    p = (ranks + 0.35) / n
    a0 = float(np.mean(x))
    a1 = float(np.mean(x * (1.0 - p)))

    denom = 2.0 * a1 - a0
    if abs(denom) < 1e-12:
        return 0.0, max(a0, 1e-6)

    xi = 2.0 - a0 / denom
    # Keep xi in a numerically stable financial tail range (-0.45, 0.49)
    xi = float(np.clip(xi, -0.45, 0.49))
    beta = float(max((2.0 * a0 * a1) / (a0 - 2.0 * a1), 1e-6)) if abs(a0 - 2.0 * a1) > 1e-12 else max(a0, 1e-6)
    return xi, beta


def _pot_var_es(alpha: float, u: float, p_u: float, xi: float, beta: float) -> tuple[float, float]:
    """Compute POT-GPD Value-at-Risk and Expected Shortfall at confidence level alpha."""
    tail_prob = max(1.0 - alpha, 1e-9)
    ratio = p_u / tail_prob
    if abs(xi) < 1e-6:
        var = u + beta * np.log(ratio)
        es = var + beta
    else:
        var = u + (beta / xi) * (ratio ** xi - 1.0)
        es = (var + beta - xi * u) / max(1.0 - xi, 1e-6)
    return float(var), float(es)


def compute_evt_risk(
    daily_features_df: pd.DataFrame,
    threshold_quantile: float = 0.95,
    lstm_predicted_vol: float | None = None,
) -> EVTRiskSnapshot:
    """Fit POT-GPD on daily `neg_log_return` losses and compute VaR / Expected Shortfall."""
    losses = daily_features_df["neg_log_return"].dropna().to_numpy(dtype=np.float64)
    as_of_date = pd.to_datetime(daily_features_df["Date"].iloc[-1]).date()

    u = float(np.quantile(losses, threshold_quantile))
    exceedances = losses[losses > u] - u
    n_total = len(losses)
    n_exc = len(exceedances)
    p_u = n_exc / max(n_total, 1)

    xi, beta = _fit_gpd_pwm(exceedances)

    var_95, es_95 = _pot_var_es(0.95, u, p_u, xi, beta)
    var_99, es_99 = _pot_var_es(0.99, u, p_u, xi, beta)
    var_995, es_995 = _pot_var_es(0.995, u, p_u, xi, beta)

    cond_var_99 = None
    cond_es_99 = None
    if lstm_predicted_vol is not None and "rolling_vol_20d" in daily_features_df.columns:
        hist_vol_mean = float(daily_features_df["rolling_vol_20d"].dropna().mean())
        if hist_vol_mean > 0:
            vol_ratio = lstm_predicted_vol / hist_vol_mean
            cond_var_99 = float(var_99 * vol_ratio)
            cond_es_99 = float(es_99 * vol_ratio)

    return EVTRiskSnapshot(
        as_of_date=as_of_date,
        refreshed_at_utc=dt.datetime.now(dt.timezone.utc),
        threshold_quantile=threshold_quantile,
        threshold_u=u,
        n_total=n_total,
        n_exceedances=n_exc,
        xi=xi,
        beta=beta,
        var_95=var_95,
        es_95=es_95,
        var_99=var_99,
        es_99=es_99,
        var_995=var_995,
        es_995=es_995,
        cond_var_99=cond_var_99,
        cond_es_99=cond_es_99,
    )
