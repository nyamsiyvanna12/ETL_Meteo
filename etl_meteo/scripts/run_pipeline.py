"""
run_pipeline.py
----------------
Script ORCHESTRATEUR : execute tout le pipeline ETL dans l'ordre,
d'un seul coup. C'est le SEUL script que tu as besoin de lancer
au quotidien une fois que tout est configure.

Etapes executees dans l'ordre :
  1. Extraction Open-Meteo (API)
  2. Extraction OpenWeatherMap (API)
  3. Extraction CSV externes (si presents dans data/raw/csv_externes/)
  4. Nettoyage + transformation -> jeu de donnees propre
  5. Chargement dans l'entrepot PostgreSQL

Usage (depuis le dossier du projet, terminal ouvert) :
    python scripts/run_pipeline.py

Options :
    python scripts/run_pipeline.py --sans-api      (ignore les etapes 1 et 2,
                                                      utile si pas de cle API
                                                      ou pas internet)
    python scripts/run_pipeline.py --sans-postgres (fait tout sauf le chargement
                                                      final en base, utile pour
                                                      juste produire le CSV propre)
"""

import sys
import argparse
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
sys.path.append(str(Path(__file__).resolve().parent.parent / "config"))

from logger import get_logger

logger = get_logger("run_pipeline")


def main():
    parser = argparse.ArgumentParser(description="Pipeline ETL meteo - orchestrateur")
    parser.add_argument("--sans-api", action="store_true", help="Ignorer l'extraction via les API")
    parser.add_argument("--sans-postgres", action="store_true", help="Ne pas charger dans PostgreSQL")
    args = parser.parse_args()

    logger.info("##########################################################")
    logger.info("#  DEBUT DU PIPELINE ETL METEO                          #")
    logger.info("##########################################################")

    etapes_echouees = []

    if not args.sans_api:
        logger.info(">>> Etape 1/5 : extraction Open-Meteo")
        try:
            import extract_openmeteo
            extract_openmeteo.main()
        except Exception as erreur:
            logger.error(f"Etape extraction Open-Meteo en echec : {erreur}")
            etapes_echouees.append("extract_openmeteo")

        logger.info(">>> Etape 2/5 : extraction OpenWeatherMap")
        try:
            import extract_openweathermap
            extract_openweathermap.main()
        except Exception as erreur:
            logger.error(f"Etape extraction OpenWeatherMap en echec : {erreur}")
            etapes_echouees.append("extract_openweathermap")
    else:
        logger.info(">>> Etapes 1 et 2 ignorees (--sans-api)")

    logger.info(">>> Etape 3/5 : extraction des CSV externes (Kaggle/NOAA)")
    try:
        import extract_csv
        extract_csv.main()
    except Exception as erreur:
        logger.error(f"Etape extraction CSV en echec : {erreur}")
        etapes_echouees.append("extract_csv")

    logger.info(">>> Etape 4/5 : nettoyage et transformation")
    try:
        import clean_transform
        chemin_resultat = clean_transform.main()
        if chemin_resultat is None:
            etapes_echouees.append("clean_transform (aucune donnee produite)")
    except Exception as erreur:
        logger.error(f"Etape nettoyage en echec : {erreur}")
        etapes_echouees.append("clean_transform")

    if not args.sans_postgres:
        logger.info(">>> Etape 5/5 : chargement dans PostgreSQL")
        try:
            import load_to_postgres
            load_to_postgres.main()
        except Exception as erreur:
            logger.error(f"Etape chargement PostgreSQL en echec : {erreur}")
            etapes_echouees.append("load_to_postgres")
    else:
        logger.info(">>> Etape 5 ignoree (--sans-postgres)")

    logger.info("##########################################################")
    if etapes_echouees:
        logger.error(f"#  PIPELINE TERMINE AVEC DES ERREURS : {etapes_echouees}")
    else:
        logger.info("#  PIPELINE TERMINE AVEC SUCCES                         #")
    logger.info("##########################################################")


if __name__ == "__main__":
    main()
