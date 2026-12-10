"""Espace d'états E de la chaîne de Markov et matrice de référence.

L'espace d'états est fini et ordonné par gravité croissante :

    E = {0: Sain, 1: Légère, 2: Modérée, 3: Sévère, 4: Critique}

L'indice d'un état (0..4) est à la fois sa position dans les vecteurs de
probabilité / la matrice de transition et son « score de gravité ».
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class HealthState:
    index: int          # position dans la matrice (= gravité 0..4)
    code: str           # code court stable (utilisé en base)
    label: str          # libellé affiché
    description: str    # définition clinique (simplifiée, pédagogique)
    color: str          # couleur d'affichage (palette validée daltonisme)


HEALTH_STATES: tuple[HealthState, ...] = (
    HealthState(0, "SAIN", "Sain",
                "Aucun symptôme, constantes normales, autonomie complète.",
                "#257de0"),
    HealthState(1, "LEGER", "Légère",
                "Symptômes légers, surveillance simple, pas de traitement lourd.",
                "#e6a817"),
    HealthState(2, "MODERE", "Modérée",
                "Symptômes marqués nécessitant un traitement et un suivi régulier.",
                "#ea5f1c"),
    HealthState(3, "SEVERE", "Sévère",
                "État grave nécessitant une hospitalisation.",
                "#c71d62"),
    HealthState(4, "CRITIQUE", "Critique",
                "Défaillance d'organe / soins intensifs.",
                "#7b2fa0"),
)

N_STATES = len(HEALTH_STATES)
STATE_LABELS: list[str] = [s.label for s in HEALTH_STATES]
STATE_COLORS: list[str] = [s.color for s in HEALTH_STATES]
HEALTHY_INDEX = 0
CRITICAL_INDEX = N_STATES - 1

# ---------------------------------------------------------------------------
# Matrice de transition de RÉFÉRENCE (pas = 1 jour), données SYNTHÉTIQUES.
#
# P[i, j] = P(X_{n+1} = j | X_n = i).  Construction « à dire d'experts » :
#   * forte diagonale (inertie : l'état d'un jour ressemble à celui de la veille) ;
#   * les transitions vers des états voisins sont plus probables que les sauts ;
#   * amélioration (vers la gauche) plus probable que dégradation pour les états
#     légers ; persistance plus forte pour les états graves ;
#   * chaque ligne somme à 1 (matrice stochastique).
# Ces valeurs N'ONT PAS de validité clinique : elles servent à la démonstration.
# ---------------------------------------------------------------------------
REFERENCE_MATRIX = np.array([
    #  Sain  Légère Modérée Sévère Critique
    [0.85, 0.10, 0.04, 0.01, 0.00],   # depuis Sain
    [0.30, 0.50, 0.15, 0.04, 0.01],   # depuis Légère
    [0.10, 0.25, 0.45, 0.15, 0.05],   # depuis Modérée
    [0.02, 0.08, 0.25, 0.45, 0.20],   # depuis Sévère
    [0.00, 0.02, 0.08, 0.30, 0.60],   # depuis Critique
], dtype=float)


def state_by_index(index: int) -> HealthState:
    if not 0 <= index < N_STATES:
        raise ValueError(f"Indice d'état invalide : {index}")
    return HEALTH_STATES[index]
