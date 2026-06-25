"""
config.py
----------
Module central de configuration du pipeline ETL.
Lit les parametres depuis le fichier .env et les rend disponibles
pour tous les autres scripts (extraction, transformation, chargement).

Ce fichier ne doit PAS etre modifie pour changer les mots de passe ou cles API :
modifie plutot le fichier .env a la racine du projet.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Racine du projet (dossier qui contient ce fichier config.py -> on remonte d'un niveau)
BASE_DIR = Path(__file__).resolve().parent.parent

# Chargement du fichier .env situe a la racine du projet
load_dotenv(BASE_DIR / ".env")

# ----------------------------
# Connexion PostgreSQL
# ----------------------------
PG_HOST = os.getenv("PG_HOST", "localhost")
PG_PORT = os.getenv("PG_PORT", "5432")
PG_DATABASE = os.getenv("PG_DATABASE", "meteo_dw")
PG_USER = os.getenv("PG_USER", "postgres")
PG_PASSWORD = os.getenv("PG_PASSWORD", "")

PG_CONN_STRING = (
    f"postgresql+psycopg2://{PG_USER}:{PG_PASSWORD}@{PG_HOST}:{PG_PORT}/{PG_DATABASE}"
)

# ----------------------------
# Cle API OpenWeatherMap
# ----------------------------
OWM_API_KEY = os.getenv("OWM_API_KEY", "")

# ----------------------------
# Villes suivies (Cameroun)
# Format attendu dans .env : "Ville,lat,lon;Ville2,lat2,lon2"
# ----------------------------
def get_villes():
    """Retourne la liste des villes suivies sous forme de liste de dictionnaires."""
    raw = os.getenv("VILLES", "")
    villes = []
    if not raw:
        return villes
    for entree in raw.split(";"):
        entree = entree.strip()
        if not entree:
            continue
        nom, lat, lon = entree.split(",")
        villes.append({
            "ville": nom.strip(),
            "latitude": float(lat.strip()),
            "longitude": float(lon.strip()),
        })
    return villes

VILLES = get_villes()

# ----------------------------
# Periode d'historique (Open-Meteo)
# ----------------------------
DATE_DEBUT = os.getenv("DATE_DEBUT", "2023-01-01")
DATE_FIN = os.getenv("DATE_FIN", "2026-06-23")

# ----------------------------
# Chemins des dossiers de donnees
# ----------------------------
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
REJECTED_DIR = DATA_DIR / "rejected"
LOGS_DIR = BASE_DIR / "logs"

# Creation automatique des dossiers s'ils n'existent pas
for dossier in [RAW_DIR, PROCESSED_DIR, REJECTED_DIR, LOGS_DIR]:
    dossier.mkdir(parents=True, exist_ok=True)
