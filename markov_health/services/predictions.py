"""Service de prédiction : applique la chaîne de Markov à un patient."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

import numpy as np

from .. import config
from ..core.markov import ChainProperties, expected_severity
from ..core.states import CRITICAL_INDEX, HEALTHY_INDEX, N_STATES
from ..db.connection import Database
from ..db.repositories import ObservationRepository as ObsRepo
from ..db.repositories import PatientRepository as PatRepo
from ..db.repositories import PredictionRepository as PredRepo
from ..exceptions import IntegrityViolation, NotFoundError, ValidationError
from .errors import translate_db_errors
from .models import ModelService


@dataclass
class PredictionOutcome:
    """Résultat complet d'une prédiction (tout ce que l'interface affiche)."""
    patient: dict[str, Any]
    model: dict[str, Any]
    P: np.ndarray
    initial_state: int
    base_observation: dict[str, Any] | None
    start_date: date
    horizon: int
    distributions: np.ndarray          # (horizon+1, k) : π(0), ..., π(n)
    Pn: np.ndarray                     # P^n
    most_likely_state: int
    most_likely_prob: float
    expected_severity: float           # E[X_n]
    severity_series: np.ndarray        # E[X_t], t = 0..n
    critical_risk: float               # P(atteindre Critique au moins une fois avant n)
    critical_risk_series: np.ndarray   # P(T_crit ≤ t), t = 0..n
    expected_recovery: float | None    # E[T_Sain | X_0] (jours), None si infini
    stationary: np.ndarray
    properties: ChainProperties
    convergence_step: int | None
    saved_id: int | None = None
    dates: list[date] = field(default_factory=list)


class PredictionService:
    def __init__(self, db: Database, models: ModelService) -> None:
        self.db = db
        self.models = models

    def compute(self, patient_id: int, horizon: int, model_id: int | None = None,
                initial_state: int | None = None) -> PredictionOutcome:
        """Calcule (sans enregistrer) la prédiction pour un patient.

        * π(0) = δ_i où i est le dernier état observé (ou l'état choisi) ;
        * π(t) = π(0) · P^t pour t = 0..n.
        """
        if not isinstance(horizon, (int, np.integer)) or not 1 <= horizon <= config.MAX_HORIZON:
            raise ValidationError(f"L'horizon doit être un entier entre 1 et {config.MAX_HORIZON}.")
        with self.db.connect() as conn:
            patient = PatRepo.get(conn, patient_id)
            if patient is None:
                raise NotFoundError(f"Patient {patient_id} introuvable.")
            latest = ObsRepo.latest(conn, patient_id)

        if initial_state is None:
            if latest is None:
                raise ValidationError("Ce patient n'a aucune observation : saisissez une observation "
                                      "ou choisissez manuellement l'état initial.")
            initial_state = int(latest["state_id"])
            base_obs = latest
            start = date.fromisoformat(latest["observed_on"])
        else:
            if not 0 <= int(initial_state) < N_STATES:
                raise ValidationError("État initial invalide.")
            initial_state = int(initial_state)
            # L'observation n'est « la base » que si son état correspond à l'état choisi
            base_obs = latest if latest is not None and latest["state_id"] == initial_state else None
            start = date.fromisoformat(latest["observed_on"]) if base_obs else date.today()

        loaded = self.models.load(model_id)
        chain = loaded.chain
        pi0 = chain.initial_distribution(initial_state)
        dist = chain.evolve(pi0, horizon)                       # π(t), t = 0..n
        final = dist[-1]
        ml = int(np.argmax(final))
        sev_series = dist @ np.arange(N_STATES)
        crit_series = chain.absorbing_version(CRITICAL_INDEX).evolve(pi0, horizon)[:, CRITICAL_INDEX]
        mfpt = chain.mean_first_passage_times(HEALTHY_INDEX)[initial_state]
        step = timedelta(days=loaded.meta["time_step_days"])

        return PredictionOutcome(
            patient=patient, model=loaded.meta, P=chain.P, initial_state=initial_state,
            base_observation=base_obs, start_date=start, horizon=horizon,
            distributions=dist, Pn=chain.n_step_matrix(horizon),
            most_likely_state=ml, most_likely_prob=float(final[ml]),
            expected_severity=expected_severity(final), severity_series=sev_series,
            critical_risk=float(crit_series[-1]), critical_risk_series=crit_series,
            expected_recovery=float(mfpt) if np.isfinite(mfpt) else None,
            stationary=chain.stationary_distribution(), properties=chain.properties(),
            convergence_step=chain.convergence_step(pi0, 1e-3),
            dates=[start + t * step for t in range(horizon + 1)],
        )

    def save(self, outcome: PredictionOutcome) -> int:
        """Enregistre l'en-tête + les (n+1)×k probabilités en UNE transaction,
        puis vérifie en SQL que Σ_j π_j(t) = 1 pour chaque t (sinon ROLLBACK)."""
        data = {
            "patient_id": outcome.patient["id"],
            "model_id": outcome.model["id"],
            "base_observation_id": outcome.base_observation["id"] if outcome.base_observation else None,
            "initial_state_id": outcome.initial_state,
            "start_date": outcome.start_date.isoformat(),
            "horizon": outcome.horizon,
            "most_likely_state_id": outcome.most_likely_state,
            "most_likely_prob": min(max(outcome.most_likely_prob, 0.0), 1.0),
            "expected_severity": min(max(outcome.expected_severity, 0.0), N_STATES - 1),
            "critical_risk": min(max(outcome.critical_risk, 0.0), 1.0),
            "expected_recovery": outcome.expected_recovery,
        }
        with translate_db_errors(), self.db.transaction() as conn:
            pred_id = PredRepo.insert(conn, data)
            PredRepo.insert_results(conn, pred_id, outcome.distributions)
            bad = PredRepo.step_sum_violations(conn, pred_id, config.PROBABILITY_TOLERANCE)
            if bad:
                raise IntegrityViolation(f"Distribution non normalisée aux pas {bad} : enregistrement annulé.")
        outcome.saved_id = pred_id
        return pred_id

    def list(self, patient_id: int | None = None, limit: int | None = None) -> list[dict[str, Any]]:
        with self.db.connect() as conn:
            return PredRepo.list(conn, patient_id, limit)

    def get_with_results(self, prediction_id: int) -> tuple[dict[str, Any], np.ndarray]:
        with self.db.connect() as conn:
            meta = PredRepo.get(conn, prediction_id)
            if meta is None:
                raise NotFoundError(f"Prédiction {prediction_id} introuvable.")
            return meta, PredRepo.results(conn, prediction_id, N_STATES)

    def delete(self, prediction_id: int) -> None:
        with translate_db_errors(), self.db.transaction() as conn:
            if PredRepo.delete(conn, prediction_id) == 0:
                raise NotFoundError(f"Prédiction {prediction_id} introuvable.")
