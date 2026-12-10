"""Services métier : patients et observations (frontières transactionnelles)."""
from __future__ import annotations

from typing import Any

from ..db.connection import Database
from ..db.repositories import ObservationRepository as ObsRepo
from ..db.repositories import PatientRepository as PatRepo
from ..exceptions import NotFoundError
from ..validation import validate_observation, validate_patient
from .errors import translate_db_errors


class PatientService:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ---------------- Create ----------------
    def create(self, data: dict[str, Any], initial_observation: dict[str, Any] | None = None) -> int:
        """Crée un patient ET (optionnellement) sa première observation, de façon ATOMIQUE.

        Les deux INSERT sont dans la même transaction : si l'observation est
        rejetée (doublon, contrainte CHECK, trigger...), le patient n'est pas
        créé non plus (ROLLBACK) — jamais de patient « à moitié » enregistré.
        """
        patient = validate_patient(data)
        obs = validate_observation(initial_observation, patient["birth_date"]) if initial_observation else None
        with translate_db_errors(), self.db.transaction() as conn:
            record_number = PatRepo.next_record_number(conn)
            patient_id = PatRepo.insert(conn, patient, record_number)
            if obs:
                ObsRepo.insert(conn, patient_id, obs)
            return patient_id

    # ---------------- Read ----------------
    def get(self, patient_id: int) -> dict[str, Any]:
        with self.db.connect() as conn:
            p = PatRepo.get(conn, patient_id)
        if p is None:
            raise NotFoundError(f"Patient {patient_id} introuvable.")
        return p

    def list(self, search: str | None = None) -> list[dict[str, Any]]:
        with self.db.connect() as conn:
            return PatRepo.list(conn, search)

    # ---------------- Update ----------------
    def update(self, patient_id: int, data: dict[str, Any]) -> None:
        patient = validate_patient(data)
        with translate_db_errors(), self.db.transaction() as conn:
            if PatRepo.update(conn, patient_id, patient) == 0:
                raise NotFoundError(f"Patient {patient_id} introuvable.")

    # ---------------- Delete ----------------
    def delete(self, patient_id: int) -> None:
        """Suppression en cascade (ON DELETE CASCADE) des observations, prédictions
        et résultats de prédiction du patient — dans une seule transaction."""
        with translate_db_errors(), self.db.transaction() as conn:
            if PatRepo.delete(conn, patient_id) == 0:
                raise NotFoundError(f"Patient {patient_id} introuvable.")


class ObservationService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def _birth_date(self, conn, patient_id: int) -> str:
        p = PatRepo.get(conn, patient_id)
        if p is None:
            raise NotFoundError(f"Patient {patient_id} introuvable.")
        return p["birth_date"]

    def add(self, patient_id: int, data: dict[str, Any]) -> int:
        with translate_db_errors(), self.db.transaction() as conn:
            obs = validate_observation(data, self._birth_date(conn, patient_id))
            return ObsRepo.insert(conn, patient_id, obs)

    def update(self, observation_id: int, data: dict[str, Any]) -> None:
        with translate_db_errors(), self.db.transaction() as conn:
            current = ObsRepo.get(conn, observation_id)
            if current is None:
                raise NotFoundError(f"Observation {observation_id} introuvable.")
            obs = validate_observation(data, self._birth_date(conn, current["patient_id"]))
            ObsRepo.update(conn, observation_id, obs)

    def delete(self, observation_id: int) -> None:
        with translate_db_errors(), self.db.transaction() as conn:
            if ObsRepo.delete(conn, observation_id) == 0:
                raise NotFoundError(f"Observation {observation_id} introuvable.")

    def list_by_patient(self, patient_id: int) -> list[dict[str, Any]]:
        with self.db.connect() as conn:
            return ObsRepo.list_by_patient(conn, patient_id)

    def latest(self, patient_id: int) -> dict[str, Any] | None:
        with self.db.connect() as conn:
            return ObsRepo.latest(conn, patient_id)
