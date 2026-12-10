"""Configuration globale de l'application.

Toutes les constantes « métier » du modèle sont centralisées ici afin de
pouvoir être justifiées (et modifiées) en un seul endroit.
"""
from __future__ import annotations

import os
from pathlib import Path

# Racine du projet (dossier contenant ce package)
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Base SQLite : peut être surchargée par la variable d'environnement
# MARKOV_HEALTH_DB (utile pour les tests ou plusieurs jeux de données).
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "markov_health.db"
DB_PATH = Path(os.environ.get("MARKOV_HEALTH_DB", DEFAULT_DB_PATH))

SCHEMA_PATH = Path(__file__).resolve().parent / "db" / "schema.sql"
THEORY_DOC_PATH = PROJECT_ROOT / "docs" / "THEORIE.md"

# Pas de temps de la chaîne de Markov : 1 transition = 1 jour.
# Deux observations ne forment une transition observée (pour l'estimation)
# que si elles sont séparées d'exactement TIME_STEP_DAYS jours.
TIME_STEP_DAYS = 1

# Horizon maximal autorisé pour une prédiction (en pas de temps).
MAX_HORIZON = 365

# Tolérance numérique pour vérifier qu'une matrice est stochastique
# (somme de chaque ligne = 1) et qu'une distribution somme à 1.
PROBABILITY_TOLERANCE = 1e-6

# Nom du modèle de référence créé à l'initialisation de la base.
REFERENCE_MODEL_NAME = "Référence (experts, synthétique)"
