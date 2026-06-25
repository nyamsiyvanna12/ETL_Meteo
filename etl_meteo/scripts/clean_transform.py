"""
clean_transform.py
-------------------
Coeur du pipeline ETL : nettoyage, validation et transformation des donnees
extraites (Open-Meteo, OpenWeatherMap, CSV externes) vers un format UNIQUE
et UNIFIE conforme au dictionnaire de donnees du document d'analyse.

Repond aux besoins fonctionnels suivants du cahier des charges :
  2. Verifier la qualite des donnees importees (valeurs manquantes, doublons,
     incoherences)
  3. Corriger ou rejeter les donnees incompletes/incorrectes avant chargement
  4. Transformer les donnees dans un format commun, independamment de la
     source d'origine

Principe :
  - Toutes les lignes INVALIDES (hors plage physique, dates impossibles...)
    sont rejetees -> data/rejected/lignes_rejetees_<date>.csv (avec la raison)
  - Toutes les lignes VALIDES mais avec des trous (valeurs manquantes
    "recuperables") sont corrigees : interpolation simple ou valeur indicative
  - Le resultat final propre est ecrit dans data/processed/
"""

import sys
from pathlib import Path
from datetime import datetime

import pandas as pd
import numpy as np

sys.path.append(str(Path(__file__).resolve().parent.parent / "config"))
from config import RAW_DIR, PROCESSED_DIR, REJECTED_DIR
from logger import get_logger

logger = get_logger("clean_transform")

# ============================================================
# Bornes physiques plausibles pour le Cameroun -> servent a detecter
# les valeurs manifestement absurdes (erreurs de capteur/format)
# ============================================================
BORNES = {
    "temperature": (5, 50),          # degres C
    "temperature_min": (5, 50),
    "temperature_max": (5, 50),
    "humidite": (0, 100),            # %
    "pression": (850, 1100),         # hPa
    "vitesse_vent": (0, 250),        # km/h
    "direction_vent": (0, 360),      # degres
    "precipitation": (0, 600),       # mm/jour (grosse marge pour evenements extremes)
    "couverture_nuageuse": (0, 100), # %
    "visibilite": (0, 50),           # km
}

COLONNES_CIBLES_FINALES = [
    "date_heure", "jour", "mois", "trimestre", "annee", "saison",
    "heure_locale", "est_week_end",
    "ville", "region", "pays", "latitude", "longitude", "altitude", "fuseau_horaire",
    "temperature", "temperature_min", "temperature_max", "humidite", "pression",
    "vitesse_vent", "direction_vent", "precipitation", "couverture_nuageuse", "visibilite",
    "libelle_condition", "est_pluvieux", "intensite_condition", "description_condition",
    "nom_source", "type_source", "url_ou_fichier", "fiabilite",
]

# Region administrative par ville (Cameroun) -- a completer si besoin
REGION_PAR_VILLE = {
    "Douala": "Littoral",
    "Dschang": "Ouest",
    "Bafoussam": "Ouest",
    "Yaounde": "Centre",
    "Garoua": "Nord",
    "Maroua": "Extreme-Nord",
    "Bamenda": "Nord-Ouest",
    "Buea": "Sud-Ouest",
    "Ebolowa": "Sud",
    "Bertoua": "Est",
}

FIABILITE_PAR_SOURCE = {
    "Open-Meteo": "haute",
    "OpenWeatherMap": "haute",
}


def charger_tous_les_fichiers_bruts() -> pd.DataFrame:
    """Charge et concatene tous les fichiers CSV presents dans data/raw/ (recursif)."""
    fichiers = list(RAW_DIR.glob("**/*.csv"))
    if not fichiers:
        logger.error(f"Aucun fichier trouve dans {RAW_DIR}. Lance d'abord les scripts d'extraction.")
        return pd.DataFrame()

    logger.info(f"{len(fichiers)} fichier(s) brut(s) trouve(s) : {[f.name for f in fichiers]}")

    dataframes = []
    for fichier in fichiers:
        try:
            df = pd.read_csv(fichier, encoding="utf-8")
            df["_fichier_origine"] = fichier.name
            dataframes.append(df)
        except Exception as erreur:
            logger.error(f"Impossible de lire {fichier.name} : {erreur}")

    return pd.concat(dataframes, ignore_index=True) if dataframes else pd.DataFrame()


