"""Accès à SQLite : connexions et gestion explicite des transactions.

Principes :
  * PRAGMA foreign_keys = ON sur CHAQUE connexion (désactivé par défaut dans SQLite) ;
  * mode autocommit du module sqlite3 (isolation_level=None) : AUCUNE transaction
    implicite — toutes les transactions sont ouvertes et fermées explicitement
    par le gestionnaire de contexte `transaction()` :

        BEGIN IMMEDIATE   -- verrou d'écriture pris dès le début
        ... requêtes paramétrées ...
        COMMIT            -- si tout s'est bien passé
        ROLLBACK          -- à la moindre exception (état antérieur restauré)

  * une connexion par unité de travail (ouverte/fermée par `Database.connect()`),
    ce qui est sûr avec le modèle multi-thread de Streamlit.
"""
from __future__ import annotations

import logging
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from .. import config

logger = logging.getLogger(__name__)


class Database:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else config.DB_PATH

    def _open(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path, isolation_level=None, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 10000")
        return conn

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """Connexion à durée de vie courte (fermée automatiquement)."""
        conn = self._open()
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Unité de travail atomique : COMMIT si succès, ROLLBACK sinon.

        BEGIN IMMEDIATE acquiert immédiatement le verrou RESERVED : deux
        écrivains concurrents sont sérialisés au lieu d'échouer en cours de
        transaction (SQLITE_BUSY différé).
        """
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                yield conn
            except BaseException as exc:
                conn.execute("ROLLBACK")
                logger.info("Transaction annulée (ROLLBACK) : %s", exc)
                raise
            else:
                conn.execute("COMMIT")

    def initialize(self) -> None:
        """Crée le schéma (idempotent) puis vérifie l'intégrité référentielle."""
        script = config.SCHEMA_PATH.read_text(encoding="utf-8")
        with self.connect() as conn:
            # executescript exécute un script DDL multi-instructions ; il est
            # enveloppé dans une transaction explicite pour être tout-ou-rien.
            conn.executescript("BEGIN;\n" + script + "\nCOMMIT;")
            problems = conn.execute("PRAGMA foreign_key_check").fetchall()
            if problems:
                raise RuntimeError(f"Violation d'intégrité référentielle détectée : {problems}")
