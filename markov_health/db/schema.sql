-- =====================================================================
--  Schéma relationnel — Prédiction de l'état de santé par chaîne de Markov
--  SGBD : SQLite 3  (contraintes de clés étrangères activées par PRAGMA)
--  Forme normale : 3FN — chaque fait est stocké une seule fois :
--    * les états de santé sont une table de référence (pas de libellés recopiés) ;
--    * une matrice de transition = 1 en-tête (transition_models)
--      + k×k lignes (transition_probabilities) ;
--    * une prédiction = 1 en-tête (predictions) + (n+1)×k probabilités
--      (prediction_results).
--  Ce script est idempotent (IF NOT EXISTS) : il peut être rejoué sans risque.
-- =====================================================================

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------
-- Espace d'états E de la chaîne (table de référence)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS health_states (
    id          INTEGER PRIMARY KEY,                        -- = indice dans la matrice (0..4)
    code        TEXT    NOT NULL UNIQUE,
    label       TEXT    NOT NULL UNIQUE,
    severity    INTEGER NOT NULL UNIQUE CHECK (severity BETWEEN 0 AND 4),
    description TEXT    NOT NULL,
    color       TEXT    NOT NULL CHECK (color GLOB '#[0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F]')
);

-- ---------------------------------------------------------------------
-- Patients
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS patients (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    record_number   TEXT    NOT NULL UNIQUE,                -- n° de dossier « PAT-00001 »
    last_name       TEXT    NOT NULL CHECK (length(trim(last_name)) > 0),
    first_name      TEXT    NOT NULL CHECK (length(trim(first_name)) > 0),
    birth_date      TEXT    NOT NULL CHECK (date(birth_date) IS NOT NULL AND date(birth_date) = birth_date),
    sex             TEXT    NOT NULL CHECK (sex IN ('M', 'F')),
    phone           TEXT,
    notes           TEXT,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    -- Anti-doublon : une même personne (nom, prénom, date de naissance) n'est saisie qu'une fois
    UNIQUE (last_name COLLATE NOCASE, first_name COLLATE NOCASE, birth_date)
);

-- ---------------------------------------------------------------------
-- Observations : l'état de santé constaté d'un patient à une date donnée.
-- Les séquences d'observations quotidiennes constituent les réalisations
-- de la chaîne utilisées pour l'estimation de P.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS observations (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id      INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    state_id        INTEGER NOT NULL REFERENCES health_states(id) ON DELETE RESTRICT,
    observed_on     TEXT    NOT NULL CHECK (date(observed_on) IS NOT NULL AND date(observed_on) = observed_on),
    temperature     REAL    CHECK (temperature IS NULL OR temperature BETWEEN 30 AND 45),
    heart_rate      INTEGER CHECK (heart_rate  IS NULL OR heart_rate  BETWEEN 20 AND 250),
    spo2            INTEGER CHECK (spo2        IS NULL OR spo2        BETWEEN 50 AND 100),
    systolic_bp     INTEGER CHECK (systolic_bp IS NULL OR systolic_bp BETWEEN 50 AND 260),
    notes           TEXT,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    -- Un seul état par patient et par jour (pas de temps de la chaîne = 1 jour)
    UNIQUE (patient_id, observed_on)
);
-- L'index implicite de UNIQUE(patient_id, observed_on) sert déjà aux requêtes par patient triées par date.
CREATE INDEX IF NOT EXISTS idx_observations_state ON observations(state_id);

-- ---------------------------------------------------------------------
-- Modèles de Markov (matrices de transition) — IMMUTABLES une fois utilisés
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS transition_models (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL UNIQUE CHECK (length(trim(name)) > 0),
    method          TEXT    NOT NULL CHECK (method IN ('reference', 'mle', 'custom')),
    description     TEXT,
    time_step_days  INTEGER NOT NULL DEFAULT 1 CHECK (time_step_days >= 1),
    n_transitions   INTEGER NOT NULL DEFAULT 0 CHECK (n_transitions >= 0),
    smoothing       REAL    NOT NULL DEFAULT 0 CHECK (smoothing >= 0),
    is_default      INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);
-- Index unique PARTIEL : au plus un modèle par défaut dans toute la base.
CREATE UNIQUE INDEX IF NOT EXISTS ux_transition_models_single_default
    ON transition_models(is_default) WHERE is_default = 1;

