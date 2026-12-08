# Sources de données du projet

## Objectif

Ce document centralise les sources de données identifiées dans le cadre du projet. Il permet à tous les membres de l'équipe de consulter les datasets proposés, leurs liens, leurs caractéristiques et leur état de validation.

## 1. Tableau des sources identifiées

| ID | Nom du dataset | Source / Organisme | Lien direct | Type de données | Période | Nombre d'observations | Format | Licence | Statut | Remarques |
|---|---|---|---|---|---|---|---|---|---|---|
| DS-001 | S&P 500 Daily OHLCV (`^GSPC`) | Yahoo Finance (`yfinance` / Chart API) | https://finance.yahoo.com/quote/%5EGSPC/ | Série temporelle financière journalière (OHLCV) | 1985-01-02 à 2026-12-07 (EOD complet) | 10 564 (EOD) / 10 504 (model-ready) | CSV / Parquet | Usage académique / recherche non commerciale | Validée | Collecté dans `data/raw/` et nettoyé sans fuite dans `data/processed/` (`2023-05-24` volume nul imputé causalement) |
| DS-002 | À compléter | À compléter | À compléter | À compléter | À compléter | À compléter | À compléter | À compléter | À étudier | À compléter |

## 2. Informations à renseigner pour chaque source

Pour chaque dataset identifié, renseigner les informations suivantes :

- **Nom du dataset** : À compléter
- **Plateforme ou organisme fournisseur** : À compléter
- **URL officielle ou lien de téléchargement** : À compléter
- **Description des données** : À compléter
- **Période couverte** : À compléter
- **Nombre d'observations** : À compléter
- **Nombre de variables** : À compléter
- **Format des fichiers** : À compléter
- **Fréquence des données** : À compléter
- **Valeurs manquantes éventuelles** : À compléter
- **Licence et conditions d'utilisation** : À compléter
- **Pertinence par rapport à la problématique du projet** : À compléter

### Modèle de fiche détaillée (à dupliquer par source)

```markdown
### DS-XXX — [Nom du dataset]

- **Nom du dataset** : À compléter
- **Plateforme ou organisme fournisseur** : À compléter
- **URL officielle ou lien de téléchargement** : À compléter
- **Description des données** : À compléter
- **Période couverte** : À compléter
- **Nombre d'observations** : À compléter
- **Nombre de variables** : À compléter
- **Format des fichiers** : À compléter
- **Fréquence des données** : À compléter
- **Valeurs manquantes éventuelles** : À compléter
- **Licence et conditions d'utilisation** : À compléter
- **Pertinence par rapport à la problématique du projet** : À compléter
- **Statut** : À étudier
```

## 3. Évaluation des sources

Chaque source proposée doit être évaluée selon les critères suivants :

- **La fiabilité de l'organisme fournisseur** : réputation institutionnelle ou scientifique, traçabilité de la collecte.
- **La qualité des données** : cohérence, complétude, présence de bruit ou d'anomalies, documentation associée.
- **La quantité de données disponibles** : volume suffisant pour l'entraînement et l'évaluation de modèles de Deep Learning.
- **La pertinence scientifique** : adéquation directe avec la problématique et les objectifs du projet.
- **La disponibilité des données** : facilité d'accès, stabilité du lien, conditions de téléchargement et contraintes légales/de licence.
- **La compatibilité avec les méthodes de Deep Learning** : structure exploitable (séries temporelles, images, texte, données tabulaires structurées, etc.) et faisabilité du prétraitement.

## 4. Statut des sources

Utiliser exclusivement les statuts suivants :

- **À étudier** : source identifiée, pas encore analysée.
- **En cours d'analyse** : qualité et pertinence en cours de vérification.
- **Validée** : source retenue pour le projet.
- **Rejetée** : source non adaptée au projet.

## 5. Remarques

Ce document sera mis à jour progressivement au fur et à mesure de la recherche. Il constitue une référence commune pour tous les membres de l'équipe.
