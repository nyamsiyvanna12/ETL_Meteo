"""
extract_csv.py
--------------
Lecture des fichiers CSV externes (Kaggle, NOAA, exports Meteostat...)
deposes manuellement dans data/raw/csv_externes/.

IMPORTANT : Les fichiers CSV provenant de sources differentes n'ont presque
jamais les memes noms de colonnes. Ce script fait une etape de RENOMMAGE
via un dictionnaire de correspondance (MAPPING_COLONNES) que tu dois adapter
a TON fichier reel.

Marche a suivre :
1. Depose ton/tes fichier(s) CSV dans : data/raw/csv_externes/
2. Ouvre ton CSV et regarde les noms de ses colonnes (premiere ligne)
3. Complete le dictionnaire MAPPING_COLONNES ci-dessous pour faire
   correspondre "nom de colonne dans ton fichier" -> "nom standard du projet"
4. Lance ce script

Ce script ne fait QUE lire et renommer/harmoniser les colonnes brutes.
Le nettoyage approfondi (valeurs manquantes, doublons...) se fait
dans clean_transform.py
"""

import sys
from pathlib import Path
from datetime import datetime

import pandas as pd

sys.path.append(str(Path(__file__).resolve().parent.parent / "config"))
from config import RAW_DIR
from logger import get_logger

logger = get_logger("extract_csv")

DOSSIER_CSV_EXTERNES = RAW_DIR / "csv_externes"
DOSSIER_CSV_EXTERNES.mkdir(parents=True, exist_ok=True)

# ============================================================
# A ADAPTER : mets ici la correspondance entre les colonnes de TON fichier
# (a gauche, EXACTEMENT comme ecrit dans ton CSV) et le nom standard du
# projet (a droite, NE PAS CHANGER les noms de droite).
#
# Exemple si ton CSV Kaggle a des colonnes "DATE", "TEMP", "CITY" :
#   MAPPING_COLONNES = {
#       "DATE": "date_heure",
#       "TEMP": "temperature",
#       "CITY": "ville",
#   }
# ============================================================
MAPPING_COLONNES = {
    # "NOM_COLONNE_DANS_TON_FICHIER": "nom_standard_projet",
    "date": "date_heure",
    "ville": "ville",
    "city": "ville",
    "temp": "temperature",
    "temperature": "temperature",
    "tmin": "temperature_min",
    "tmax": "temperature_max",
    "humidity": "humidite",
    "humidite": "humidite",
    "pressure": "pression",
    "pression": "pression",
    "wind_speed": "vitesse_vent",
    "vitesse_vent": "vitesse_vent",
    "wind_dir": "direction_vent",
    "precip": "precipitation",
    "precipitation": "precipitation",
    "prcp": "precipitation",
    "lat": "latitude",
    "latitude": "latitude",
    "lon": "longitude",
    "longitude": "longitude",
}


def lire_fichier_csv(chemin: Path) -> pd.DataFrame:
    """Lit un fichier CSV externe et harmonise les noms de colonnes."""
    logger.info(f"Lecture du fichier : {chemin.name}")

    try:
        df = pd.read_csv(chemin, encoding="utf-8")
    except UnicodeDecodeError:
        # certains fichiers NOAA/Kaggle sont en latin-1
        logger.warning(f"Encodage UTF-8 echoue pour {chemin.name}, essai en latin-1")
        df = pd.read_csv(chemin, encoding="latin-1")

    # Harmonisation des noms de colonnes : minuscule + suppression espaces
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]

    # Renommage via le dictionnaire de correspondance
    colonnes_renommees = {c: MAPPING_COLONNES[c] for c in df.columns if c in MAPPING_COLONNES}
    df = df.rename(columns=colonnes_renommees)

    colonnes_non_reconnues = [c for c in df.columns if c not in MAPPING_COLONNES.values()]
    if colonnes_non_reconnues:
        logger.warning(
            f"Colonnes non mappees dans {chemin.name} (ignorees ou a ajouter au mapping) : "
            f"{colonnes_non_reconnues}"
        )

    df["nom_source"] = chemin.stem
    df["type_source"] = "CSV"
    df["url_ou_fichier"] = str(chemin)

    logger.info(f"{len(df)} lignes lues depuis {chemin.name}")
    return df


def main():
    logger.info("=== DEBUT extraction CSV externes ===")

    fichiers = list(DOSSIER_CSV_EXTERNES.glob("*.csv"))

    if not fichiers:
        logger.warning(
            f"Aucun fichier CSV trouve dans {DOSSIER_CSV_EXTERNES}. "
            "Depose tes fichiers Kaggle/NOAA dans ce dossier puis relance ce script."
        )
        return

    toutes_les_donnees = []
    for fichier in fichiers:
        df = lire_fichier_csv(fichier)
        if not df.empty:
            toutes_les_donnees.append(df)

    if not toutes_les_donnees:
        logger.error("Aucune donnee lue. Arret.")
        return

    df_final = pd.concat(toutes_les_donnees, ignore_index=True)

    horodatage = datetime.now().strftime("%Y%m%d_%H%M%S")
    chemin_sortie = RAW_DIR / f"csv_externes_harmonise_{horodatage}.csv"
    df_final.to_csv(chemin_sortie, index=False, encoding="utf-8")

    logger.info(f"Extraction terminee : {len(df_final)} lignes au total -> {chemin_sortie}")
    logger.info("=== FIN extraction CSV externes ===")


if __name__ == "__main__":
    main()