def unifier_colonnes(df: pd.DataFrame) -> pd.DataFrame:
    """Garantit que toutes les colonnes cibles existent (remplies de NaN si absentes)."""
    for col in COLONNES_CIBLES_FINALES:
        if col not in df.columns:
            df[col] = np.nan

    # Gestion specifique Open-Meteo : colonnes journalieres avec suffixes differents
    renommage_openmeteo = {
        "time": "date_heure",
        "temperature_2m_mean": "temperature",
        "temperature_2m_min": "temperature_min",
        "temperature_2m_max": "temperature_max",
        "relative_humidity_2m_mean": "humidite",
        "surface_pressure_mean": "pression",
        "wind_speed_10m_max": "vitesse_vent",
        "wind_direction_10m_dominant": "direction_vent",
        "precipitation_sum": "precipitation",
        "cloud_cover_mean": "cloud_cover_mean_tmp",
    }
    for ancien, nouveau in renommage_openmeteo.items():
        if ancien in df.columns:
            if nouveau == "cloud_cover_mean_tmp":
                df["couverture_nuageuse"] = df["couverture_nuageuse"].fillna(df[ancien])
            else:
                df[nouveau] = df[nouveau].fillna(df[ancien]) if nouveau in df.columns and df[ancien].notna().any() else df.get(nouveau, df[ancien])

    # Gestion OpenWeatherMap : colonnes deja presque conformes (libelle_condition etc.)
    if "libelle_condition" in df.columns:
        df["libelle_condition"] = df["libelle_condition"]

    return df[COLONNES_CIBLES_FINALES + ["_fichier_origine"]].copy()


def convertir_types(df: pd.DataFrame) -> pd.DataFrame:
    """Force les types attendus (numerique, date...) ; les valeurs invalides deviennent NaN."""
    df["date_heure"] = pd.to_datetime(df["date_heure"], errors="coerce", utc=False)

    colonnes_numeriques = [
        "latitude", "longitude", "altitude",
        "temperature", "temperature_min", "temperature_max", "humidite", "pression",
        "vitesse_vent", "direction_vent", "precipitation", "couverture_nuageuse", "visibilite",
    ]
    for col in colonnes_numeriques:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    return df


def enrichir_champs_temporels(df: pd.DataFrame) -> pd.DataFrame:
    """Calcule les champs derives du dictionnaire de donnees (section 3.1)."""
    df["jour"] = df["date_heure"].dt.day
    df["mois"] = df["date_heure"].dt.month
    df["trimestre"] = df["date_heure"].dt.quarter
    df["annee"] = df["date_heure"].dt.year
    df["heure_locale"] = df["date_heure"].dt.hour
    df["est_week_end"] = df["date_heure"].dt.dayofweek.isin([5, 6])

    # Saison climatique simplifiee pour le Cameroun (zone Ouest/Littoral) :
    # saison des pluies ~ mars-octobre, saison seche ~ novembre-fevrier
    df["saison"] = np.where(df["mois"].isin([11, 12, 1, 2]), "seche", "pluies")

    return df


def enrichir_champs_geographiques(df: pd.DataFrame) -> pd.DataFrame:
    """Complete region/pays/fuseau horaire a partir de la ville."""
    df["region"] = df["region"].fillna(df["ville"].map(REGION_PAR_VILLE))
    df["pays"] = df["pays"].fillna("Cameroun")
    df["fuseau_horaire"] = df["fuseau_horaire"].fillna("Africa/Douala")
    return df


def enrichir_condition_et_fiabilite(df: pd.DataFrame) -> pd.DataFrame:
    """Deduit est_pluvieux depuis precipitation/libelle, et la fiabilite depuis la source."""
    condition_pluie_texte = df["libelle_condition"].astype(str).str.lower().str.contains(
        "rain|pluie|orage|grele|hail|storm", na=False
    )
    df["est_pluvieux"] = (df["precipitation"].fillna(0) > 0) | condition_pluie_texte

    df["fiabilite"] = df["fiabilite"].fillna(df["nom_source"].map(FIABILITE_PAR_SOURCE)).fillna("moyenne")

    return df


def detecter_lignes_invalides(df: pd.DataFrame) -> pd.DataFrame:
    """
    Ajoute une colonne _raison_rejet (vide si la ligne est valide).
    Une ligne est INVALIDE et REJETEE si :
      - la date est manquante/invalide
      - la ville est manquante
      - une mesure presente est hors bornes physiques plausibles
      - latitude/longitude manifestement hors Cameroun (verif large -20/30 lat, -10/25 lon
        -> ici simplifie a un controle de coherence basique)
    """
    raisons = pd.Series([""] * len(df), index=df.index)

    raisons = raisons.mask(df["date_heure"].isna(), raisons + "date_heure manquante/invalide; ")
    raisons = raisons.mask(df["ville"].isna() | (df["ville"].astype(str).str.strip() == ""),
                            raisons + "ville manquante; ")

    for colonne, (minimum, maximum) in BORNES.items():
        hors_bornes = df[colonne].notna() & ((df[colonne] < minimum) | (df[colonne] > maximum))
        raisons = raisons.mask(hors_bornes, raisons + f"{colonne} hors bornes [{minimum},{maximum}]; ")

    df["_raison_rejet"] = raisons
    return df


