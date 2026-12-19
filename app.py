"""Production Streamlit Live Monitoring Platform for S&P 500 (WebSocket + Daily LSTM & EVT)."""

from __future__ import annotations

import datetime as dt
import os
from zoneinfo import ZoneInfo

import altair as alt
import pandas as pd
import streamlit as st

from src.data.preprocessing import (
    FEATURE_COLS,
    WINDOW,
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

st.set_page_config(
    page_title="S&P 500 Live Risk Monitor — LSTM + EVT",
    page_icon="📈",
    layout="wide",
)


@st.cache_resource(show_spinner=False)
def get_shared_ws_client() -> MarketWebSocketClient:
    """Create one shared WebSocket client across all Streamlit sessions."""
    provider = os.getenv("MARKET_WS_PROVIDER", "finnhub").lower().strip()
    symbol = os.getenv("MARKET_WS_SYMBOL", "SPY").strip()
    if provider == "alpaca":
        api_key = os.getenv("ALPACA_API_KEY", "").strip()
        api_secret = os.getenv("ALPACA_API_SECRET", "").strip()
    else:
        api_key = os.getenv("FINNHUB_API_KEY", "").strip()
        api_secret = ""

    client = MarketWebSocketClient(
        provider=provider,
        symbol=symbol,
        api_key=api_key,
        api_secret=api_secret,
    )
    if api_key:
        client.start()
    return client


@st.cache_resource(show_spinner=False)
def get_shared_predictor() -> LSTMVolatilityPredictor:
    """Load the trained LSTM model and original scalers once across sessions."""
    return LSTMVolatilityPredictor(models_dir="models")


def _init_session_state() -> None:
    if "daily_raw_df" not in st.session_state:
        base_df = load_daily_history()
        updated_df, _, eod_msg = fetch_completed_sp500_eod(base_df)
        st.session_state.daily_raw_df = updated_df
        st.session_state.daily_features_df = compute_training_features(updated_df)
        st.session_state.last_eod_check_utc = dt.datetime.now(dt.timezone.utc)
        st.session_state.last_eod_status = eod_msg

    if "last_prediction" not in st.session_state:
        st.session_state.last_prediction = None  # type: PredictionResult | None

    if "evt_snapshot" not in st.session_state:
        st.session_state.evt_snapshot = compute_evt_risk(
            st.session_state.daily_features_df,
            threshold_quantile=0.95,
            lstm_predicted_vol=None,
        )


def _maybe_refresh_eod() -> None:
    """Refresh closed daily ^GSPC candles at most once every 15 minutes."""
    now_utc = dt.datetime.now(dt.timezone.utc)
    last_check = st.session_state.get("last_eod_check_utc")
    if last_check is not None and (now_utc - last_check).total_seconds() < 900:
        return

    updated_df, added, eod_msg = fetch_completed_sp500_eod(st.session_state.daily_raw_df)
    st.session_state.last_eod_check_utc = now_utc
    st.session_state.last_eod_status = eod_msg
    if added > 0:
        st.session_state.daily_raw_df = updated_df
        st.session_state.daily_features_df = compute_training_features(updated_df)
        st.session_state.evt_snapshot = compute_evt_risk(
            st.session_state.daily_features_df,
            threshold_quantile=0.95,
            lstm_predicted_vol=st.session_state.last_prediction.predicted_vol_20d
            if st.session_state.last_prediction
            else None,
        )


def _compute_prediction_freshness(
    last_pred: PredictionResult | None,
    latest_closed_date: dt.date | None,
    intraday_bar: dict | None,
) -> tuple[str, str]:
    if last_pred is None:
        return "NO PREDICTION", "Aucune inférence LSTM valide exécutée."

    now_utc = dt.datetime.now(dt.timezone.utc)
    age_min = (now_utc - last_pred.predicted_at_utc).total_seconds() / 60.0

    if intraday_bar is not None and latest_closed_date is not None and intraday_bar["date"] > latest_closed_date:
        return (
            "STALE (Intraday en cours)",
            f"Basée sur la dernière clôture ^GSPC ({last_pred.target_date}) — il y a {age_min:.1f} min.",
        )

    if latest_closed_date is not None and last_pred.target_date >= latest_closed_date:
        return (
            "FRESH (Dernière clôture)",
            f"À jour sur la bougie quotidienne ^GSPC du {last_pred.target_date} (il y a {age_min:.1f} min).",
        )

    return (
        "STALE (Nouvelle clôture disponible)",
        f"Dernière prédiction pour {last_pred.target_date}, nouvelle bougie {latest_closed_date} disponible.",
    )


_init_session_state()
ws_client = get_shared_ws_client()
predictor = get_shared_predictor()

# --- Sidebar: Read-only Production Configuration & Manual EOD Sync ---
with st.sidebar:
    st.header("Configuration Production")
    st.caption(
        f"**Fournisseur WS** : `{ws_client.provider}`\n\n"
        f"**Symbole Live** : `{ws_client.symbol}`\n\n"
        "**Clés API** : lues exclusivement depuis les variables d'environnement serveur."
    )
    if st.button("Vérifier clôture EOD ^GSPC", use_container_width=True):
        updated_df, added, eod_msg = fetch_completed_sp500_eod(st.session_state.daily_raw_df)
        st.session_state.last_eod_check_utc = dt.datetime.now(dt.timezone.utc)
        st.session_state.last_eod_status = eod_msg
        if added > 0:
            st.session_state.daily_raw_df = updated_df
            st.session_state.daily_features_df = compute_training_features(updated_df)

    st.caption(f"Statut EOD : {st.session_state.get('last_eod_status', '—')}")

    st.divider()
    st.header("Contrainte Modèle Quotidien")
    st.caption(
        f"Features : `{', '.join(FEATURE_COLS)}`\n\n"
        f"Fenêtre : `WINDOW={WINDOW}` jours (`^GSPC` EOD).\n\n"
        "Les ticks live (`SPY` / intraday) ne sont **jamais** injectés dans le LSTM."
    )

st.title("S&P 500 — Surveillance Temps Réel & Risques Extrêmes (LSTM + EVT)")


@st.fragment(run_every="2s")
def render_live_dashboard() -> None:
    _maybe_refresh_eod()

    ws_snap = ws_client.snapshot()
    ticks = ws_snap["ticks"]
    intraday_bar = aggregate_live_ticks_to_intraday_bar(ticks)

    daily_features_df: pd.DataFrame = st.session_state.daily_features_df
    last_pred: PredictionResult | None = st.session_state.last_prediction

    gate = verify_and_build_model_window(
        daily_features_df=daily_features_df,
        last_predicted_date=last_pred.target_date if last_pred else None,
        streamed_symbol=ws_snap["symbol"],
        intraday_bar=intraday_bar,
    )

    if gate.ready and predictor.status.available and gate.X_window_raw is not None and gate.latest_closed_date is not None:
        new_pred = predictor.predict(gate.X_window_raw, target_date=gate.latest_closed_date)
        st.session_state.last_prediction = new_pred
        last_pred = new_pred
        st.session_state.evt_snapshot = compute_evt_risk(
            daily_features_df=daily_features_df,
            threshold_quantile=0.95,
            lstm_predicted_vol=new_pred.predicted_vol_20d,
        )

    evt_snap: EVTRiskSnapshot = st.session_state.evt_snapshot
    freshness_label, freshness_detail = _compute_prediction_freshness(
        last_pred, gate.latest_closed_date, intraday_bar
    )

    # --- Section 1: Telemetry & Freshness ---
    st.subheader("1. Télémétrie Connexion & Fraîcheur")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(
        "Statut WebSocket",
        ws_snap["status"],
        f"Reconnexions : {ws_snap['reconnect_attempts']}",
    )
    last_rx = (
        ws_snap["last_received_utc"].astimezone(NY_TZ).strftime("%Y-%m-%d %H:%M:%S ET")
        if ws_snap["last_received_utc"]
        else "Aucun tick reçu"
    )
    c2.metric("Dernier tick reçu", last_rx, f"Total ticks : {ws_snap['total_ticks']:,}")

    last_pred_ts = (
        last_pred.predicted_at_utc.astimezone(NY_TZ).strftime("%Y-%m-%d %H:%M:%S ET")
        if last_pred
        else "Aucune"
    )
    c3.metric("Dernière prédiction LSTM", last_pred_ts, f"Cible : {last_pred.target_date}" if last_pred else "—")
    c4.metric("Fraîcheur prédiction", freshness_label)
    st.caption(freshness_detail)

    if ws_snap["status"] == "NO_API_KEY":
        st.error(
            "Clé API WebSocket manquante côté serveur (`FINNHUB_API_KEY` ou `ALPACA_API_KEY`). "
            "Aucune donnée de marché simulée."
        )
    elif ws_snap["last_error"]:
        st.warning(f"Information WebSocket : {ws_snap['last_error']}")

    st.divider()

    # --- Section 2: Live Market Stream (Intraday Ticks ONLY) ---
    st.subheader(f"2. Flux Marché Temps Réel ({ws_snap['provider'].upper()} — {ws_snap['symbol']})")
    if intraday_bar is not None:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Dernier prix (Live)", f"{intraday_bar['close']:,.2f}")
        m2.metric("Plus haut / Plus bas", f"{intraday_bar['high']:,.2f} / {intraday_bar['low']:,.2f}")
        m3.metric("Volume cumulé (ticks)", f"{intraday_bar['tick_volume_sum']:,.0f}")
        m4.metric("Ticks reçus (séance)", f"{intraday_bar['tick_count']:,}")

        tick_df = pd.DataFrame([
            {
                "Timestamp": t.timestamp_ny,
                "Price": t.price,
                "Volume": t.volume,
            }
            for t in ticks[-300:]
        ])
        live_chart = (
            alt.Chart(tick_df)
            .mark_line(color="#1f77b4")
            .encode(
                x=alt.X("Timestamp:T", title="Heure (New York)"),
                y=alt.Y("Price:Q", title="Prix Live", scale=alt.Scale(zero=False)),
                tooltip=["Timestamp:T", "Price:Q", "Volume:Q"],
            )
            .properties(height=280)
            .interactive()
        )
        st.altair_chart(live_chart, use_container_width=True)
    else:
        st.info(
            "En attente de ticks WebSocket en direct. "
            "Aucune donnée de marché n'est simulée lorsque le flux est déconnecté ou le marché fermé."
        )

    st.divider()

    # --- Section 3: Daily LSTM Volatility Forecast (Strictly Gated) ---
    st.subheader("3. Prévision LSTM de Volatilité Quotidienne (^GSPC, 20 jours)")
    if not predictor.status.available:
        st.error(predictor.status.reason)
    if not gate.ready:
        st.info(f"Garde d'inférence quotidienne : {gate.reason}")

    l1, l2, l3 = st.columns(3)
    latest_real_vol = float(daily_features_df["rolling_vol_20d"].iloc[-1])
    l1.metric(
        "Dernière volatilité réalisée (EOD)",
        f"{latest_real_vol:.6f}",
        f"Date : {gate.latest_closed_date}",
    )
    l2.metric(
        "Prévision LSTM (échelle originale)",
        f"{last_pred.predicted_vol_20d:.6f}" if last_pred else "Indisponible",
        f"Date cible : {last_pred.target_date}" if last_pred else "En attente d'artéfacts / clôture",
    )
    l3.metric("Fenêtre modèle", f"({WINDOW}, {len(FEATURE_COLS)})", "Fréquence : ^GSPC Daily EOD")

    hist_plot_df = daily_features_df[["Date", "rolling_vol_20d"]].tail(252).copy()
    hist_plot_df = hist_plot_df.rename(columns={"rolling_vol_20d": "Volatilité 20j"})
    vol_chart = (
        alt.Chart(hist_plot_df)
        .mark_line(color="#ff7f0e")
        .encode(
            x=alt.X("Date:T", title="Date (clôture EOD)"),
            y=alt.Y("Volatilité 20j:Q", title="Rolling Volatility 20d"),
            tooltip=["Date:T", "Volatilité 20j:Q"],
        )
        .properties(height=260)
        .interactive()
    )
    st.altair_chart(vol_chart, use_container_width=True)

    st.divider()

    # --- Section 4: EVT Extreme Risk Indicators ---
    st.subheader("4. Indicateurs de Risques Extrêmes — EVT (POT / GPD)")
    st.caption(f"Politique de rafraîchissement EVT : {evt_snap.refresh_policy}")
    e1, e2, e3, e4 = st.columns(4)
    e1.metric("Seuil u (95e percentile)", f"{evt_snap.threshold_u:.4%}", f"Excès : {evt_snap.n_exceedances}/{evt_snap.n_total}")
    e2.metric("Index de queue ξ / β", f"ξ={evt_snap.xi:.3f}", f"β={evt_snap.beta:.5f}")
    e3.metric("VaR 99% / ES 99% (Uncond.)", f"{evt_snap.var_99:.2%}", f"ES 99% : {evt_snap.es_99:.2%}")
    if evt_snap.cond_var_99 is not None and evt_snap.cond_es_99 is not None:
        e4.metric("VaR 99% / ES 99% (Cond. LSTM)", f"{evt_snap.cond_var_99:.2%}", f"ES Cond. : {evt_snap.cond_es_99:.2%}")
    else:
        e4.metric("VaR 99% (Cond. LSTM)", "Indisponible", "Requiert prévision LSTM valide")


render_live_dashboard()
