"""Tests d'intégrité de la base : transactions, contraintes, cascades, triggers."""
import sqlite3
from datetime import date, timedelta

import numpy as np
import pytest

from markov_health.core.states import REFERENCE_MATRIX
from markov_health.db.repositories import ModelRepository, ObservationRepository
from markov_health.exceptions import DuplicateError, IntegrityViolation, NotFoundError, ValidationError
from markov_health.services import build_services

PATIENT = {"last_name": "Test", "first_name": "Alice", "birth_date": "1990-05-01", "sex": "F"}


@pytest.fixture
def svc(tmp_path):
    return build_services(tmp_path / "test.db")


def count(svc, table):
    with svc.db.connect() as conn:
        return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]  # table : constante de test


def obs(day: date, state: int = 1):
    return {"state_id": state, "observed_on": day.isoformat()}


def test_bootstrap_is_idempotent(svc, tmp_path):
    build_services(tmp_path / "test.db")
    assert count(svc, "health_states") == 5
    assert count(svc, "transition_models") == 1
    assert count(svc, "transition_probabilities") == 25


def test_patient_crud(svc):
    pid = svc.patients.create(PATIENT)
    p = svc.patients.get(pid)
    assert p["record_number"] == "PAT-00001" and p["last_name"] == "TEST"
    svc.patients.update(pid, {**PATIENT, "first_name": "Alicia"})
    assert svc.patients.get(pid)["first_name"] == "Alicia"
    svc.patients.delete(pid)
    with pytest.raises(NotFoundError):
        svc.patients.get(pid)


def test_duplicate_patient_rejected_case_insensitive(svc):
    svc.patients.create(PATIENT)
    with pytest.raises(DuplicateError):
        svc.patients.create({**PATIENT, "last_name": "test", "first_name": "ALICE"})
    assert count(svc, "patients") == 1


def test_atomic_patient_creation_rolls_back(svc, monkeypatch):
    """Si l'insertion de l'observation échoue, le patient ne doit PAS être créé."""
    def boom(*args, **kwargs):
        raise sqlite3.IntegrityError("échec simulé")
    monkeypatch.setattr(ObservationRepository, "insert", staticmethod(boom))
    audit_before = count(svc, "audit_log")
    with pytest.raises(IntegrityViolation):
        svc.patients.create(PATIENT, initial_observation=obs(date.today()))
    assert count(svc, "patients") == 0
    assert count(svc, "audit_log") == audit_before         # le journal est annulé avec le reste


def test_one_observation_per_day(svc):
    pid = svc.patients.create(PATIENT, initial_observation=obs(date.today()))
    with pytest.raises(DuplicateError):
        svc.observations.add(pid, obs(date.today(), 3))
    assert count(svc, "observations") == 1


def test_validation_errors(svc):
    with pytest.raises(ValidationError):
        svc.patients.create({**PATIENT, "birth_date": "2999-01-01"})
    pid = svc.patients.create(PATIENT)
    with pytest.raises(ValidationError):
        svc.observations.add(pid, {"state_id": 9, "observed_on": date.today().isoformat()})
    with pytest.raises(ValidationError):
        svc.observations.add(pid, {**obs(date.today()), "spo2": 150})
    with pytest.raises(ValidationError):
        svc.observations.add(pid, obs(date(1980, 1, 1)))      # avant la naissance


def test_db_trigger_blocks_observation_before_birth(svc):
    """Même en contournant la validation Python, la base refuse (trigger)."""
    pid = svc.patients.create(PATIENT)
    with svc.db.connect() as conn, pytest.raises(sqlite3.IntegrityError, match="naissance"):
        conn.execute("INSERT INTO observations(patient_id, state_id, observed_on) VALUES (?, 0, '1980-01-01')", (pid,))


def test_check_constraint_and_foreign_key_enforced(svc):
    with svc.db.connect() as conn:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO observations(patient_id, state_id, observed_on) VALUES (999, 0, '2024-01-01')")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO patients(record_number, last_name, first_name, birth_date, sex) "
                         "VALUES ('X', 'A', 'B', 'pas-une-date', 'M')")


