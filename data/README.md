# Organisation des données

Ce dossier centralise les jeux de données utilisés dans le cadre du projet **DLprojet**, en séparant strictement les données brutes des données préparées pour la modélisation.

## 1. Rôle de chaque dossier

- **`raw/`** : contient les données originales téléchargées depuis les différentes sources identifiées, **sans aucune modification**. Ces fichiers servent de référence immuable.
- **`processed/`** : contient les données nettoyées, transformées, encodées ou découpées (entraînement / validation / test), prêtes pour les expérimentations et l'entraînement des modèles de Deep Learning.

## 2. Formats de données utilisés

- **Données brutes (`raw/`)** : À compléter selon les sources validées (ex. CSV, Parquet, JSON, images, séries temporelles, archives, etc.).
- **Données traitées (`processed/`)** : À compléter selon le pipeline de prétraitement retenu dans [src/data/](../src/data/).

## 3. Étapes de préparation

Les scripts de préparation doivent être placés dans [src/data/](../src/data/) afin de garantir la reproductibilité :

1. **Collecte / Téléchargement** : récupération des données depuis une source validée dans [sources_de_donnees.md](../resources/data_sources/sources_de_donnees.md).
2. **Validation initiale** : vérification du schéma, des types, des valeurs manquantes et des doublons.
3. **Nettoyage et normalisation** : traitement des valeurs aberrantes ou manquantes, mise à l'échelle et formatage.
4. **Découpage et sauvegarde** : génération des ensembles d'entraînement, de validation et de test dans `data/processed/`.

## 4. Règles de stockage des datasets

- **Ne jamais modifier manuellement** les fichiers présents dans `data/raw/`.
- **Ne pas versionner les datasets volumineux sur Git** : les dossiers `data/raw/` et `data/processed/` (hors fichiers `.gitkeep` et documentation) sont exclus via `.gitignore` afin de préserver la légèreté du dépôt.
- **Traçabilité obligatoire** : toute nouvelle source de données doit être documentée dans [resources/data_sources/sources_de_donnees.md](../resources/data_sources/sources_de_donnees.md) avant intégration.
- **Respect des licences** : vérifier les conditions d'utilisation et de redistribution avant tout partage interne ou externe.
