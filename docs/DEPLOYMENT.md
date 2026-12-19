# Guide de Déploiement Production (GitHub + Render)

Ce guide décrit la procédure exacte pour finaliser l'intégration des artéfacts entraînés et déployer le tableau de bord Streamlit **S&P 500 Live Risk Monitor (LSTM + EVT)** sur Render.

---

## 1. Récupération des artéfacts depuis Google Colab (Action requise)

Les 3 fichiers entraînés (modèle ~30 881 paramètres + 2 scalers, < 1 Mo au total) doivent être exportés depuis votre session Google Colab où la cellule 42 a déjà été exécutée :

1. Exécutez la **cellule 11.1** ajoutée à la fin de `notebooks/01_data_collection_cleaning_eda_fixed.ipynb` (ou copiez-collez ce bloc dans Colab) :

```python
from pathlib import Path
import pickle, shutil

models_dir = Path("models")
models_dir.mkdir(parents=True, exist_ok=True)
model.save(models_dir / "lstm_vol_model.keras")
with open(models_dir / "feature_scaler.pkl", "wb") as f:
    pickle.dump(scaler, f)
with open(models_dir / "target_scaler.pkl", "wb") as f:
    pickle.dump(target_scaler, f)

from google.colab import files
zip_path = shutil.make_archive("models_export", "zip", root_dir=".", base_dir="models")
files.download(zip_path)
```

2. Décompressez `models_export.zip` dans le dossier `models/` à la racine du projet afin d'obtenir :
   - `models/lstm_vol_model.keras`
   - `models/feature_scaler.pkl`
   - `models/target_scaler.pkl`

*(Le fichier `.gitignore` autorise explicitement ces 3 fichiers tout en continuant d'ignorer `.env`, `.streamlit/secrets.toml` et les archives `.zip`.)*

---

## 2. Validation locale avant push GitHub

```powershell
python -m unittest discover -s tests -v
```

Vérifiez que `test_real_artifacts_inference_if_present` passe (`ok`) et n'est plus `skipped`.

---

## 3. Déploiement sur Render (Blueprint `render.yaml`)

1. Poussez la branche sur GitHub (y compris `models/`, `render.yaml`, `.streamlit/config.toml`, `.python-version`, `requirements.txt`, `app.py`, `src/`).
2. Dans **Render Dashboard → New → Blueprint**, sélectionnez votre dépôt GitHub (Render détecte automatiquement `render.yaml`).
3. Renseignez les variables d'environnement secrètes dans Render :
   - `MARKET_WS_PROVIDER` = `finnhub` (ou `alpaca`)
   - `MARKET_WS_SYMBOL` = `SPY` *(flux temps réel affiché séparément ; jamais injecté dans le modèle `^GSPC`)*
   - `FINNHUB_API_KEY` = `<votre_clé_finnhub>` *(ou `ALPACA_API_KEY` + `ALPACA_API_SECRET`)*
4. **Plan recommandé** : `Starter` (512 Mo RAM minimum recommandé pour `tensorflow-cpu` + `pandas` + `streamlit`).
5. **Healthcheck configuré** : `/_stcore/health`.
