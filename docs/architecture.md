# Architecture générale et Déploiement Streaming

Ce document présente l'architecture logicielle, le pipeline LSTM + EVT et l'architecture de déploiement temps réel du projet **DLprojet**.

## 1. Architecture logicielle du dépôt

- **`src/streaming/ws_client.py`** : client WebSocket persistant (`MarketWebSocketClient`) avec reconnexion automatique (backoff exponentiel) pour recevoir les ticks S&P 500 en continu (Finnhub / Alpaca) sans jamais simuler de données.
- **`src/data/preprocessing.py`** : réutilisation exacte du prétraitement d'entraînement (`FEATURE_COLS = ["log_return", "rolling_vol_20d", "ma_20", "ma_50", "Volume"]`, `WINDOW = 60`) et garde de compatibilité quotidienne (`verify_and_build_model_window`) empêchant l'injection de ticks bruts dans le LSTM.
- **`src/models/inference.py`** : chargeur d'artéfacts (`LSTMVolatilityPredictor`) conservant le modèle entraîné (`models/lstm_vol_model.keras`) et les scalers originaux (`feature_scaler.pkl`, `target_scaler.pkl`) inchangés.
- **`src/models/evt_risk.py`** : méthodologie EVT Peaks-Over-Threshold (GPD sur `neg_log_return`) calculant VaR et Expected Shortfall inconditionnels et conditionnels au LSTM.
- **`app.py`** : plateforme de surveillance temps réel Streamlit (`@st.fragment(run_every="2s")`) séparant flux marché live, prévisions LSTM quotidiennes et indicateurs EVT.

## 2. Contrainte technique : Flux continu vs Modèle quotidien (`WINDOW=60`)

1. Les ticks WebSocket entrants mettent à jour en continu le tableau de bord temps réel (statut connexion, dernier tick, graphique intraday).
2. Les ticks bruts intraday ne sont **jamais** injectés directement dans le LSTM entraîné sur des observations quotidiennes EOD (`^GSPC`).
3. L'inférence LSTM n'est déclenchée que lorsqu'une nouvelle bougie quotidienne EOD clôturée complète une fenêtre valide `(1, 60, 5)` avec les 5 variables exactes dans le même ordre et la même échelle que l'entraînement.

## 3. Politique de rafraîchissement EVT

- **Paramètres GPD (POT)** : recalculés uniquement lorsqu'une nouvelle observation quotidienne EOD est ajoutée.
- **Indicateurs conditionnels (VaR / ES conditionnels)** : rafraîchis uniquement lorsqu'une nouvelle prédiction LSTM quotidienne valide est déclenchée.
