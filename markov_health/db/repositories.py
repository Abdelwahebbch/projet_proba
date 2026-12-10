"""Couche d'accès aux données (Repository pattern).

Règles :
  * TOUTES les requêtes sont paramétrées (placeholders `?` / `:nom`) : les
    valeurs ne sont jamais concaténées dans le SQL → aucune injection possible ;
  * les fonctions reçoivent une connexion déjà ouverte et NE gèrent PAS les
    transactions : c'est la couche service qui définit les frontières
    transactionnelles (plusieurs appels de repository = une seule transaction).
"""
from __future__ import annotations

import sqlite3
from typing import Any, Iterable, Sequence

import numpy as np

Row = sqlite3.Row


def _rows(cur: sqlite3.Cursor) -> list[dict[str, Any]]:
    return [dict(r) for r in cur.fetchall()]


def _row(cur: sqlite3.Cursor) -> dict[str, Any] | None:
    r = cur.fetchone()
    return dict(r) if r is not None else None


# ======================================================================
# États de santé
# ======================================================================
class StateRepository:
    @staticmethod
    def upsert_all(conn: sqlite3.Connection, states: Iterable[dict[str, Any]]) -> None:
        conn.executemany(
            """INSERT INTO health_states(id, code, label, severity, description, color)
               VALUES (:id, :code, :label, :severity, :description, :color)
               ON CONFLICT(id) DO UPDATE SET code = excluded.code, label = excluded.label,
                   severity = excluded.severity, description = excluded.description,
                   color = excluded.color""",
            list(states),
        )

    @staticmethod
    def list_all(conn: sqlite3.Connection) -> list[dict[str, Any]]:
        return _rows(conn.execute("SELECT * FROM health_states ORDER BY severity"))


# ======================================================================
# Patients
# ======================================================================
class PatientRepository:
    COLUMNS = ("last_name", "first_name", "birth_date", "sex", "phone", "notes")

    @staticmethod
    def next_record_number(conn: sqlite3.Connection) -> str:
        """Prochain numéro de dossier. Appelé DANS une transaction BEGIN IMMEDIATE :
        le verrou d'écriture garantit qu'aucun autre écrivain ne peut obtenir le même numéro."""
        (max_id,) = conn.execute("SELECT COALESCE(MAX(id), 0) FROM patients").fetchone()
        (seq,) = conn.execute("SELECT COALESCE((SELECT seq FROM sqlite_sequence WHERE name = 'patients'), 0)").fetchone()
        return f"PAT-{max(max_id, seq) + 1:05d}"

    @staticmethod
    def insert(conn: sqlite3.Connection, data: dict[str, Any], record_number: str) -> int:
        cur = conn.execute(
            """INSERT INTO patients(record_number, last_name, first_name, birth_date, sex, phone, notes)
               VALUES (:record_number, :last_name, :first_name, :birth_date, :sex, :phone, :notes)""",
            {**data, "record_number": record_number},
        )
        return int(cur.lastrowid)

    @staticmethod
    def update(conn: sqlite3.Connection, patient_id: int, data: dict[str, Any]) -> int:
        cur = conn.execute(
            """UPDATE patients SET last_name = :last_name, first_name = :first_name,
                   birth_date = :birth_date, sex = :sex, phone = :phone, notes = :notes
               WHERE id = :id""",
            {**data, "id": patient_id},
        )
        return cur.rowcount

    @staticmethod
    def delete(conn: sqlite3.Connection, patient_id: int) -> int:
        return conn.execute("DELETE FROM patients WHERE id = ?", (patient_id,)).rowcount

    @staticmethod
    def get(conn: sqlite3.Connection, patient_id: int) -> dict[str, Any] | None:
        return _row(conn.execute("SELECT * FROM patients WHERE id = ?", (patient_id,)))

    @staticmethod
    def list(conn: sqlite3.Connection, search: str | None = None) -> list[dict[str, Any]]:
        """Liste des patients avec leur dernier état connu (sous-requête corrélée)."""
        sql = """
            SELECT p.*,
                   lo.observed_on AS last_observed_on,
                   lo.state_id    AS last_state_id,
                   (SELECT COUNT(*) FROM observations o WHERE o.patient_id = p.id) AS n_observations,
                   (SELECT COUNT(*) FROM predictions  r WHERE r.patient_id = p.id) AS n_predictions
            FROM patients p
            LEFT JOIN observations lo
                   ON lo.id = (SELECT o2.id FROM observations o2
                               WHERE o2.patient_id = p.id
                               ORDER BY o2.observed_on DESC LIMIT 1)
        """
        params: list[Any] = []
        if search:
            # Le motif LIKE est passé en paramètre (jamais concaténé dans la requête)
            sql += """ WHERE p.last_name LIKE ? ESCAPE '\\' OR p.first_name LIKE ? ESCAPE '\\'
                       OR p.record_number LIKE ? ESCAPE '\\'"""
            escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            params = [f"%{escaped}%"] * 3
        sql += " ORDER BY p.last_name COLLATE NOCASE, p.first_name COLLATE NOCASE"
        return _rows(conn.execute(sql, params))

    @staticmethod
    def count(conn: sqlite3.Connection) -> int:
        return conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0]


