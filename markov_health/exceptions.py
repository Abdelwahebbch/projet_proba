"""Exceptions métier.

L'interface n'affiche que ces exceptions (messages en français, compréhensibles) ;
les erreurs techniques (sqlite3.Error, etc.) sont traduites dans la couche service.
"""
from __future__ import annotations


class AppError(Exception):
    """Classe de base de toutes les erreurs « attendues » de l'application."""


class ValidationError(AppError):
    """Données saisies invalides. Contient la liste des problèmes détectés."""

    def __init__(self, errors: list[str] | str):
        self.errors = [errors] if isinstance(errors, str) else list(errors)
        super().__init__(" ; ".join(self.errors))


class NotFoundError(AppError):
    """Enregistrement introuvable."""


class DuplicateError(AppError):
    """Violation d'une contrainte d'unicité (doublon)."""


class IntegrityViolation(AppError):
    """Violation d'une contrainte d'intégrité (clé étrangère, CHECK, trigger)."""


class MarkovModelError(AppError):
    """Matrice / distribution invalide au sens de la théorie des chaînes de Markov."""
