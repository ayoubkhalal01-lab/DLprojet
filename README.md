---
title: S&P 500 LSTM & EVT Risk Monitor API
emoji: 📈
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
suggested_hardware: cpu-basic
---

# DLprojet

Dépôt GitHub officiel du projet : https://github.com/ayoubkhalal01-lab/DLprojet

## 1. Présentation du projet

**DLprojet** est un projet collaboratif de Deep Learning conçu pour centraliser de façon structurée et reproductible le code source, les données, les expérimentations, les résultats, la documentation et la bibliothèque de ressources scientifiques de l'équipe.

## 2. Contexte et problématique

- **Contexte** : À compléter (voir [docs/project_description.md](docs/project_description.md)).
- **Problématique** : À compléter.

## 3. Objectifs scientifiques et techniques

- **Objectifs scientifiques** : À compléter.
- **Objectifs techniques** : À compléter.

## 4. Méthodologie

La démarche générale (collecte et évaluation des données, exploration, prétraitement, modélisation, entraînement et évaluation) est documentée dans [docs/methodology.md](docs/methodology.md).

- Le recensement et la validation des sources de données s'effectuent de manière centralisée dans [resources/data_sources/sources_de_donnees.md](resources/data_sources/sources_de_donnees.md).

## 5. Architecture générale

Le projet sépare clairement les données, les expérimentations exploratoires (`notebooks/`), le code modulaire (`src/`), les résultats (`results/`), les ressources (`resources/`) et la documentation (`docs/`). Les détails d'architecture sont maintenus dans [docs/architecture.md](docs/architecture.md).

## 6. Organisation des dossiers

```text
DLprojet/
│
├── data/
│   ├── raw/                  # Données originales brutes, non modifiées
│   ├── processed/            # Données nettoyées et préparées pour la modélisation
│   └── README.md             # Règles de gestion et préparation des données
│
├── notebooks/                # Notebooks Jupyter (EDA, tests, prototypage)
│
├── src/
│   ├── data/                 # Collecte, chargement et prétraitement des données
│   ├── models/               # Architectures des modèles de Deep Learning
│   ├── training/             # Scripts d'entraînement et gestion des hyperparamètres
│   └── evaluation/           # Évaluation, métriques et comparaison des modèles
│
├── results/
│   ├── figures/              # Graphiques, courbes d'apprentissage, visualisations
│   └── metrics/              # Métriques, tableaux comparatifs, résultats numériques
│
├── resources/
│   ├── data_sources/
│   │   ├── README.md         # Guide de contribution aux sources de données
│   │   └── sources_de_donnees.md  # Registre centralisé des datasets
│   ├── datasets/             # Datasets retenus (selon taille et licence)
│   ├── research_papers/      # Publications et articles scientifiques
│   ├── articles/             # Articles techniques complémentaires
│   ├── documentation/        # Documentation technique et méthodologique
│   └── useful_links.md       # Liens utiles centralisés
│
├── docs/                     # Documentation du projet (description, méthodologie, architecture, références)
│
├── tests/                    # Tests unitaires et de validation
│
├── requirements.txt          # Dépendances Python du projet
├── .gitignore                # Règles d'exclusion Git (Python, Jupyter, données/modèles volumineux)
└── README.md                 # Documentation principale du projet
```

### Accès rapides pour l'équipe

- **Registre des sources de données** : [resources/data_sources/sources_de_donnees.md](resources/data_sources/sources_de_donnees.md)
- **Évaluation des sources financières** : [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md)
- **Gestion des données** : [data/README.md](data/README.md)
- **Liens utiles** : [resources/useful_links.md](resources/useful_links.md)
- **Documentation** : [project_description.md](docs/project_description.md) · [methodology.md](docs/methodology.md) · [architecture.md](docs/architecture.md) · [references.md](docs/references.md)

## 7. Technologies utilisées

- **Langage** : Python (à préciser selon l'environnement retenu)
- **Expérimentation** : Jupyter Notebook
- **Gestion de versions** : Git & GitHub
- **Bibliothèques Deep Learning & Data Science** : À compléter dans [requirements.txt](requirements.txt) au fur et à mesure de l'ajout du code.

## 8. Instructions d'installation

1. Cloner le dépôt :
   ```bash
   git clone https://github.com/ayoubkhalal01-lab/DLprojet.git
   cd DLprojet
   ```
2. Créer et activer un environnement virtuel Python :
   ```bash
   python -m venv .venv
   # Sous Linux / macOS :
   source .venv/bin/activate
   # Sous Windows (PowerShell) :
   .venv\Scripts\Activate.ps1
   ```
3. Installer les dépendances (lorsqu'elles seront ajoutées dans `requirements.txt`) :
   ```bash
   pip install -r requirements.txt
   ```

## 9. Instructions d'exécution

- À compléter au fur et à mesure du développement des scripts dans `src/` et des notebooks dans `notebooks/`.

## 10. Membres de l'équipe

- **ayoubkhalal01-lab** (créateur du dépôt)
- **Autres membres** : À compléter

## 11. Workflow collaboratif Git

- Ne pas travailler directement sur `main`.
- Créer ou utiliser des branches dédiées par fonctionnalité ou chantier (ex. `data-sources` pour le recensement des données et la structuration des ressources).
- Mettre à jour [sources_de_donnees.md](resources/data_sources/sources_de_donnees.md) lors de l'identification de toute nouvelle source de données.
