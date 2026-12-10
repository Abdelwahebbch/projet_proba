"""Estimation de la matrice de transition à partir de séquences d'états observées.

Estimateur du maximum de vraisemblance (EMV / MLE)
--------------------------------------------------
Pour des séquences observées x_0, x_1, ..., x_T, la vraisemblance d'une chaîne
de Markov s'écrit (conditionnellement à l'état initial) :

    L(P) = Π_t p_{x_t, x_{t+1}} = Π_{i,j} p_ij^{n_ij}

où n_ij est le nombre de transitions i → j observées. En maximisant
log L = Σ n_ij log p_ij sous les contraintes Σ_j p_ij = 1 (multiplicateurs de
Lagrange), on obtient :

    p̂_ij = n_ij / n_i     avec  n_i = Σ_j n_ij.

Lissage de Laplace (optionnel, α > 0) — estimateur bayésien a posteriori
avec un a priori de Dirichlet(α, ..., α) sur chaque ligne :

    p̂_ij = (n_ij + α) / (n_i + k α)

Il évite les probabilités nulles dues à un manque de données.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

import numpy as np

from ..exceptions import MarkovModelError


@dataclass(frozen=True)
class EstimationResult:
    matrix: np.ndarray          # P̂ (k × k), stochastique
    counts: np.ndarray          # N = (n_ij)
    row_totals: np.ndarray      # n_i
    std_errors: np.ndarray      # erreur type asymptotique sqrt(p̂(1−p̂)/n_i)
    fallback_rows: list[int]    # lignes sans donnée, remplacées par la référence
    n_transitions: int
    smoothing: float


def count_transitions(sequences: Iterable[Sequence[int]], k: int) -> np.ndarray:
    """Construit la matrice de comptage N avec n_ij = #{t : x_t = i, x_{t+1} = j}."""
    N = np.zeros((k, k), dtype=np.int64)
    for seq in sequences:
        seq = list(seq)
        for a, b in zip(seq[:-1], seq[1:]):
            if not (0 <= a < k and 0 <= b < k):
                raise MarkovModelError(f"État hors de l'espace d'états : {a} → {b}")
            N[a, b] += 1
    return N


def estimate_transition_matrix(counts: np.ndarray, smoothing: float = 0.0,
                               fallback: np.ndarray | None = None) -> EstimationResult:
    """Applique l'EMV (éventuellement lissé) à une matrice de comptage.

    Si une ligne i n'a aucune transition observée (n_i = 0) et qu'il n'y a pas
    de lissage, p̂_i· est indéfini : on utilise alors la ligne de `fallback`
    (matrice de référence) et on le signale.
    """
    N = np.asarray(counts, dtype=float)
    k = N.shape[0]
    if N.shape != (k, k) or np.any(N < 0):
        raise MarkovModelError("Matrice de comptage invalide.")
    if smoothing < 0:
        raise MarkovModelError("Le paramètre de lissage α doit être ≥ 0.")

    n_i = N.sum(axis=1)
    P = np.zeros((k, k))
    fallback_rows: list[int] = []
    for i in range(k):
        denom = n_i[i] + k * smoothing
        if denom > 0:
            P[i] = (N[i] + smoothing) / denom
        else:
            if fallback is None:
                raise MarkovModelError(
                    f"Aucune transition observée depuis l'état {i} et aucune matrice de repli fournie.")
            P[i] = fallback[i]
            fallback_rows.append(i)

    with np.errstate(divide="ignore", invalid="ignore"):
        se = np.sqrt(P * (1 - P) / n_i[:, None])
    se[n_i == 0] = np.nan
    return EstimationResult(P, N.astype(np.int64), n_i.astype(np.int64), se,
                            fallback_rows, int(N.sum()), float(smoothing))
