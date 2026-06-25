# Pipeline ETL – Entrepôt de données météorologiques (Cameroun)

Ce projet contient les scripts ETL (Extraction, Transformation, Chargement)
pour le projet d'entrepôt de données météorologiques. Il correspond à la
partie : **Mise en place des scripts ETL, nettoyage des données, gestion
des valeurs manquantes et chargement de l'entrepôt PostgreSQL**.

---

## 1. Installation (à faire une seule fois)

### 1.1 Python
Si tu n'as pas encore installé Python : télécharge-le sur
https://www.python.org/downloads/ et **coche bien "Add python.exe to PATH"**
pendant l'installation.

Vérifie dans une invite de commande (cmd) :
```
python --version
```

### 1.2 PostgreSQL
Télécharge-le sur https://www.postgresql.org/download/windows/
Pendant l'installation, choisis un mot de passe pour l'utilisateur `postgres`
et **note-le**. Garde le port par défaut `5432`.

### 1.3 Crée la base de données
Ouvre **pgAdmin 4** (installé avec PostgreSQL), connecte-toi avec ton mot de
passe, puis :
1. Clic droit sur "Databases" → "Create" → "Database..."
2. Nom de la base : `meteo_dw`
3. Sauvegarder

### 1.4 Place ce dossier sur ta machine
Dézippe ce projet où tu veux, par exemple :
```
C:\Users\TON_NOM\Documents\etl_meteo
```

### 1.5 Ouvre une invite de commande DANS ce dossier
Dans l'explorateur Windows, ouvre le dossier `etl_meteo`, clique dans la barre
d'adresse en haut, tape `cmd` et appuie sur Entrée. Une invite de commande
s'ouvre directement dans ce dossier.

### 1.6 Crée un environnement virtuel Python (recommandé)
Un environnement virtuel évite de mélanger ce projet avec d'autres logiciels
Python sur ta machine.
```
python -m venv venv
venv\Scripts\activate
```
Tu dois voir `(venv)` apparaître au début de la ligne de commande.
**Important** : à chaque fois que tu rouvres une invite de commande pour ce
projet, il faudra retaper `venv\Scripts\activate` avant de lancer un script.

### 1.7 Installe les dépendances Python
Toujours dans l'invite de commande (avec `(venv)` actif) :
```
pip install -r requirements.txt
```
Attends que tout s'installe (quelques minutes selon ta connexion).

### 1.8 Configure le fichier .env
1. Fais une copie du fichier `.env.example` et renomme-la `.env`
   (attention : juste `.env`, sans `.example` à la fin)
2. Ouvre `.env` avec le Bloc-notes ou VS Code
3. Renseigne :
   - `PG_PASSWORD` : le mot de passe PostgreSQL choisi à l'étape 1.3
   - `OWM_API_KEY` : ta clé API gratuite OpenWeatherMap (crée un compte sur
     https://openweathermap.org/api, section "API keys")
   - Les autres valeurs (villes, dates) sont déjà pré-remplies, modifie-les
     si besoin

---

## 2. Utilisation au quotidien

### 2.1 Si tu as des fichiers CSV à traiter (Kaggle/NOAA)
Dépose-les dans le dossier :
```
data\raw\csv_externes\
```
Puis ouvre `scripts\extract_csv.py` et adapte le dictionnaire
`MAPPING_COLONNES` en fonction des noms de colonnes de TON fichier
(instructions détaillées en commentaire dans le fichier).

### 2.2 Lancer tout le pipeline d'un coup
Dans l'invite de commande (avec `(venv)` actif, dans le dossier du projet) :
```
python scripts\run_pipeline.py
```
Cela va, dans l'ordre :
1. Extraire les données depuis Open-Meteo (API)
2. Extraire les données depuis OpenWeatherMap (API)
3. Lire les fichiers CSV externes déposés dans `data\raw\csv_externes\`
4. Nettoyer et transformer tout ça en un jeu de données propre
5. Charger le résultat dans la base PostgreSQL `meteo_dw`

### 2.3 Options utiles
- Pas envie d'utiliser les API pour le moment (juste tester avec des CSV) :
  ```
  python scripts\run_pipeline.py --sans-api
  ```
- Juste produire le fichier propre sans toucher à PostgreSQL :
  ```
  python scripts\run_pipeline.py --sans-postgres
  ```

### 2.4 Lancer une seule étape (pour déboguer)
```
python scripts\extract_openmeteo.py
python scripts\extract_openweathermap.py
python scripts\extract_csv.py
python scripts\clean_transform.py
python scripts\load_to_postgres.py
```

---

## 3. Où regarder les résultats

| Dossier | Contenu |
|---|---|
| `data\raw\` | Données brutes extraites (une trace par exécution) |
| `data\processed\` | Le(s) jeu(x) de données PROPRE(S), prêts pour le chargement |
| `data\rejected\` | Les lignes rejetées avec la raison exacte du rejet |
| `logs\` | Journal détaillé de chaque exécution (un fichier par jour) |

Dans PostgreSQL (via pgAdmin), tu trouveras dans la base `meteo_dw` :
- `dim_temps`, `dim_geographie`, `dim_condition`, `dim_source` (dimensions)
- `fait_mesures_meteo` (table de faits)

---

## 4. Structure du projet

```
etl_meteo\
├── .env.example          <- modèle de configuration (à copier en .env)
├── requirements.txt       <- liste des dépendances Python
├── README.md              <- ce fichier
├── config\
│   └── config.py          <- lecture centralisée de la configuration
├── scripts\
│   ├── logger.py                  <- journalisation partagée
│   ├── extract_openmeteo.py       <- extraction API Open-Meteo
│   ├── extract_openweathermap.py  <- extraction API OpenWeatherMap
│   ├── extract_csv.py             <- lecture des CSV Kaggle/NOAA
│   ├── clean_transform.py         <- nettoyage + transformation
│   ├── load_to_postgres.py        <- chargement dans l'entrepôt
│   └── run_pipeline.py            <- orchestrateur (lance tout dans l'ordre)
├── sql\
│   └── create_schema.sql  <- création du schéma en étoile PostgreSQL
├── data\
│   ├── raw\                <- données brutes
│   ├── processed\          <- données propres
│   └── rejected\           <- lignes rejetées + raison
└── logs\                   <- journaux d'exécution
```

---

## 5. En cas de problème

- **"python n'est pas reconnu"** : Python n'a pas été ajouté au PATH lors de
  l'installation. Réinstalle Python en cochant "Add python.exe to PATH".
- **Erreur de connexion PostgreSQL** : vérifie que le service PostgreSQL est
  démarré (cherche "Services" dans Windows, regarde si "postgresql-x64-..."
  est en cours d'exécution) et que `PG_PASSWORD` dans `.env` est correct.
- **Erreur 401/403 sur OpenWeatherMap** : la clé API met parfois jusqu'à 1-2
  heures pour s'activer après la création du compte. Réessaie plus tard, ou
  utilise `--sans-api` en attendant.
- **`pip install` échoue** : vérifie ta connexion internet, et que tu as bien
  activé l'environnement virtuel (`venv\Scripts\activate`).