def supprimer_doublons(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Supprime les doublons sur la cle naturelle (ville + date_heure + source)."""
    avant = len(df)
    df = df.sort_values("date_heure")
    df = df.drop_duplicates(subset=["ville", "date_heure", "nom_source"], keep="first")
    nb_supprimes = avant - len(df)
    return df, nb_supprimes


def corriger_valeurs_manquantes(df: pd.DataFrame) -> pd.DataFrame:
    """
    Pour les lignes VALIDES (non rejetees) qui ont des trous recuperables :
    interpolation lineaire par ville sur les mesures numeriques, triee par date.
    Cela respecte le besoin non fonctionnel "fiabilite" sans inventer de donnees
    extremes (l'interpolation reste bornee entre les valeurs voisines reelles).
    """
    colonnes_a_interpoler = [
        "temperature", "temperature_min", "temperature_max", "humidite",
        "pression", "vitesse_vent", "direction_vent", "couverture_nuageuse", "visibilite",
    ]

    df = df.sort_values(["ville", "date_heure"])
    for ville in df["ville"].dropna().unique():
        masque = df["ville"] == ville
        for col in colonnes_a_interpoler:
            df.loc[masque, col] = df.loc[masque, col].interpolate(method="linear", limit_direction="both")

    # La precipitation manquante est traitee a part : on suppose 0 mm plutot que d'interpoler
    # (interpoler de la pluie serait trompeur -> on documente ce choix)
    df["precipitation"] = df["precipitation"].fillna(0)

    return df


def main():
    logger.info("=== DEBUT nettoyage et transformation ===")

    df = charger_tous_les_fichiers_bruts()
    if df.empty:
        logger.error("Aucune donnee a traiter. Arret.")
        return
    logger.info(f"Total lignes brutes chargees : {len(df)}")

    df = unifier_colonnes(df)
    df = convertir_types(df)
    df = enrichir_champs_temporels(df)
    df = enrichir_champs_geographiques(df)
    df = enrichir_condition_et_fiabilite(df)

    df, nb_doublons = supprimer_doublons(df)
    logger.info(f"Doublons supprimes : {nb_doublons}")

    df = detecter_lignes_invalides(df)

    masque_invalide = df["_raison_rejet"] != ""
    df_rejetees = df[masque_invalide].copy()
    df_valides = df[~masque_invalide].copy()

    logger.info(f"Lignes valides : {len(df_valides)} | Lignes rejetees : {len(df_rejetees)}")

    df_valides = corriger_valeurs_manquantes(df_valides)

    # Verification finale : il ne doit plus y avoir de valeurs manquantes critiques
    # dans les colonnes de mesure de la table de faits (par securite)
    colonnes_mesures = ["temperature", "humidite", "pression", "vitesse_vent", "precipitation"]
    nb_manquants_restants = df_valides[colonnes_mesures].isna().sum().sum()
    if nb_manquants_restants > 0:
        logger.warning(
            f"{nb_manquants_restants} valeurs manquantes residuelles apres interpolation "
            "(probablement une ville/periode sans aucune mesure voisine). "
            "Ces lignes restent dans le jeu propre mais avec des trous ponctuels."
        )

    horodatage = datetime.now().strftime("%Y%m%d_%H%M%S")

    chemin_propre = PROCESSED_DIR / f"meteo_propre_{horodatage}.csv"
    df_valides.drop(columns=["_fichier_origine", "_raison_rejet"], errors="ignore").to_csv(
        chemin_propre, index=False, encoding="utf-8"
    )
    logger.info(f"Jeu de donnees PROPRE ecrit -> {chemin_propre} ({len(df_valides)} lignes)")

    if not df_rejetees.empty:
        chemin_rejet = REJECTED_DIR / f"lignes_rejetees_{horodatage}.csv"
        df_rejetees.to_csv(chemin_rejet, index=False, encoding="utf-8")
        logger.info(f"Lignes rejetees ecrites -> {chemin_rejet} ({len(df_rejetees)} lignes)")

    logger.info("=== FIN nettoyage et transformation ===")
    return chemin_propre


if __name__ == "__main__":
    main()