CREATE TABLE IF NOT EXISTS transition_probabilities (
    model_id         INTEGER NOT NULL REFERENCES transition_models(id) ON DELETE CASCADE,
    from_state_id    INTEGER NOT NULL REFERENCES health_states(id),
    to_state_id      INTEGER NOT NULL REFERENCES health_states(id),
    probability      REAL    NOT NULL CHECK (probability >= 0 AND probability <= 1),
    transition_count INTEGER NOT NULL DEFAULT 0 CHECK (transition_count >= 0),
    PRIMARY KEY (model_id, from_state_id, to_state_id)
) WITHOUT ROWID;

-- ---------------------------------------------------------------------
-- Prédictions (en-tête) et distributions π(t) calculées (détail)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS predictions (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id           INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    -- RESTRICT : impossible de supprimer un modèle ayant servi à une prédiction
    model_id             INTEGER NOT NULL REFERENCES transition_models(id) ON DELETE RESTRICT,
    base_observation_id  INTEGER REFERENCES observations(id) ON DELETE SET NULL,
    initial_state_id     INTEGER NOT NULL REFERENCES health_states(id),
    start_date           TEXT    NOT NULL CHECK (date(start_date) IS NOT NULL AND date(start_date) = start_date),
    horizon              INTEGER NOT NULL CHECK (horizon BETWEEN 1 AND 365),
    most_likely_state_id INTEGER NOT NULL REFERENCES health_states(id),
    most_likely_prob     REAL    NOT NULL CHECK (most_likely_prob BETWEEN 0 AND 1),
    expected_severity    REAL    NOT NULL CHECK (expected_severity BETWEEN 0 AND 4),
    critical_risk        REAL    NOT NULL CHECK (critical_risk BETWEEN 0 AND 1),
    expected_recovery    REAL    CHECK (expected_recovery IS NULL OR expected_recovery >= 0),
    created_at           TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_predictions_patient ON predictions(patient_id, created_at);
CREATE INDEX IF NOT EXISTS idx_predictions_model   ON predictions(model_id);

CREATE TABLE IF NOT EXISTS prediction_results (
    prediction_id INTEGER NOT NULL REFERENCES predictions(id) ON DELETE CASCADE,
    step          INTEGER NOT NULL CHECK (step >= 0),
    state_id      INTEGER NOT NULL REFERENCES health_states(id),
    probability   REAL    NOT NULL CHECK (probability >= 0 AND probability <= 1),
    PRIMARY KEY (prediction_id, step, state_id)
) WITHOUT ROWID;

-- ---------------------------------------------------------------------
-- Journal d'audit (historique), alimenté par triggers.
-- Pas de clé étrangère : l'historique doit survivre à la suppression.
-- Les écritures du journal font partie de la MÊME transaction que
-- l'opération : un ROLLBACK annule aussi l'entrée du journal.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS audit_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    table_name  TEXT    NOT NULL,
    record_id   INTEGER NOT NULL,
    action      TEXT    NOT NULL CHECK (action IN ('INSERT', 'UPDATE', 'DELETE')),
    details     TEXT,
    logged_at   TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_audit_logged_at ON audit_log(logged_at);

-- =====================================================================
--  TRIGGERS — règles d'intégrité non exprimables par CHECK
-- =====================================================================

-- Mise à jour automatique de patients.updated_at
CREATE TRIGGER IF NOT EXISTS trg_patients_touch
AFTER UPDATE ON patients FOR EACH ROW
WHEN NEW.updated_at = OLD.updated_at
BEGIN
    UPDATE patients SET updated_at = datetime('now') WHERE id = NEW.id;
END;

-- Une observation ne peut pas précéder la naissance du patient
CREATE TRIGGER IF NOT EXISTS trg_observations_after_birth_ins
BEFORE INSERT ON observations FOR EACH ROW
WHEN NEW.observed_on < (SELECT birth_date FROM patients WHERE id = NEW.patient_id)
BEGIN
    SELECT RAISE(ABORT, 'Observation antérieure à la date de naissance du patient');
END;

CREATE TRIGGER IF NOT EXISTS trg_observations_after_birth_upd
BEFORE UPDATE OF observed_on, patient_id ON observations FOR EACH ROW
WHEN NEW.observed_on < (SELECT birth_date FROM patients WHERE id = NEW.patient_id)
BEGIN
    SELECT RAISE(ABORT, 'Observation antérieure à la date de naissance du patient');
END;

-- La date de naissance ne peut pas être postérieure à une observation existante
CREATE TRIGGER IF NOT EXISTS trg_patients_birth_before_obs
BEFORE UPDATE OF birth_date ON patients FOR EACH ROW
WHEN EXISTS (SELECT 1 FROM observations WHERE patient_id = NEW.id AND observed_on < NEW.birth_date)
BEGIN
    SELECT RAISE(ABORT, 'Date de naissance postérieure à des observations existantes');
END;

-- Une matrice ayant servi à des prédictions est figée (reproductibilité)
CREATE TRIGGER IF NOT EXISTS trg_transition_probabilities_frozen
BEFORE UPDATE ON transition_probabilities FOR EACH ROW
WHEN EXISTS (SELECT 1 FROM predictions WHERE model_id = OLD.model_id)
BEGIN
    SELECT RAISE(ABORT, 'Modèle utilisé par des prédictions : probabilités non modifiables');
END;

-- Audit des patients
CREATE TRIGGER IF NOT EXISTS trg_audit_patients_ins AFTER INSERT ON patients
BEGIN
    INSERT INTO audit_log(table_name, record_id, action, details)
    VALUES ('patients', NEW.id, 'INSERT', NEW.record_number || ' ' || NEW.last_name || ' ' || NEW.first_name);
END;
CREATE TRIGGER IF NOT EXISTS trg_audit_patients_upd AFTER UPDATE ON patients
WHEN NEW.updated_at = OLD.updated_at   -- évite la double entrée due à trg_patients_touch
BEGIN
    INSERT INTO audit_log(table_name, record_id, action, details)
    VALUES ('patients', NEW.id, 'UPDATE', NEW.record_number || ' ' || NEW.last_name || ' ' || NEW.first_name);
END;
CREATE TRIGGER IF NOT EXISTS trg_audit_patients_del AFTER DELETE ON patients
BEGIN
    INSERT INTO audit_log(table_name, record_id, action, details)
    VALUES ('patients', OLD.id, 'DELETE', OLD.record_number || ' ' || OLD.last_name || ' ' || OLD.first_name);
END;

-- Audit des observations
CREATE TRIGGER IF NOT EXISTS trg_audit_observations_ins AFTER INSERT ON observations
BEGIN
    INSERT INTO audit_log(table_name, record_id, action, details)
    VALUES ('observations', NEW.id, 'INSERT',
            'patient ' || NEW.patient_id || ', ' || NEW.observed_on || ', état ' || NEW.state_id);
END;
CREATE TRIGGER IF NOT EXISTS trg_audit_observations_upd AFTER UPDATE ON observations
BEGIN
    INSERT INTO audit_log(table_name, record_id, action, details)
    VALUES ('observations', NEW.id, 'UPDATE',
            'patient ' || NEW.patient_id || ', ' || NEW.observed_on || ', état ' || OLD.state_id || ' → ' || NEW.state_id);
END;
CREATE TRIGGER IF NOT EXISTS trg_audit_observations_del AFTER DELETE ON observations
BEGIN
    INSERT INTO audit_log(table_name, record_id, action, details)
    VALUES ('observations', OLD.id, 'DELETE',
            'patient ' || OLD.patient_id || ', ' || OLD.observed_on || ', état ' || OLD.state_id);
END;

-- Audit des modèles et des prédictions
CREATE TRIGGER IF NOT EXISTS trg_audit_models_ins AFTER INSERT ON transition_models
BEGIN
    INSERT INTO audit_log(table_name, record_id, action, details)
    VALUES ('transition_models', NEW.id, 'INSERT', NEW.name || ' (' || NEW.method || ')');
END;
CREATE TRIGGER IF NOT EXISTS trg_audit_models_del AFTER DELETE ON transition_models
BEGIN
    INSERT INTO audit_log(table_name, record_id, action, details)
    VALUES ('transition_models', OLD.id, 'DELETE', OLD.name);
END;
CREATE TRIGGER IF NOT EXISTS trg_audit_predictions_ins AFTER INSERT ON predictions
BEGIN
    INSERT INTO audit_log(table_name, record_id, action, details)
    VALUES ('predictions', NEW.id, 'INSERT',
            'patient ' || NEW.patient_id || ', modèle ' || NEW.model_id || ', horizon ' || NEW.horizon);
END;
CREATE TRIGGER IF NOT EXISTS trg_audit_predictions_del AFTER DELETE ON predictions
BEGIN
    INSERT INTO audit_log(table_name, record_id, action, details)
    VALUES ('predictions', OLD.id, 'DELETE', 'patient ' || OLD.patient_id);
END;

PRAGMA user_version = 1;
