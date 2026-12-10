"""Initialise la base SQLite : schéma, états de santé, modèle de référence.

Usage :
    python -m scripts.init_db            # crée / met à niveau (idempotent)
    python -m scripts.init_db --reset    # supprime la base puis la recrée
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from markov_health import config  # noqa: E402
from markov_health.services import build_services  # noqa: E402


def reset_database(path: Path) -> None:
    for suffix in ("", "-journal", "-wal", "-shm"):
        f = Path(str(path) + suffix)
        if f.exists():
            f.unlink()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", type=Path, default=config.DB_PATH, help="chemin du fichier SQLite")
    parser.add_argument("--reset", action="store_true", help="supprime la base existante")
    args = parser.parse_args()
    if args.reset:
        reset_database(args.db)
    services = build_services(args.db)
    print(f"Base initialisée : {args.db.resolve()}")
    for m in services.models.list():
        print(f"  modèle #{m['id']} « {m['name']} »{' (par défaut)' if m['is_default'] else ''}")


if __name__ == "__main__":
    main()
