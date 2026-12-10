# Conception de la base de données

SGBD : **SQLite 3** (fichier `data/markov_health.db`), schéma complet dans
[`markov_health/db/schema.sql`](../markov_health/db/schema.sql).

## 1. Modèle relationnel

```mermaid
erDiagram
    health_states ||--o{ observations : "état constaté"
    health_states ||--o{ transition_probabilities : "from / to"
    patients ||--o{ observations : "a"
    patients ||--o{ predictions : "a"
    transition_models ||--|{ transition_probabilities : "contient k×k"
    transition_models ||--o{ predictions : "utilisé par (RESTRICT)"
    observations |o--o{ predictions : "base (SET NULL)"
    predictions ||--|{ prediction_results : "contient (n+1)×k"
```

| Table | Rôle | Clé primaire | Clés étrangères (action) |
|---|---|---|---|
| `health_states` | Espace d'états E (référence) | `id` (= indice 0..4) | — |
| `patients` | Patients | `id` | — |
| `observations` | État constaté d'un patient à une date | `id` | `patient_id` (CASCADE), `state_id` (RESTRICT) |
| `transition_models` | En-tête d'une matrice P | `id` | — |
| `transition_probabilities` | Les k² coefficients p_ij | (`model_id`, `from_state_id`, `to_state_id`) | `model_id` (CASCADE), états |
| `predictions` | En-tête d'une prédiction | `id` | `patient_id` (CASCADE), `model_id` (**RESTRICT**), `base_observation_id` (SET NULL) |
| `prediction_results` | Les probabilités π_j(t) | (`prediction_id`, `step`, `state_id`) | `prediction_id` (CASCADE) |
| `audit_log` | Historique des opérations (triggers) | `id` | aucune (doit survivre aux suppressions) |

**Normalisation (3FN)** : les libellés d'états ne sont stockés qu'une fois (`health_states`) ;
une matrice est décomposée en un en-tête + une ligne par coefficient (pas de colonne « matrice JSON ») ;
une prédiction est décomposée de même. Aucune donnée calculable n'est dupliquée, à l'exception des
indicateurs résumés de `predictions` (état le plus probable, gravité attendue…) conservés volontairement
comme **instantané historique**.

## 2. Contraintes d'intégrité

| Règle | Mécanisme |
|---|---|
| Pas de doublon de patient (nom, prénom, date de naissance, insensible à la casse) | `UNIQUE (last_name COLLATE NOCASE, first_name COLLATE NOCASE, birth_date)` |
| Un seul état par patient et par jour (pas de la chaîne) | `UNIQUE (patient_id, observed_on)` |
| Dates valides au format ISO | `CHECK (date(x) IS NOT NULL AND date(x) = x)` |
| Probabilités dans [0, 1] | `CHECK (probability BETWEEN 0 AND 1)` |
| Chaque ligne de P somme à 1 | contrôle SQL `GROUP BY … HAVING ABS(SUM(p) − 1) > ε` **dans la transaction** d'insertion |
| Chaque π(t) somme à 1 | idem pour `prediction_results` |
| Constantes vitales plausibles | `CHECK (spo2 BETWEEN 50 AND 100)`, etc. |
| Un seul modèle par défaut | **index unique partiel** `ON transition_models(is_default) WHERE is_default = 1` |
| Observation postérieure à la naissance | triggers `BEFORE INSERT/UPDATE` + `RAISE(ABORT, …)` |
| Modèle utilisé par une prédiction : non supprimable | `FOREIGN KEY … ON DELETE RESTRICT` |
| … et non modifiable (reproductibilité) | trigger `trg_transition_probabilities_frozen` |
| Suppression d'un patient → ses observations / prédictions | `ON DELETE CASCADE` |

Les clés étrangères sont activées sur **chaque connexion** (`PRAGMA foreign_keys = ON`, désactivé par
défaut dans SQLite). Index : implicites (clés primaires, `UNIQUE`) + `idx_observations_state`,
`idx_predictions_patient`, `idx_predictions_model`, `idx_audit_logged_at`.

## 3. Gestion des transactions

Le module `sqlite3` est utilisé en mode autocommit (`isolation_level=None`) : **aucune transaction
implicite**. Toute écriture passe par le gestionnaire de contexte `Database.transaction()` :

```python
with db.transaction() as conn:      # BEGIN IMMEDIATE (verrou d'écriture immédiat)
    ...                              # plusieurs requêtes paramétrées
                                     # COMMIT si aucune exception
                                     # ROLLBACK sinon, puis l'exception est propagée
```

Les **repositories** n'ouvrent jamais de transaction : c'est la **couche service** qui fixe les
frontières transactionnelles. Opérations multi-enregistrements atomiques :

| Opération | Écritures dans UNE transaction | En cas d'échec |
|---|---|---|
| Créer un patient + 1ʳᵉ observation | génération du n° de dossier, `INSERT patients`, `INSERT observations`, 2 entrées d'audit | aucun patient créé |
| Créer un modèle (référence, EMV, perso.) | `INSERT transition_models` + 25 `INSERT transition_probabilities` + contrôle des sommes (+ changement de défaut) | aucun modèle partiel |
| Changer le modèle par défaut | `UPDATE … SET is_default = 0` puis `UPDATE … SET is_default = 1` | l'ancien défaut est restauré |
| Enregistrer une prédiction | `INSERT predictions` + (n+1)×5 `INSERT prediction_results` + contrôle des sommes | aucune prédiction partielle |
| Supprimer un patient | `DELETE patients` + cascades + audit | rien n'est supprimé |
| Importer les observations d'un patient (démo) | `executemany` de toutes les observations | lot entier annulé |

`BEGIN IMMEDIATE` prend le verrou d'écriture dès le début : la lecture de `MAX(id)` pour générer le
numéro de dossier et l'insertion qui suit ne peuvent pas être entrelacées avec un autre écrivain.

Les erreurs SQLite (`IntegrityError`) sont traduites en erreurs métier (`DuplicateError`,
`IntegrityViolation`) **après** le ROLLBACK, et affichées en français dans l'interface.

## 4. Sécurité : requêtes paramétrées

Toutes les valeurs passent par des paramètres (`?` ou `:nom`), y compris les motifs de recherche
`LIKE` (dont les caractères `%` et `_` sont échappés). Exemple de test : la saisie
`Robert'); DROP TABLE patients;--` est stockée telle quelle comme texte et n'est jamais exécutée.

## 5. Tests

`tests/test_database.py` vérifie notamment : création atomique annulée si l'observation échoue (patient
et journal d'audit absents), doublons refusés, contraintes `CHECK`/FK/triggers actives même en SQL
direct, cascade de suppression, `ON DELETE RESTRICT`, trigger d'immutabilité, rollback du changement de
modèle par défaut, unicité du modèle par défaut, injection SQL neutralisée.
