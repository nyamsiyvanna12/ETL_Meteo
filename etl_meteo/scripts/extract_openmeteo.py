"""
extract_openmeteo.py
--------------------
Extraction des donnees historiques depuis l'API Open-Meteo
(source principale retenue dans le document d'analyse : gratuite,
sans cle d'acces, historique depuis 1940, couvre le Cameroun).

Pour chaque ville suivie (definie dans .env), on recupere l'historique
meteo journalier entre DATE_DEBUT et DATE_FIN, et on sauvegarde
le resultat brut en CSV dans data/raw/.

Documentation API : https://open-meteo.com/en/docs/historical-weather-api
"""

import sys
from pathlib import Path
from datetime import datetime

import requests
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parent.parent / "config"))
from config import VILLES, DATE_DEBUT, DATE_FIN, RAW_DIR
from logger import get_logger

logger = get_logger("extract_openmeteo")

URL_BASE = "https://archive-api.open-meteo.com/v1/archive"

# Variables journalieres demandees a l'API (mappees plus tard vers notre dictionnaire de donnees)
VARIABLES_JOURNALIERES = [
    "temperature_2m_max",
    "temperature_2m_min",
    "temperature_2m_mean",
    "relative_humidity_2m_mean",
    "surface_pressure_mean",
    "wind_speed_10m_max",
    "wind_direction_10m_dominant",
    "precipitation_sum",
    "cloud_cover_mean",
]


def extraire_ville(ville: dict) -> pd.DataFrame:
    """Interroge l'API Open-Meteo pour UNE ville et retourne un DataFrame brut."""
    params = {
        "latitude": ville["latitude"],
        "longitude": ville["longitude"],
        "start_date": DATE_DEBUT,
        "end_date": DATE_FIN,
        "daily": ",".join(VARIABLES_JOURNALIERES),
        "timezone": "Africa/Douala",
    }

    logger.info(f"Appel API Open-Meteo pour {ville['ville']} ({DATE_DEBUT} -> {DATE_FIN})")

    try:
        reponse = requests.get(URL_BASE, params=params, timeout=30)
        reponse.raise_for_status()
    except requests.exceptions.RequestException as erreur:
        logger.error(f"Echec de l'appel API pour {ville['ville']} : {erreur}")
        return pd.DataFrame()

    donnees = reponse.json()

    if "daily" not in donnees:
        logger.warning(f"Pas de donnees journalieres retournees pour {ville['ville']}")
        return pd.DataFrame()

    df = pd.DataFrame(donnees["daily"])
    df["ville"] = ville["ville"]
    df["latitude"] = ville["latitude"]
    df["longitude"] = ville["longitude"]
    df["nom_source"] = "Open-Meteo"
    df["type_source"] = "API"
    df["url_ou_fichier"] = URL_BASE

    logger.info(f"{len(df)} lignes recuperees pour {ville['ville']}")
    return df


def main():
    logger.info("=== DEBUT extraction Open-Meteo ===")

    if not VILLES:
        logger.error("Aucune ville configuree dans .env (variable VILLES). Arret.")
        return

    toutes_les_donnees = []
    for ville in VILLES:
        df_ville = extraire_ville(ville)
        if not df_ville.empty:
            toutes_les_donnees.append(df_ville)

    if not toutes_les_donnees:
        logger.error("Aucune donnee recuperee pour aucune ville. Arret.")
        return

    df_final = pd.concat(toutes_les_donnees, ignore_index=True)

    horodatage = datetime.now().strftime("%Y%m%d_%H%M%S")
    chemin_sortie = RAW_DIR / f"openmeteo_{horodatage}.csv"
    df_final.to_csv(chemin_sortie, index=False, encoding="utf-8")

    logger.info(f"Extraction terminee : {len(df_final)} lignes au total -> {chemin_sortie}")
    logger.info("=== FIN extraction Open-Meteo ===")


if __name__ == "__main__":
    main()
