"""
logger.py
---------
Module de journalisation partage par tous les scripts du pipeline ETL.
Chaque execution ecrit dans la console ET dans un fichier de log horodate
dans le dossier logs/. Cela permet de prouver/tracer ce qui a ete fait,
combien de lignes ont ete extraites, nettoyees, rejetees, chargees, etc.
Utile pour la "procedure de chargement" a documenter.
"""

import logging
import sys
from datetime import datetime
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent / "config"))
from config import LOGS_DIR


def get_logger(nom_module: str) -> logging.Logger:
    """
    Cree (ou recupere) un logger nomme qui ecrit a la fois :
    - dans la console (pour suivre en direct)
    - dans un fichier logs/etl_AAAA-MM-JJ.log (pour garder une trace)
    """
    logger = logging.getLogger(nom_module)

    if logger.handlers:
        # Le logger existe deja et a deja ses handlers configures
        return logger

    logger.setLevel(logging.INFO)

    formatteur = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Handler console
    handler_console = logging.StreamHandler(sys.stdout)
    handler_console.setFormatter(formatteur)
    logger.addHandler(handler_console)

    # Handler fichier (un fichier par jour)
    nom_fichier = f"etl_{datetime.now().strftime('%Y-%m-%d')}.log"
    handler_fichier = logging.FileHandler(LOGS_DIR / nom_fichier, encoding="utf-8")
    handler_fichier.setFormatter(formatteur)
    logger.addHandler(handler_fichier)

    return logger
