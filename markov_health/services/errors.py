"""Traduction des erreurs SQLite en erreurs métier compréhensibles."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from typing import Iterator

from ..exceptions import AppError, DuplicateError, IntegrityViolation

# Messages « humains » associés aux contraintes d'unicité du schéma
_UNIQUE_MESSAGES = {
    "patients.last_name": "Un patient portant ces nom, prénom et date de naissance existe déjà.",
    "patients.record_number": "Ce numéro de dossier existe déjà.",
    "observations.patient_id": "Une observation existe déjà pour ce patient à cette date "
                               "(un seul état par jour : pas de temps de la chaîne).",
    "transition_models.name": "Un modèle porte déjà ce nom.",
    "transition_models.is_default": "Il ne peut y avoir qu'un seul modèle par défaut.",
}


@contextmanager
def translate_db_errors() -> Iterator[None]:
    """Convertit sqlite3.IntegrityError en DuplicateError / IntegrityViolation.

    À placer AUTOUR du bloc `with db.transaction()` : l'exception d'origine
    provoque d'abord le ROLLBACK, puis elle est traduite.
    """
    try:
        yield
    except AppError:
        raise
    except sqlite3.IntegrityError as exc:
        msg = str(exc)
        if msg.startswith("UNIQUE constraint failed"):
            for key, text in _UNIQUE_MESSAGES.items():
                if key in msg:
                    raise DuplicateError(text) from exc
            raise DuplicateError(f"Doublon détecté ({msg}).") from exc
        if "FOREIGN KEY constraint failed" in msg:
            raise IntegrityViolation(
                "Opération refusée : elle violerait l'intégrité référentielle "
                "(enregistrement lié inexistant ou encore référencé).") from exc
        if msg.startswith("CHECK constraint failed"):
            raise IntegrityViolation(f"Valeur hors du domaine autorisé ({msg}).") from exc
        # Messages levés par nos triggers RAISE(ABORT, '...')
        raise IntegrityViolation(msg) from exc
    except sqlite3.OperationalError as exc:
        if "locked" in str(exc) or "busy" in str(exc):
            raise AppError("La base est momentanément verrouillée, réessayez.") from exc
        raise
