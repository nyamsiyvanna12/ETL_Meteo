# Entrepôt de Données Météorologiques du Cameroun (2006 - 2026)

Ce projet est une solution complète d'entrepôt de données (Data Warehouse) pour l'analyse historique et la prédiction météorologique au **Cameroun** de **2006 à 2026**. Il s'appuie sur le framework de Business Intelligence avec une architecture de schéma en étoile, alimenté par **GeoNames** pour les localisations et **Open-Meteo** pour les observations historiques et en temps réel.

L'application expose également un **port ouvert (API REST)** pour permettre la récupération en temps réel des données météorologiques tout en les archivant dans la base de données.

---

## 🏛️ Architecture de l'Entrepôt de Données

Le modèle décisionnel est structuré sous forme de **schéma en étoile** :

1. **`fact_mesures_meteo` (Table de faits centrale)** : Contient les mesures physiques (température moyenne, min, max, vitesse/direction du vent, humidité, pression, précipitations, couverture nuageuse).
2. **`dim_temps` (Dimension Temps)** : Gère les attributs de date, heure, jour, mois, trimestre, année, week-end, et les saisons du Cameroun (Saison des Pluies de mi-mars à mi-novembre, Saison Sèche le reste de l'année).
3. **`dim_lieu` (Dimension Lieu)** : Contient les localités issues de GeoNames (ville, région administrative camerounaise, pays, latitude, longitude, altitude, fuseau horaire).
4. **`dim_condition_meteo` (Dimension Condition)** : Référence les conditions WMO (Soleil, Nuageux, Brouillard, Pluie, Orage, Grêle, etc.) avec leur intensité.
5. **`dim_source_donnee` (Dimension Source)** : Trace la provenance de la mesure (Open-Meteo Archive, Open-Meteo Realtime, GeoNames).

---

## ⚙️ Composants du Projet

- **`schema.sql`** : Script DDL de création des tables PostgreSQL avec contraintes d'unicité et index de performance analytiques (`idx_fact_temps`, `idx_fact_lieu`).
- **`init_db.py`** : Script d'initialisation de la base de données. Crée les tables et pré-remplit les dimensions (notamment toutes les dates de 2006 à 2026 pour optimiser les jointures de l'ETL).
- **`load_locations.py`** : Charge les localités peuplées du Cameroun (~14 374 lieux issus de GeoNames) dans `dim_lieu` en traduisant les codes administratifs en régions camerounaises réelles.
- **`etl_weather.py`** : Pipeline ETL qui extrait les données historiques (2006 - 2026) depuis l'API Open-Meteo par lots (batchs) pour les charger dans la table de faits.
- **`api.py`** : Serveur FastAPI (port `8000`) pour consulter l'entrepôt et récupérer/enregistrer la météo en temps réel.

---

## 🚀 Guide d'Installation et d'Utilisation

### 1. Prérequis
Assurez-vous que **PostgreSQL** est installé et démarré sur votre machine.
La base de données doit être accessible localement avec l'utilisateur `postgres` et le mot de passe `postgres` (configurés par défaut).

### 2. Configuration de l'environnement virtuel et installation
Exécutez les commandes suivantes dans le dossier `ETL_Meteo` :

```bash
# Activation de l'environnement virtuel
python3 -m venv venv
source venv/bin/activate

# Installation des dépendances
pip install -r requirements.txt
```

### 3. Initialisation de la base de données
Créez la base de données `meteo_cameroun` (si ce n'est pas déjà fait) et initialisez le schéma :

```bash
# Créer la base si besoin
PGPASSWORD=postgres psql -U postgres -h localhost -c "CREATE DATABASE meteo_cameroun;"

# Initialiser le schéma et pré-remplir les tables de dimensions temporelles
python init_db.py
```

### 4. Chargement des données géographiques (GeoNames)
Le fichier `CM.txt` contenant les localités du Cameroun doit être présent dans le dossier parent (téléchargé et extrait depuis GeoNames) :

```bash
# Charger les ~14 000 villes et villages dans la table dim_lieu
python load_locations.py
```

### 5. Lancement de l'ETL historique (Test sur échantillon)
Conformément aux consignes de l'encadreur, pour éviter de saturer le VPS ou de dépasser les quotas de l'API Open-Meteo, l'ETL est configurable. Vous pouvez le tester sur un **échantillon de 5 localités** :

```bash
# Télécharger et charger l'historique météo 2006-2026 pour 5 localités de test
python etl_weather.py --limit 5 --start 2006-01-01 --end 2026-06-26
```

*Note : Pour charger l'intégralité des localités du Cameroun, passez `--limit 0`.*

### 6. Lancement de l'API (Port ouvert temps réel)
Lancez le serveur d'API sur le port `8000` :

```bash
uvicorn api:app --host 0.0.0.0 --port 8000 --reload
```

Accédez aux interfaces suivantes :
- **Page d'accueil de l'entrepôt (Dashboard de statistiques)** : `http://localhost:8000/`
- **Documentation API interactive (Swagger UI)** : `http://localhost:8000/docs`

---

## 📡 Endpoints de l'API

- **`GET /locations`** : Liste les villes chargées. Paramètres optionnels : `ville` (nom), `region` (région administrative), `limit` (nombre de résultats).
- **`GET /weather/historical`** : Récupère les données historiques de l'entrepôt pour une ville spécifique entre deux dates.
- **`GET /weather/realtime`** : **Récupère en temps réel** la météo pour une ville (via Open-Meteo Forecast API), **l'enregistre automatiquement en base de données** pour enrichir l'entrepôt, et retourne l'observation structurée au client.