def test_sql_injection_is_stored_as_plain_text(svc):
    evil = "Robert'); DROP TABLE patients;--"
    pid = svc.patients.create({**PATIENT, "notes": evil})
    assert svc.patients.get(pid)["notes"] == evil
    assert svc.patients.list("'; DROP TABLE patients;--") == []
    assert count(svc, "patients") == 1


def test_cascade_delete_patient(svc):
    pid = svc.patients.create(PATIENT, initial_observation=obs(date.today() - timedelta(days=1), 2))
    svc.observations.add(pid, obs(date.today(), 1))
    svc.predictions.save(svc.predictions.compute(pid, 5))
    assert count(svc, "prediction_results") == 6 * 5
    svc.patients.delete(pid)
    for table in ("observations", "predictions", "prediction_results"):
        assert count(svc, table) == 0


def test_prediction_saved_and_reloaded(svc):
    pid = svc.patients.create(PATIENT, initial_observation=obs(date.today(), 3))
    out = svc.predictions.compute(pid, 10)
    pred_id = svc.predictions.save(out)
    meta, results = svc.predictions.get_with_results(pred_id)
    assert meta["horizon"] == 10 and meta["initial_state_id"] == 3
    assert np.allclose(results, out.distributions)
    assert np.allclose(results[-1], np.eye(5)[3] @ np.linalg.matrix_power(REFERENCE_MATRIX, 10))


def test_model_used_by_prediction_cannot_be_deleted_or_modified(svc):
    pid = svc.patients.create(PATIENT, initial_observation=obs(date.today(), 1))
    mid = svc.models.create_custom("Perso", REFERENCE_MATRIX)
    svc.predictions.save(svc.predictions.compute(pid, 3, model_id=mid))
    with pytest.raises(IntegrityViolation):
        svc.models.delete(mid)
    with svc.db.connect() as conn:
        with pytest.raises(sqlite3.IntegrityError):          # ON DELETE RESTRICT
            conn.execute("DELETE FROM transition_models WHERE id = ?", (mid,))
        with pytest.raises(sqlite3.IntegrityError, match="non modifiables"):  # trigger
            conn.execute("UPDATE transition_probabilities SET probability = 0.5 WHERE model_id = ?", (mid,))


def test_invalid_matrix_creates_nothing(svc):
    bad = REFERENCE_MATRIX.copy()
    bad[0, 0] = 0.5
    with pytest.raises(Exception):
        svc.models.create_custom("Mauvais", bad)
    assert count(svc, "transition_models") == 1
    assert count(svc, "transition_probabilities") == 25


def test_set_default_rolls_back_on_unknown_model(svc):
    before = [m for m in svc.models.list() if m["is_default"]][0]["id"]
    with pytest.raises(NotFoundError):
        svc.models.set_default(12345)
    after = [m for m in svc.models.list() if m["is_default"]]
    assert len(after) == 1 and after[0]["id"] == before    # l'ancien défaut est restauré


def test_single_default_enforced_by_partial_index(svc):
    mid = svc.models.create_custom("Autre", REFERENCE_MATRIX)
    with svc.db.connect() as conn, pytest.raises(sqlite3.IntegrityError):
        ModelRepository.set_default(conn, mid)               # 2 défauts → refusé


def test_mle_model_from_observations(svc):
    pid = svc.patients.create(PATIENT)
    start = date.today() - timedelta(days=10)
    for t, s in enumerate([0, 0, 1, 2, 1, 0]):
        svc.observations.add(pid, obs(start + timedelta(days=t), s))
    svc.observations.add(pid, obs(start + timedelta(days=8), 4))   # trou de 3 jours : ignoré
    mid = svc.models.create_from_observations("EMV test")
    loaded = svc.models.load(mid)
    assert loaded.counts.sum() == 5
    assert loaded.chain.P[0].tolist() == pytest.approx([0.5, 0.5, 0, 0, 0])
    assert loaded.chain.P[1].tolist() == pytest.approx([0.5, 0, 0.5, 0, 0])
    # Aucune transition depuis Sévère/Critique → lignes de la référence
    assert np.allclose(loaded.chain.P[4], REFERENCE_MATRIX[4])
