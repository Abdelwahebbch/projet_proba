# Markov Santé — Prédiction de l'état de santé d'un patient par chaîne de Markov

Projet académique (probabilités) : application Python complète qui modélise l'évolution de l'état de
santé d'un patient par une **chaîne de Markov homogène à temps discret** et prédit la loi de son état
futur, $\pi(n) = \pi(0)\,P^n$.

> ⚠️ **Données synthétiques — démonstration académique.** Les matrices et les patients sont fictifs.
> Ce logiciel n'est pas un dispositif médical et ses résultats n'ont aucune valeur clinique.

## Fonctionnalités

* **Chaîne de Markov** (`markov_health/core/markov.py`) : validation de matrice stochastique,
  $P^n$ (Chapman–Kolmogorov), évolution $\pi(n)$, loi stationnaire, classification (irréductibilité,
  période, régularité, états absorbants), temps moyens de retour (Kac) et d'atteinte, probabilité
  d'atteindre un état avant $n$ pas, simulation de Monte-Carlo.
* **Estimation** (`markov_health/core/estimation.py`) : maximum de vraisemblance $\hat p_{ij} = n_{ij}/n_i$
  à partir des observations en base, lissage de Laplace, erreurs types.
* **Interface Streamlit** : tableau de bord, CRUD patients et observations, prédiction avec graphiques
  interactifs (Plotly), calcul détaillé pas à pas, vérification Monte-Carlo, gestion des modèles
  (matrice, graphe de transitions, propriétés, estimation, matrice personnalisée), historique et
  journal d'audit, page théorique.
* **Base SQLite** normalisée : clés étrangères, `CHECK`, `UNIQUE`, index, triggers, transactions
  explicites `BEGIN IMMEDIATE / COMMIT / ROLLBACK`, requêtes paramétrées.

## Installation

Prérequis : Python 3.11 ou plus récent.

```bash
cd projet_proba
python -m venv .venv

# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt
```

## Initialisation de la base

```bash
# Base vide : schéma + 5 états + matrice de référence (idempotent)
python -m scripts.init_db

# OU base de démonstration : 30 patients simulés par la chaîne, ~1 400 observations,
# un modèle estimé par maximum de vraisemblance, quelques prédictions
python -m scripts.seed_demo --reset
```

Options : `--db chemin.db` (autre fichier), `--patients 50`, `--seed 7`. La variable d'environnement
`MARKOV_HEALTH_DB` permet aussi de choisir le fichier de base utilisé par l'application.

L'application crée automatiquement le schéma au premier lancement si la base n'existe pas.

## Lancement

```bash
streamlit run app.py
```

puis ouvrir http://localhost:8501.

## Tests

```bash
python -m pytest
```

33 tests : formules fermées (chaîne à 2 états), Chapman–Kolmogorov, théorème de Kac, Monte-Carlo,
consistance de l'EMV, et intégrité de la base (rollback, doublons, cascades, RESTRICT, triggers,
injection SQL).

## Structure du projet

```
projet_proba/
├── app.py                      # point d'entrée Streamlit (navigation)
├── markov_health/              # BACKEND (aucune dépendance à l'interface)
│   ├── config.py               # constantes (pas de temps, tolérances, chemins)
│   ├── exceptions.py           # erreurs métier
│   ├── validation.py           # validation des saisies
│   ├── core/                   # MATHÉMATIQUES (numpy uniquement)
│   │   ├── states.py           # espace d'états + matrice de référence
│   │   ├── markov.py           # classe MarkovChain
│   │   └── estimation.py       # estimateur du maximum de vraisemblance
│   ├── db/                     # ACCÈS AUX DONNÉES
│   │   ├── schema.sql          # schéma, contraintes, index, triggers
│   │   ├── connection.py       # connexions + transactions (COMMIT/ROLLBACK)
│   │   └── repositories.py     # requêtes SQL paramétrées (CRUD)
│   └── services/               # LOGIQUE MÉTIER (frontières transactionnelles)
│       ├── patients.py         # patients et observations
│       ├── models.py           # modèles de Markov (référence, EMV, personnalisés)
│       ├── predictions.py      # calcul et enregistrement des prédictions
│       └── errors.py           # traduction des erreurs SQLite
├── ui/                         # FRONTEND Streamlit
│   ├── common.py, charts.py    # composants et graphiques Plotly
│   └── views/                  # une page par fichier
├── scripts/                    # init_db.py, seed_demo.py
├── tests/                      # pytest
└── docs/
    ├── THEORIE.md              # fondements mathématiques, exemple chiffré, hypothèses/limites
    └── BASE_DE_DONNEES.md      # schéma relationnel, contraintes, transactions
```

Flux : **interface** → **services** (validation, transaction) → **repositories** (SQL) → SQLite ;
les services appellent le **noyau mathématique** (`core`) pour tous les calculs de Markov.

## Documentation académique

* [docs/THEORIE.md](docs/THEORIE.md) : théorie des chaînes de Markov, construction et estimation de la
  matrice, algorithme de prédiction, **exemple entièrement calculé**, interprétation, vérifications,
  hypothèses et limites (également affiché dans la page « Théorie » de l'application).
* [docs/BASE_DE_DONNEES.md](docs/BASE_DE_DONNEES.md) : conception de la base et gestion des transactions.

## Parcours de démonstration suggéré

1. **Tableau de bord** : vue d'ensemble, patients à surveiller, loi stationnaire.
2. **Modèles de Markov** → *Matrice & graphe* puis *Propriétés* (irréductible, apériodique, π*, convergence de Pⁿ).
3. **Prédiction** : choisir un patient en état Modéré, horizon 14 → onglets *Évolution*, *Calcul détaillé*
   (π(2) calculé terme à terme), *Vérification Monte-Carlo* ; enregistrer.
4. **Observations** : ajouter une observation → la nouvelle prédiction part de ce nouvel état.
5. **Modèles** → *Estimer depuis les données* : comptages nᵢⱼ, matrice EMV, comparaison avec la référence.
6. **Intégrité** : tenter un doublon de patient, une deuxième observation le même jour, ou la suppression
   d'un modèle utilisé → refus explicite, base inchangée ; consulter le **journal d'audit**.
