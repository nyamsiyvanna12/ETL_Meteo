"""
extract_openweathermap.py
--------------------------
Extraction des donnees meteo en temps reel depuis l'API OpenWeatherMap
(source secondaire retenue dans le document d'analyse : complement
de donnees en temps reel).

Necessite une cle API gratuite : https://openweathermap.org/api
A renseigner dans le fichier .env sous OWM_API_KEY.

Pour chaque ville suivie, on recupere la condition meteo actuelle
et on sauvegarde le resultat brut en CSV dans data/raw/.
"""

import sys
from pathlib import Path
from datetime import datetime

import requests
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parent.parent / "config"))
from config import VILLES, OWM_API_KEY, RAW_DIR
from logger import get_logger

logger = get_logger("extract_openweathermap")

URL_BASE = "https://api.openweathermap.org/data/2.5/weather"


def extraire_ville(ville: dict) -> dict:
    """Interroge l'API OpenWeatherMap pour UNE ville et retourne un dict de donnees brutes."""
    params = {
        "lat": ville["latitude"],
        "lon": ville["longitude"],
        "appid": OWM_API_KEY,
        "units": "metric",  # pour avoir directement des degres Celsius
        "lang": "fr",
    }

    logger.info(f"Appel API OpenWeatherMap pour {ville['ville']}")

    try:
        reponse = requests.get(URL_BASE, params=params, timeout=30)
        reponse.raise_for_status()
    except requests.exceptions.RequestException as erreur:
        logger.error(f"Echec de l'appel API pour {ville['ville']} : {erreur}")
        return None

    d = reponse.json()

    try:
        ligne = {
            "ville": ville["ville"],
            "latitude": ville["latitude"],
            "longitude": ville["longitude"],
            "date_heure": datetime.utcfromtimestamp(d["dt"]).strftime("%Y-%m-%d %H:%M:%S"),
            "temperature": d["main"].get("temp"),
            "temperature_min": d["main"].get("temp_min"),
            "temperature_max": d["main"].get("temp_max"),
            "humidite": d["main"].get("humidity"),
            "pression": d["main"].get("pressure"),
            "vitesse_vent": d.get("wind", {}).get("speed"),
            "direction_vent": d.get("wind", {}).get("deg"),
            "couverture_nuageuse": d.get("clouds", {}).get("all"),
            "libelle_condition": d["weather"][0]["main"] if d.get("weather") else None,
            "description_condition": d["weather"][0]["description"] if d.get("weather") else None,
            "nom_source": "OpenWeatherMap",
            "type_source": "API",
            "url_ou_fichier": URL_BASE,
        }
    except (KeyError, IndexError) as erreur:
        logger.error(f"Reponse inattendue de l'API pour {ville['ville']} : {erreur}")
        return None

    logger.info(f"Donnees recuperees pour {ville['ville']}")
    return ligne


def main():
    logger.info("=== DEBUT extraction OpenWeatherMap ===")

    if not OWM_API_KEY or OWM_API_KEY == "mets_ta_cle_api_ici":
        logger.error(
            "Cle API OpenWeatherMap manquante ou non configuree dans .env (OWM_API_KEY). "
            "Inscris-toi sur https://openweathermap.org/api pour obtenir une cle gratuite. Arret."
        )
        return

    if not VILLES:
        logger.error("Aucune ville configuree dans .env (variable VILLES). Arret.")
        return

    lignes = []
    for ville in VILLES:
        ligne = extraire_ville(ville)
        if ligne is not None:
            lignes.append(ligne)

    if not lignes:
        logger.error("Aucune donnee recuperee pour aucune ville. Arret.")
        return

    df_final = pd.DataFrame(lignes)

    horodatage = datetime.now().strftime("%Y%m%d_%H%M%S")
    chemin_sortie = RAW_DIR / f"openweathermap_{horodatage}.csv"
    df_final.to_csv(chemin_sortie, index=False, encoding="utf-8")

    logger.info(f"Extraction terminee : {len(df_final)} lignes -> {chemin_sortie}")
    logger.info("=== FIN extraction OpenWeatherMap ===")


if __name__ == "__main__":
    main()
