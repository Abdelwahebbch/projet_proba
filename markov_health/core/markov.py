"""Implémentation d'une chaîne de Markov homogène à temps discret et espace d'états fini.

Notations (cf. docs/THEORIE.md) :
    * X_n           : état du patient au pas n (n = 0, 1, 2, ...)
    * P = (p_ij)    : matrice de transition, p_ij = P(X_{n+1} = j | X_n = i)
    * π(n)          : vecteur-ligne des probabilités P(X_n = j), j ∈ E
    * π(n) = π(0) · P^n   (équations de Chapman–Kolmogorov)

Ce module est volontairement indépendant de la base de données et de
l'interface : il ne contient que les mathématiques, ce qui le rend testable
et facile à présenter.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import gcd
from typing import Sequence

import numpy as np

from ..exceptions import MarkovModelError

DEFAULT_TOL = 1e-6


def validate_stochastic_matrix(P: np.ndarray, tol: float = DEFAULT_TOL) -> np.ndarray:
    """Vérifie que P est une matrice stochastique (carrée, ≥ 0, lignes de somme 1).

    Lève MarkovModelError avec un message explicite sinon. Retourne une copie
    float64 de la matrice.
    """
    P = np.asarray(P, dtype=float)
    if P.ndim != 2 or P.shape[0] != P.shape[1]:
        raise MarkovModelError(f"La matrice de transition doit être carrée (forme reçue : {P.shape}).")
    if not np.all(np.isfinite(P)):
        raise MarkovModelError("La matrice contient des valeurs non finies (NaN ou infini).")
    if np.any(P < -tol) or np.any(P > 1 + tol):
        raise MarkovModelError("Toutes les probabilités p_ij doivent appartenir à [0, 1].")
    row_sums = P.sum(axis=1)
    bad = np.where(np.abs(row_sums - 1.0) > tol)[0]
    if bad.size:
        details = ", ".join(f"ligne {i} : somme = {row_sums[i]:.6f}" for i in bad)
        raise MarkovModelError(f"Chaque ligne doit sommer à 1 (matrice stochastique). {details}")
    # Élimine les petites erreurs d'arrondi (-1e-12 → 0) et renormalise
    P = np.clip(P, 0.0, 1.0)
    return P / P.sum(axis=1, keepdims=True)


def validate_distribution(pi: np.ndarray, n_states: int, tol: float = DEFAULT_TOL) -> np.ndarray:
    pi = np.asarray(pi, dtype=float).reshape(-1)
    if pi.shape[0] != n_states:
        raise MarkovModelError(f"La distribution doit contenir {n_states} probabilités.")
    if np.any(pi < -tol) or abs(pi.sum() - 1.0) > tol:
        raise MarkovModelError("La distribution initiale doit être positive et sommer à 1.")
    pi = np.clip(pi, 0.0, None)
    return pi / pi.sum()


@dataclass(frozen=True)
class ChainProperties:
    """Propriétés structurelles de la chaîne (classification)."""
    irreducible: bool
    period: int | None          # période commune si irréductible, sinon None
    aperiodic: bool
    regular: bool               # ∃ n : P^n > 0 (strictement) ⇔ irréductible + apériodique
    regular_power: int | None   # plus petit n tel que P^n > 0
    absorbing_states: list[int]
    communicating_classes: list[list[int]]


class MarkovChain:
    """Chaîne de Markov homogène sur un espace d'états fini E = {0, ..., k-1}."""

    def __init__(self, P: np.ndarray, state_labels: Sequence[str] | None = None,
                 tol: float = DEFAULT_TOL) -> None:
        self.P = validate_stochastic_matrix(P, tol)
        self.k = self.P.shape[0]
        self.tol = tol
        self.labels = list(state_labels) if state_labels is not None else [str(i) for i in range(self.k)]
        if len(self.labels) != self.k:
            raise MarkovModelError("Le nombre de libellés ne correspond pas à la taille de la matrice.")

    # ------------------------------------------------------------------
    # Distributions et puissances de P
    # ------------------------------------------------------------------
    def initial_distribution(self, state: int) -> np.ndarray:
        """Distribution de Dirac δ_i : le patient est dans l'état i avec certitude."""
        if not 0 <= state < self.k:
            raise MarkovModelError(f"État initial invalide : {state}")
        pi0 = np.zeros(self.k)
        pi0[state] = 1.0
        return pi0

    def n_step_matrix(self, n: int) -> np.ndarray:
        """P^(n) = P^n : p_ij^(n) = P(X_{m+n} = j | X_m = i) (Chapman–Kolmogorov).

        np.linalg.matrix_power utilise l'exponentiation rapide (O(k³ log n)).
        """
        if n < 0:
            raise MarkovModelError("Le nombre de pas doit être positif.")
        return np.linalg.matrix_power(self.P, n)

    def distribution_at(self, pi0: np.ndarray, n: int) -> np.ndarray:
        """π(n) = π(0) · P^n."""
        pi0 = validate_distribution(pi0, self.k, self.tol)
        return pi0 @ self.n_step_matrix(n)

    def evolve(self, pi0: np.ndarray, n_steps: int) -> np.ndarray:
        """Trajectoire des distributions π(0), π(1), ..., π(n_steps).

        Calcul itératif π(t+1) = π(t) · P (récurrence) : coût O(n k²), et chaque
        ligne du résultat est exactement π(0)·P^t.
        Retour : tableau de forme (n_steps + 1, k).
        """
        pi = validate_distribution(pi0, self.k, self.tol)
        out = np.empty((n_steps + 1, self.k))
        out[0] = pi
        for t in range(1, n_steps + 1):
            pi = pi @ self.P
            out[t] = pi
        return out

    # ------------------------------------------------------------------
    # Comportement asymptotique
    # ------------------------------------------------------------------
    def stationary_distribution(self) -> np.ndarray:
        """Distribution stationnaire π* telle que π* = π* P et Σ π*_j = 1.

        On résout le système linéaire (P^T − I) π^T = 0 augmenté de la contrainte
        de normalisation 1^T π = 1. Le système (k+1)×k est résolu au sens des
        moindres carrés ; il est compatible et a une solution unique lorsque la
        chaîne est irréductible (théorème de Perron–Frobenius).
        """
        A = np.vstack([self.P.T - np.eye(self.k), np.ones((1, self.k))])
        b = np.zeros(self.k + 1)
        b[-1] = 1.0
        pi, *_ = np.linalg.lstsq(A, b, rcond=None)
        pi = np.clip(pi, 0.0, None)
        return pi / pi.sum()

    def mean_recurrence_times(self) -> np.ndarray:
        """Temps moyen de retour m_ii = 1 / π*_i (théorème de Kac), chaîne irréductible."""
        pi = self.stationary_distribution()
        with np.errstate(divide="ignore"):
            return np.where(pi > 1e-15, 1.0 / pi, np.inf)

    def convergence_step(self, pi0: np.ndarray, epsilon: float = 1e-3, max_steps: int = 1000) -> int | None:
        """Plus petit n tel que la distance en variation totale
        d_TV(π(n), π*) = ½ Σ_j |π_j(n) − π*_j| soit < epsilon."""
        target = self.stationary_distribution()
        pi = validate_distribution(pi0, self.k, self.tol)
        for n in range(max_steps + 1):
            if 0.5 * np.abs(pi - target).sum() < epsilon:
                return n
            pi = pi @ self.P
        return None

    # ------------------------------------------------------------------
    # Temps d'atteinte (first passage)
    # ------------------------------------------------------------------
    def _can_reach(self) -> np.ndarray:
        """Matrice booléenne R[i, j] = True si j est accessible depuis i (i → j)
        en un nombre quelconque de pas (fermeture transitive, Warshall)."""
        R = (self.P > 0) | np.eye(self.k, dtype=bool)
        for m in range(self.k):
            R = R | (R[:, [m]] & R[[m], :])
        return R

    def hitting_probabilities(self, target: int) -> np.ndarray:
        """h_i = P(atteindre un jour `target` | X_0 = i).

        Système : h_target = 1 ; h_i = Σ_j p_ij h_j pour i ≠ target ;
        h_i = 0 si target n'est pas accessible depuis i.
        """
        reach = self._can_reach()[:, target]
        h = np.zeros(self.k)
        h[target] = 1.0
        idx = [i for i in range(self.k) if i != target and reach[i]]
        if idx:
            Q = self.P[np.ix_(idx, idx)]
            r = self.P[idx, target]
            h[idx] = np.linalg.solve(np.eye(len(idx)) - Q, r)
        return np.clip(h, 0.0, 1.0)

    def mean_first_passage_times(self, target: int) -> np.ndarray:
        """m_i = E[T_target | X_0 = i] où T_target = inf{n ≥ 0 : X_n = target}.

        Système linéaire classique (analyse au premier pas) :
            m_target = 0 ;   m_i = 1 + Σ_{j ≠ target} p_ij m_j   (i ≠ target)
        soit (I − Q) m = 1 où Q est P privée de la ligne et de la colonne cible.
        Les états d'où l'on n'atteint pas la cible avec probabilité 1 ont m_i = +∞.
        """
        h = self.hitting_probabilities(target)
        m = np.full(self.k, np.inf)
        m[target] = 0.0
        sure = [i for i in range(self.k) if i != target and h[i] > 1 - 1e-10]
        if sure:
            Q = self.P[np.ix_(sure, sure)]
            m[sure] = np.linalg.solve(np.eye(len(sure)) - Q, np.ones(len(sure)))
        return m

    def absorbing_version(self, target: int) -> "MarkovChain":
        """Chaîne modifiée où l'état `target` est rendu absorbant (p_tt = 1).

        Utile pour calculer la probabilité d'avoir ATTEINT `target` au moins une
        fois avant le pas n : P(T_target ≤ n | X_0) = [π(0) · P̃^n]_target.
        """
        P2 = self.P.copy()
        P2[target, :] = 0.0
        P2[target, target] = 1.0
        return MarkovChain(P2, self.labels, self.tol)

    def probability_of_reaching_within(self, pi0: np.ndarray, target: int, n: int) -> float:
        """P(∃ t ≤ n : X_t = target) pour la distribution initiale π(0)."""
        return float(self.absorbing_version(target).distribution_at(pi0, n)[target])

    # ------------------------------------------------------------------
    # Classification des états
    # ------------------------------------------------------------------
    def communicating_classes(self) -> list[list[int]]:
        """Classes d'équivalence de la relation « i ↔ j » (accessibilité mutuelle)."""
        R = self._can_reach()
        seen: set[int] = set()
        classes = []
        for i in range(self.k):
            if i in seen:
                continue
            cls = [j for j in range(self.k) if R[i, j] and R[j, i]]
            seen.update(cls)
            classes.append(cls)
        return classes

    def period_of(self, state: int, max_len: int | None = None) -> int | None:
        """Période d(i) = pgcd{n ≥ 1 : p_ii^(n) > 0} (calculée jusqu'à max_len)."""
        max_len = max_len or 2 * self.k * self.k
        A = (self.P > 0).astype(np.int64)
        M = np.eye(self.k, dtype=np.int64)
        d = 0
        for n in range(1, max_len + 1):
            M = np.minimum(M @ A, 1)
            if M[state, state]:
                d = gcd(d, n)
                if d == 1:
                    return 1
        return d or None

    def properties(self) -> ChainProperties:
        classes = self.communicating_classes()
        irreducible = len(classes) == 1
        period = self.period_of(0) if irreducible else None
        aperiodic = period == 1
        # Théorème de Wielandt : une matrice primitive k×k vérifie P^n > 0 pour
        # n = (k−1)² + 1 ; on cherche le plus petit n jusqu'à cette borne.
        regular_power = None
        A = (self.P > 0).astype(np.int64)
        M = np.eye(self.k, dtype=np.int64)
        for n in range(1, (self.k - 1) ** 2 + 2):
            M = np.minimum(M @ A, 1)
            if M.all():
                regular_power = n
                break
        absorbing = [i for i in range(self.k) if self.P[i, i] > 1 - 1e-12]
        return ChainProperties(irreducible, period, aperiodic, regular_power is not None,
                               regular_power, absorbing, classes)

    # ------------------------------------------------------------------
    # Simulation (méthode de Monte-Carlo) — vérification empirique
    # ------------------------------------------------------------------
    def simulate(self, start: int, n_steps: int, rng: np.random.Generator | None = None) -> np.ndarray:
        """Simule une trajectoire X_0 = start, X_1, ..., X_n.

        À chaque pas, X_{t+1} est tiré selon la ligne P[X_t, :] (méthode de
        l'inverse de la fonction de répartition : U ~ U(0,1), on prend le plus
        petit j tel que Σ_{l ≤ j} p_il > U).
        """
        rng = rng or np.random.default_rng()
        cum = np.cumsum(self.P, axis=1)
        path = np.empty(n_steps + 1, dtype=int)
        path[0] = start
        u = rng.random(n_steps)
        for t in range(n_steps):
            path[t + 1] = min(int(np.searchsorted(cum[path[t]], u[t], side="right")), self.k - 1)
        return path

    def monte_carlo(self, pi0: np.ndarray, n_steps: int, n_runs: int = 5000,
                    rng: np.random.Generator | None = None) -> np.ndarray:
        """Estime π(t) en simulant n_runs trajectoires (vectorisé).

        Retour : fréquences empiriques de forme (n_steps + 1, k). Par la loi des
        grands nombres, elles convergent vers π(0)·P^t quand n_runs → ∞
        (erreur type ≈ sqrt(p(1−p)/n_runs)).
        """
        rng = rng or np.random.default_rng()
        pi0 = validate_distribution(pi0, self.k, self.tol)
        cum = np.cumsum(self.P, axis=1)
        states = rng.choice(self.k, size=n_runs, p=pi0)
        freq = np.empty((n_steps + 1, self.k))
        freq[0] = np.bincount(states, minlength=self.k) / n_runs
        for t in range(1, n_steps + 1):
            u = rng.random(n_runs)
            # pour chaque trajectoire : premier j tel que cum[state, j] > u
            states = np.minimum((cum[states] <= u[:, None]).sum(axis=1), self.k - 1)
            freq[t] = np.bincount(states, minlength=self.k) / n_runs
        return freq


def expected_severity(distribution: np.ndarray) -> float:
    """Gravité moyenne E[X_n] = Σ_j j · π_j(n) (états ordonnés 0..k-1)."""
    distribution = np.asarray(distribution, dtype=float)
    return float(np.dot(np.arange(distribution.shape[-1]), distribution))