# ======================================================================
# Observations
# ======================================================================
class ObservationRepository:
    @staticmethod
    def insert(conn: sqlite3.Connection, patient_id: int, data: dict[str, Any]) -> int:
        cur = conn.execute(
            """INSERT INTO observations(patient_id, state_id, observed_on, temperature,
                                        heart_rate, spo2, systolic_bp, notes)
               VALUES (:patient_id, :state_id, :observed_on, :temperature,
                       :heart_rate, :spo2, :systolic_bp, :notes)""",
            {**data, "patient_id": patient_id},
        )
        return int(cur.lastrowid)

    @staticmethod
    def insert_many(conn: sqlite3.Connection, patient_id: int, rows: Sequence[dict[str, Any]]) -> None:
        conn.executemany(
            """INSERT INTO observations(patient_id, state_id, observed_on, temperature,
                                        heart_rate, spo2, systolic_bp, notes)
               VALUES (:patient_id, :state_id, :observed_on, :temperature,
                       :heart_rate, :spo2, :systolic_bp, :notes)""",
            [{**r, "patient_id": patient_id} for r in rows],
        )

    @staticmethod
    def update(conn: sqlite3.Connection, observation_id: int, data: dict[str, Any]) -> int:
        return conn.execute(
            """UPDATE observations SET state_id = :state_id, observed_on = :observed_on,
                   temperature = :temperature, heart_rate = :heart_rate, spo2 = :spo2,
                   systolic_bp = :systolic_bp, notes = :notes
               WHERE id = :id""",
            {**data, "id": observation_id},
        ).rowcount

    @staticmethod
    def delete(conn: sqlite3.Connection, observation_id: int) -> int:
        return conn.execute("DELETE FROM observations WHERE id = ?", (observation_id,)).rowcount

    @staticmethod
    def get(conn: sqlite3.Connection, observation_id: int) -> dict[str, Any] | None:
        return _row(conn.execute("SELECT * FROM observations WHERE id = ?", (observation_id,)))

    @staticmethod
    def list_by_patient(conn: sqlite3.Connection, patient_id: int) -> list[dict[str, Any]]:
        return _rows(conn.execute(
            """SELECT o.*, s.label AS state_label, s.color AS state_color
               FROM observations o JOIN health_states s ON s.id = o.state_id
               WHERE o.patient_id = ? ORDER BY o.observed_on""",
            (patient_id,)))

    @staticmethod
    def latest(conn: sqlite3.Connection, patient_id: int) -> dict[str, Any] | None:
        return _row(conn.execute(
            "SELECT * FROM observations WHERE patient_id = ? ORDER BY observed_on DESC LIMIT 1",
            (patient_id,)))

    @staticmethod
    def consecutive_pairs(conn: sqlite3.Connection, step_days: int) -> list[tuple[int, int]]:
        """Toutes les transitions observées (état_t, état_{t+1}) de tous les patients.

        Fonction fenêtre LAG : pour chaque observation, on récupère l'observation
        précédente du MÊME patient ; on ne garde que les couples séparés d'exactement
        `step_days` jours (sinon ce n'est pas une transition « en un pas »).
        """
        cur = conn.execute(
            """WITH ordered AS (
                   SELECT patient_id, state_id, observed_on,
                          LAG(state_id)    OVER w AS prev_state,
                          LAG(observed_on) OVER w AS prev_date
                   FROM observations
                   WINDOW w AS (PARTITION BY patient_id ORDER BY observed_on)
               )
               SELECT prev_state, state_id FROM ordered
               WHERE prev_state IS NOT NULL
                 AND julianday(observed_on) - julianday(prev_date) = ?""",
            (step_days,))
        return [(int(a), int(b)) for a, b in cur.fetchall()]

    @staticmethod
    def count(conn: sqlite3.Connection) -> int:
        return conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0]

    @staticmethod
    def current_state_distribution(conn: sqlite3.Connection) -> list[dict[str, Any]]:
        """Nombre de patients par état, d'après leur DERNIÈRE observation (ROW_NUMBER)."""
        return _rows(conn.execute(
            """WITH last AS (
                   SELECT patient_id, state_id,
                          ROW_NUMBER() OVER (PARTITION BY patient_id ORDER BY observed_on DESC) AS rn
                   FROM observations)
               SELECT s.id AS state_id, s.label, s.color, COUNT(l.patient_id) AS n_patients
               FROM health_states s LEFT JOIN last l ON l.state_id = s.id AND l.rn = 1
               GROUP BY s.id ORDER BY s.severity"""))

    @staticmethod
    def observations_per_state(conn: sqlite3.Connection) -> list[dict[str, Any]]:
        return _rows(conn.execute(
            """SELECT s.id AS state_id, s.label, COUNT(o.id) AS n
               FROM health_states s LEFT JOIN observations o ON o.state_id = s.id
               GROUP BY s.id ORDER BY s.severity"""))


