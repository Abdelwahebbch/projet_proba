"""Génère un jeu de données de démonstration SYNTHÉTIQUE.

Les trajectoires d'états sont SIMULÉES avec la chaîne de Markov de référence
(méthode de Monte-Carlo) ; les constantes vitales sont tirées autour de
valeurs typiques de chaque état. Aucune donnée réelle de patient n'est utilisée.

Usage :
    python -m scripts.seed_demo --reset            # base neuve + données de démo
    python -m scripts.seed_demo --patients 40 --seed 7
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from markov_health import config  # noqa: E402
from markov_health.core.markov import MarkovChain  # noqa: E402
from markov_health.core.states import REFERENCE_MATRIX, STATE_LABELS  # noqa: E402
from markov_health.db.repositories import ObservationRepository  # noqa: E402
from markov_health.services import build_services  # noqa: E402
from markov_health.services.errors import translate_db_errors  # noqa: E402
from scripts.init_db import reset_database  # noqa: E402

LAST_NAMES = ["Ben Salah", "Trabelsi", "Gharbi", "Hammami", "Jaziri", "Mansouri", "Bouaziz", "Khelifi",
              "Dridi", "Sassi", "Martin", "Bernard", "Dubois", "Laurent", "Haddad", "Chebbi", "Ayari",
              "Mejri", "Zouari", "Ferchichi", "Rekik", "Belhadj", "Moreau", "Lefebvre", "Amri"]
FIRST_NAMES_M = ["Ahmed", "Mohamed", "Youssef", "Karim", "Sami", "Hedi", "Omar", "Lucas", "Hugo", "Walid", "Nizar"]
FIRST_NAMES_F = ["Amira", "Salma", "Ines", "Leila", "Mariem", "Sarra", "Emma", "Chloe", "Rim", "Nour", "Yasmine"]

# Constantes vitales moyennes par état (Sain → Critique) et écarts-types (synthétiques)
VITALS = {
    "temperature": ([36.8, 37.3, 37.9, 38.5, 39.1], 0.3),
    "heart_rate": ([72, 84, 97, 111, 126], 7),
    "spo2": ([98, 97, 94, 91, 86], 1.5),
    "systolic_bp": ([121, 126, 117, 106, 92], 9),
}


def vitals_for(state: int, rng: np.random.Generator) -> dict:
    t = rng.normal(VITALS["temperature"][0][state], VITALS["temperature"][1])
    return {
        "temperature": round(float(np.clip(t, 35.0, 42.0)), 1),
        "heart_rate": int(np.clip(rng.normal(VITALS["heart_rate"][0][state], VITALS["heart_rate"][1]), 40, 180)),
        "spo2": int(np.clip(round(rng.normal(VITALS["spo2"][0][state], VITALS["spo2"][1])), 70, 100)),
        "systolic_bp": int(np.clip(rng.normal(VITALS["systolic_bp"][0][state], VITALS["systolic_bp"][1]), 70, 200)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", type=Path, default=config.DB_PATH)
    parser.add_argument("--reset", action="store_true", help="repart d'une base vide")
    parser.add_argument("--patients", type=int, default=30)
    parser.add_argument("--seed", type=int, default=42, help="graine aléatoire (reproductibilité)")
    args = parser.parse_args()

    if args.reset:
        reset_database(args.db)
    services = build_services(args.db)
    rng = np.random.default_rng(args.seed)
    chain = MarkovChain(REFERENCE_MATRIX, STATE_LABELS)
    today = date.today()
    initial_law = np.array([0.30, 0.30, 0.20, 0.13, 0.07])

    created = 0
    used_names: set[tuple[str, str]] = set()
    attempts = 0
    while created < args.patients and attempts < 20 * args.patients:
        attempts += 1
        sex = str(rng.choice(["M", "F"]))
        first = str(rng.choice(FIRST_NAMES_M if sex == "M" else FIRST_NAMES_F))
        last = str(rng.choice(LAST_NAMES))
        if (last, first) in used_names:
            continue
        used_names.add((last, first))
        birth = date(int(rng.integers(1940, 2008)), int(rng.integers(1, 13)), int(rng.integers(1, 29)))

        # Trajectoire simulée par la chaîne : X_0 ~ loi initiale, X_{t+1} ~ P[X_t, ·]
        n_days = int(rng.integers(20, 91))
        start_state = int(rng.choice(5, p=initial_law))
        path = chain.simulate(start_state, n_days - 1, rng)
        end = today - timedelta(days=int(rng.integers(0, 6)))
        first_day = end - timedelta(days=n_days - 1)

        rows = []
        for t, state in enumerate(path):
            # ~5 % de jours manquants (sauf le premier et le dernier) : ces trous
            # ne génèrent pas de transition « en un pas » lors de l'estimation.
            if 0 < t < n_days - 1 and rng.random() < 0.05:
                continue
            rows.append({"state_id": int(state), "observed_on": (first_day + timedelta(days=t)).isoformat(),
                         **vitals_for(int(state), rng), "notes": None})

        patient_id = services.patients.create(
            {"last_name": last, "first_name": first, "birth_date": birth.isoformat(), "sex": sex,
             "phone": f"+216 {rng.integers(20, 99)} {rng.integers(100, 999)} {rng.integers(100, 999)}",
             "notes": "Patient fictif (données simulées)."},
            initial_observation=rows[0])
        # Les autres observations du patient : un seul lot, une seule transaction
        with translate_db_errors(), services.db.transaction() as conn:
            ObservationRepository.insert_many(conn, patient_id, rows[1:])
        created += 1

    # Modèle estimé par maximum de vraisemblance sur les données simulées
    mle_name = "EMV — données de démonstration"
    if not any(m["name"] == mle_name for m in services.models.list()):
        services.models.create_from_observations(mle_name, smoothing=0.0)

    # Quelques prédictions enregistrées pour alimenter l'historique
    for p in services.patients.list()[:8]:
        for horizon in (7, 30):
            services.predictions.save(services.predictions.compute(p["id"], horizon))

    stats = services.dashboard_stats()
    print(f"Base : {args.db.resolve()}")
    print(f"{created} patients, {stats['n_observations']} observations, "
          f"{stats['n_predictions']} prédictions, {stats['n_models']} modèles.")


if __name__ == "__main__":
    main()
