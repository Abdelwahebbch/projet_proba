"""Service des modèles de Markov : création, estimation, versionnage, suppression."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Any

import numpy as np

from .. import config
from ..core.estimation import EstimationResult, count_transitions, estimate_transition_matrix
from ..core.markov import MarkovChain, validate_stochastic_matrix
from ..core.states import HEALTH_STATES, N_STATES, REFERENCE_MATRIX, STATE_LABELS
from ..db.connection import Database
from ..db.repositories import ModelRepository as ModelRepo
from ..db.repositories import ObservationRepository as ObsRepo
from ..db.repositories import StateRepository
from ..exceptions import IntegrityViolation, NotFoundError, ValidationError
from ..validation import validate_model_name
from .errors import translate_db_errors


@dataclass
class LoadedModel:
    meta: dict[str, Any]
    chain: MarkovChain
    counts: np.ndarray


class ModelService:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Initialisation
    # ------------------------------------------------------------------
    def bootstrap(self) -> None:
        """Crée le schéma, les états et le modèle de référence (idempotent)."""
        self.db.initialize()
        with translate_db_errors(), self.db.transaction() as conn:
            StateRepository.upsert_all(conn, [
                {"id": s.index, "code": s.code, "label": s.label, "severity": s.index,
                 "description": s.description, "color": s.color} for s in HEALTH_STATES])
            ref = ModelRepo.get_by_name(conn, config.REFERENCE_MODEL_NAME)
            if ref is None:
                ref_id = self._store(conn, config.REFERENCE_MODEL_NAME, "reference",
                                     "Matrice définie à dire d'experts (valeurs synthétiques, "
                                     "pas de validité clinique).", REFERENCE_MATRIX, None, 0, 0.0)
            else:
                ref_id = ref["id"]
            if ModelRepo.get_default(conn) is None:
                ModelRepo.set_default(conn, ref_id)

    # ------------------------------------------------------------------
    # Écriture (toujours atomique)
    # ------------------------------------------------------------------
    @staticmethod
    def _store(conn: sqlite3.Connection, name: str, method: str, description: str | None,
               P: np.ndarray, counts: np.ndarray | None, n_transitions: int, smoothing: float) -> int:
        """Insère l'en-tête du modèle puis ses k² probabilités, et contrôle — dans la
        MÊME transaction — que chaque ligne somme bien à 1. Toute anomalie lève
        une exception → ROLLBACK : on n'obtient jamais un modèle incomplet."""
        P = validate_stochastic_matrix(P, config.PROBABILITY_TOLERANCE)
        model_id = ModelRepo.insert(conn, name, method, description, config.TIME_STEP_DAYS,
                                    n_transitions, smoothing)
        ModelRepo.insert_matrix(conn, model_id, P, counts)
        violations = ModelRepo.row_sum_violations(conn, model_id, config.PROBABILITY_TOLERANCE)
        if violations:
            raise IntegrityViolation(f"Matrice non stochastique après insertion : {violations}")
        return model_id

    def estimation_preview(self, smoothing: float = 0.0) -> EstimationResult:
        """Calcule l'EMV à partir de toutes les transitions observées (sans enregistrer)."""
        with self.db.connect() as conn:
            pairs = ObsRepo.consecutive_pairs(conn, config.TIME_STEP_DAYS)
        counts = count_transitions([[a, b] for a, b in pairs], N_STATES)
        if counts.sum() == 0:
            raise ValidationError("Aucune transition observée : il faut au moins deux observations "
                                  f"séparées de {config.TIME_STEP_DAYS} jour(s) pour un même patient.")
        return estimate_transition_matrix(counts, smoothing, fallback=REFERENCE_MATRIX)

    def create_from_observations(self, name: str, smoothing: float = 0.0,
                                 description: str | None = None, make_default: bool = False) -> int:
        name = validate_model_name(name)
        if smoothing < 0:
            raise ValidationError("Le lissage α doit être positif ou nul.")
        est = self.estimation_preview(smoothing)
        desc = description or (f"Estimation du maximum de vraisemblance sur {est.n_transitions} "
                               f"transitions observées (lissage α = {smoothing:g}).")
        if est.fallback_rows:
            desc += " Lignes sans données remplacées par la référence : " + \
                    ", ".join(STATE_LABELS[i] for i in est.fallback_rows) + "."
        with translate_db_errors(), self.db.transaction() as conn:
            model_id = self._store(conn, name, "mle", desc, est.matrix, est.counts,
                                   est.n_transitions, smoothing)
            if make_default:
                ModelRepo.clear_default(conn)
                ModelRepo.set_default(conn, model_id)
            return model_id

    def create_custom(self, name: str, matrix: np.ndarray, description: str | None = None,
                      make_default: bool = False) -> int:
        name = validate_model_name(name)
        with translate_db_errors(), self.db.transaction() as conn:
            model_id = self._store(conn, name, "custom", description, np.asarray(matrix, float), None, 0, 0.0)
            if make_default:
                ModelRepo.clear_default(conn)
                ModelRepo.set_default(conn, model_id)
            return model_id

    def set_default(self, model_id: int) -> None:
        """Deux UPDATE dans une transaction : si le second échoue (modèle inexistant),
        le ROLLBACK restaure l'ancien modèle par défaut."""
        with translate_db_errors(), self.db.transaction() as conn:
            ModelRepo.clear_default(conn)
            if ModelRepo.set_default(conn, model_id) == 0:
                raise NotFoundError(f"Modèle {model_id} introuvable.")

    def update_meta(self, model_id: int, name: str, description: str | None) -> None:
        name = validate_model_name(name)
        with translate_db_errors(), self.db.transaction() as conn:
            if ModelRepo.update_meta(conn, model_id, name, (description or "").strip() or None) == 0:
                raise NotFoundError(f"Modèle {model_id} introuvable.")

    def delete(self, model_id: int) -> None:
        with translate_db_errors(), self.db.transaction() as conn:
            meta = ModelRepo.get(conn, model_id)
            if meta is None:
                raise NotFoundError(f"Modèle {model_id} introuvable.")
            if meta["is_default"]:
                raise IntegrityViolation("Impossible de supprimer le modèle par défaut : "
                                         "choisissez d'abord un autre modèle par défaut.")
            if meta["n_predictions"]:
                raise IntegrityViolation(
                    f"Ce modèle a servi à {meta['n_predictions']} prédiction(s) enregistrée(s) : "
                    "suppression interdite (ON DELETE RESTRICT) pour garantir la traçabilité.")
            ModelRepo.delete(conn, model_id)

    # ------------------------------------------------------------------
    # Lecture
    # ------------------------------------------------------------------
    def list(self) -> list[dict[str, Any]]:
        with self.db.connect() as conn:
            return ModelRepo.list(conn)

    def load(self, model_id: int | None = None) -> LoadedModel:
        """Charge un modèle (le modèle par défaut si model_id est None) sous forme de MarkovChain."""
        with self.db.connect() as conn:
            meta = ModelRepo.get(conn, model_id) if model_id is not None else ModelRepo.get_default(conn)
            if meta is None:
                raise NotFoundError("Modèle de transition introuvable.")
            P, N = ModelRepo.matrix(conn, meta["id"], N_STATES)
        return LoadedModel(meta, MarkovChain(P, STATE_LABELS, config.PROBABILITY_TOLERANCE), N)