# ======================================================================
# Modèles de transition
# ======================================================================
class ModelRepository:
    @staticmethod
    def insert(conn: sqlite3.Connection, name: str, method: str, description: str | None,
               time_step_days: int, n_transitions: int, smoothing: float) -> int:
        cur = conn.execute(
            """INSERT INTO transition_models(name, method, description, time_step_days,
                                             n_transitions, smoothing)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (name, method, description, time_step_days, n_transitions, smoothing))
        return int(cur.lastrowid)

    @staticmethod
    def insert_matrix(conn: sqlite3.Connection, model_id: int, P: np.ndarray,
                      counts: np.ndarray | None = None) -> None:
        k = P.shape[0]
        counts = counts if counts is not None else np.zeros((k, k), dtype=int)
        conn.executemany(
            """INSERT INTO transition_probabilities(model_id, from_state_id, to_state_id,
                                                    probability, transition_count)
               VALUES (?, ?, ?, ?, ?)""",
            [(model_id, i, j, float(P[i, j]), int(counts[i, j])) for i in range(k) for j in range(k)])

    @staticmethod
    def row_sum_violations(conn: sqlite3.Connection, model_id: int, tol: float) -> list[dict[str, Any]]:
        """Contrôle d'intégrité « matrice stochastique » effectué en SQL, dans la transaction."""
        return _rows(conn.execute(
            """SELECT from_state_id, SUM(probability) AS total, COUNT(*) AS n
               FROM transition_probabilities WHERE model_id = ?
               GROUP BY from_state_id
               HAVING ABS(SUM(probability) - 1.0) > ? OR COUNT(*) <> (SELECT COUNT(*) FROM health_states)""",
            (model_id, tol)))

    @staticmethod
    def get(conn: sqlite3.Connection, model_id: int) -> dict[str, Any] | None:
        return _row(conn.execute(
            """SELECT m.*, (SELECT COUNT(*) FROM predictions p WHERE p.model_id = m.id) AS n_predictions
               FROM transition_models m WHERE m.id = ?""", (model_id,)))

    @staticmethod
    def get_by_name(conn: sqlite3.Connection, name: str) -> dict[str, Any] | None:
        return _row(conn.execute("SELECT * FROM transition_models WHERE name = ?", (name,)))

    @staticmethod
    def get_default(conn: sqlite3.Connection) -> dict[str, Any] | None:
        return _row(conn.execute("SELECT * FROM transition_models WHERE is_default = 1"))

    @staticmethod
    def list(conn: sqlite3.Connection) -> list[dict[str, Any]]:
        return _rows(conn.execute(
            """SELECT m.*, (SELECT COUNT(*) FROM predictions p WHERE p.model_id = m.id) AS n_predictions
               FROM transition_models m ORDER BY m.is_default DESC, m.created_at, m.id"""))

    @staticmethod
    def matrix(conn: sqlite3.Connection, model_id: int, k: int) -> tuple[np.ndarray, np.ndarray]:
        P = np.zeros((k, k))
        N = np.zeros((k, k), dtype=np.int64)
        rows = conn.execute(
            """SELECT from_state_id, to_state_id, probability, transition_count
               FROM transition_probabilities WHERE model_id = ?""", (model_id,)).fetchall()
        for r in rows:
            P[r["from_state_id"], r["to_state_id"]] = r["probability"]
            N[r["from_state_id"], r["to_state_id"]] = r["transition_count"]
        return P, N

    @staticmethod
    def clear_default(conn: sqlite3.Connection) -> None:
        conn.execute("UPDATE transition_models SET is_default = 0 WHERE is_default = 1")

    @staticmethod
    def set_default(conn: sqlite3.Connection, model_id: int) -> int:
        return conn.execute("UPDATE transition_models SET is_default = 1 WHERE id = ?", (model_id,)).rowcount

    @staticmethod
    def update_meta(conn: sqlite3.Connection, model_id: int, name: str, description: str | None) -> int:
        return conn.execute("UPDATE transition_models SET name = ?, description = ? WHERE id = ?",
                            (name, description, model_id)).rowcount

    @staticmethod
    def delete(conn: sqlite3.Connection, model_id: int) -> int:
        return conn.execute("DELETE FROM transition_models WHERE id = ?", (model_id,)).rowcount

    @staticmethod
    def count(conn: sqlite3.Connection) -> int:
        return conn.execute("SELECT COUNT(*) FROM transition_models").fetchone()[0]


# ======================================================================
# Prédictions
# ======================================================================
class PredictionRepository:
    @staticmethod
    def insert(conn: sqlite3.Connection, data: dict[str, Any]) -> int:
        cur = conn.execute(
            """INSERT INTO predictions(patient_id, model_id, base_observation_id, initial_state_id,
                   start_date, horizon, most_likely_state_id, most_likely_prob,
                   expected_severity, critical_risk, expected_recovery)
               VALUES (:patient_id, :model_id, :base_observation_id, :initial_state_id,
                   :start_date, :horizon, :most_likely_state_id, :most_likely_prob,
                   :expected_severity, :critical_risk, :expected_recovery)""",
            data)
        return int(cur.lastrowid)

    @staticmethod
    def insert_results(conn: sqlite3.Connection, prediction_id: int, distributions: np.ndarray) -> None:
        conn.executemany(
            "INSERT INTO prediction_results(prediction_id, step, state_id, probability) VALUES (?, ?, ?, ?)",
            [(prediction_id, t, j, float(min(max(distributions[t, j], 0.0), 1.0)))
             for t in range(distributions.shape[0]) for j in range(distributions.shape[1])])

    @staticmethod
    def step_sum_violations(conn: sqlite3.Connection, prediction_id: int, tol: float) -> list[dict[str, Any]]:
        return _rows(conn.execute(
            """SELECT step, SUM(probability) AS total FROM prediction_results
               WHERE prediction_id = ? GROUP BY step HAVING ABS(SUM(probability) - 1.0) > ?""",
            (prediction_id, tol)))

    @staticmethod
    def get(conn: sqlite3.Connection, prediction_id: int) -> dict[str, Any] | None:
        return _row(conn.execute(
            """SELECT p.*, m.name AS model_name FROM predictions p
               JOIN transition_models m ON m.id = p.model_id WHERE p.id = ?""", (prediction_id,)))

    @staticmethod
    def results(conn: sqlite3.Connection, prediction_id: int, k: int) -> np.ndarray:
        rows = conn.execute(
            "SELECT step, state_id, probability FROM prediction_results WHERE prediction_id = ? ORDER BY step",
            (prediction_id,)).fetchall()
        n = max((r["step"] for r in rows), default=-1) + 1
        out = np.zeros((n, k))
        for r in rows:
            out[r["step"], r["state_id"]] = r["probability"]
        return out

    @staticmethod
    def list(conn: sqlite3.Connection, patient_id: int | None = None, limit: int | None = None) -> list[dict[str, Any]]:
        sql = """SELECT p.*, m.name AS model_name,
                        pt.record_number, pt.last_name, pt.first_name,
                        si.label AS initial_label, sm.label AS most_likely_label
                 FROM predictions p
                 JOIN transition_models m ON m.id = p.model_id
                 JOIN patients pt ON pt.id = p.patient_id
                 JOIN health_states si ON si.id = p.initial_state_id
                 JOIN health_states sm ON sm.id = p.most_likely_state_id"""
        params: list[Any] = []
        if patient_id is not None:
            sql += " WHERE p.patient_id = ?"
            params.append(patient_id)
        sql += " ORDER BY p.created_at DESC, p.id DESC"
        if limit is not None:
            sql += " LIMIT ?"
            params.append(int(limit))
        return _rows(conn.execute(sql, params))

    @staticmethod
    def delete(conn: sqlite3.Connection, prediction_id: int) -> int:
        return conn.execute("DELETE FROM predictions WHERE id = ?", (prediction_id,)).rowcount

    @staticmethod
    def count(conn: sqlite3.Connection) -> int:
        return conn.execute("SELECT COUNT(*) FROM predictions").fetchone()[0]


# ======================================================================
# Journal d'audit
# ======================================================================
class AuditRepository:
    @staticmethod
    def list(conn: sqlite3.Connection, limit: int = 200, table: str | None = None) -> list[dict[str, Any]]:
        if table:
            return _rows(conn.execute(
                "SELECT * FROM audit_log WHERE table_name = ? ORDER BY id DESC LIMIT ?", (table, limit)))
        return _rows(conn.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)))
