"""Point d'entrée de la couche métier : un conteneur regroupant tous les services."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..db.connection import Database
from ..db.repositories import AuditRepository, ModelRepository, ObservationRepository, PatientRepository, PredictionRepository
from .models import LoadedModel, ModelService
from .patients import ObservationService, PatientService
from .predictions import PredictionOutcome, PredictionService


@dataclass
class Services:
    db: Database
    patients: PatientService
    observations: ObservationService
    models: ModelService
    predictions: PredictionService

    def dashboard_stats(self) -> dict[str, Any]:
        with self.db.connect() as conn:
            return {
                "n_patients": PatientRepository.count(conn),
                "n_observations": ObservationRepository.count(conn),
                "n_predictions": PredictionRepository.count(conn),
                "n_models": ModelRepository.count(conn),
                "current_states": ObservationRepository.current_state_distribution(conn),
                "observations_per_state": ObservationRepository.observations_per_state(conn),
            }

    def audit_log(self, limit: int = 300, table: str | None = None) -> list[dict[str, Any]]:
        with self.db.connect() as conn:
            return AuditRepository.list(conn, limit, table)


def build_services(db_path: str | Path | None = None, bootstrap: bool = True) -> Services:
    db = Database(db_path)
    models = ModelService(db)
    if bootstrap:
        models.bootstrap()
    return Services(db, PatientService(db), ObservationService(db), models, PredictionService(db, models))


__all__ = ["Services", "build_services", "LoadedModel", "PredictionOutcome"]
