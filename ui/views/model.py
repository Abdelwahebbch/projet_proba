"""Modèles de Markov : matrice, propriétés, estimation EMV, matrice personnalisée, gestion."""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from markov_health import config
from markov_health.core.states import HEALTHY_INDEX, N_STATES, STATE_LABELS
from ui import charts
from ui.common import flash, get_services, matrix_frame, run_action, show_flash

METHODS = {"reference": "À dire d'experts", "mle": "Maximum de vraisemblance", "custom": "Personnalisée"}


def _properties_tab(loaded) -> None:
    chain = loaded.chain
    props = chain.properties()
    pi = chain.stationary_distribution()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Irréductible", "Oui" if props.irreducible else "Non",
              help="Tous les états communiquent : depuis tout état on peut atteindre tout autre état.")
    c2.metric("Période", props.period if props.period else "—",
              help="d(i) = pgcd{n ≥ 1 : p_ii^(n) > 0}. Période 1 ⇔ apériodique.")
    c3.metric("Régulière", f"Oui (P^{props.regular_power} > 0)" if props.regular else "Non",
              help="Il existe n tel que toutes les entrées de P^n sont > 0 ⇒ convergence vers une loi stationnaire unique.")
    c4.metric("États absorbants", ", ".join(STATE_LABELS[i] for i in props.absorbing_states) or "Aucun")
    if not props.irreducible:
        st.warning("Chaîne **non irréductible** : classes communicantes "
                   + " | ".join("{" + ", ".join(STATE_LABELS[i] for i in c) + "}" for c in props.communicating_classes)
                   + ". La loi stationnaire peut ne pas être unique ; les temps d'atteinte peuvent être infinis.")

    st.markdown("#### Loi stationnaire π* (π* = π* P, Σ π*ⱼ = 1) et temps caractéristiques")
    mfpt = chain.mean_first_passage_times(HEALTHY_INDEX)
    df = pd.DataFrame({
        "État": STATE_LABELS, "π* (proportion du temps à long terme)": pi,
        "Temps moyen de retour mᵢᵢ = 1/π*ᵢ (jours)": chain.mean_recurrence_times(),
        "Temps moyen pour atteindre Sain (jours)": mfpt,
    })
    st.dataframe(df.style.format({"π* (proportion du temps à long terme)": "{:.2%}",
                                  "Temps moyen de retour mᵢᵢ = 1/π*ᵢ (jours)": "{:.2f}",
                                  "Temps moyen pour atteindre Sain (jours)": "{:.2f}"}),
                 hide_index=True, width="stretch")
    st.caption(f"Vérification π*P = π* : max |π*P − π*| = {np.abs(pi @ chain.P - pi).max():.2e}. "
               "Temps d'atteinte : solution de (I − Q) m = 1, Q = P privée de la ligne/colonne « Sain ».")

    left, right = st.columns(2)
    with left:
        horizon = 60
        tv = np.array([[0.5 * np.abs(row - pi).sum() for row in chain.n_step_matrix(n)] for n in range(horizon + 1)])
        st.plotly_chart(charts.convergence_chart(tv), width="stretch")
    with right:
        n = st.slider("Puissance n de P", 1, 100, 10, key=f"pow_{loaded.meta['id']}")
        st.plotly_chart(charts.matrix_heatmap(chain.n_step_matrix(n), f"P^{n} : toutes les lignes tendent vers π*"),
                        width="stretch")


def _estimation_tab(services) -> None:
    st.markdown("Estimation de P à partir de **toutes les transitions observées** en base "
                f"(paires d'observations d'un même patient séparées de {config.TIME_STEP_DAYS} jour).")
    st.latex(r"\hat p_{ij} = \frac{n_{ij} + \alpha}{n_i + k\,\alpha}, \qquad n_i = \sum_j n_{ij}"
             r"\qquad(\alpha = 0 : \text{maximum de vraisemblance})")
    alpha = st.slider("Lissage de Laplace α", 0.0, 5.0, 0.0, 0.5,
                      help="α > 0 ajoute α pseudo-observations à chaque case (a priori de Dirichlet) : évite les zéros.")
    est = run_action(lambda: services.models.estimation_preview(alpha))
    if est is None:
        return
    st.success(f"{est.n_transitions} transitions observées.")
    if est.fallback_rows:
        st.warning("Aucune donnée depuis : " + ", ".join(STATE_LABELS[i] for i in est.fallback_rows)
                   + " → lignes remplacées par la matrice de référence.")
    left, right = st.columns(2)
    with left:
        st.markdown("**Comptages nᵢⱼ**")
        df = pd.DataFrame(est.counts, index=[f"de {l}" for l in STATE_LABELS], columns=STATE_LABELS)
        df["nᵢ (total)"] = est.row_totals
        st.dataframe(df, width="stretch")
    with right:
        st.markdown("**Erreur type asymptotique √(p̂(1−p̂)/nᵢ)**")
        st.dataframe(matrix_frame(est.std_errors, 3), width="stretch")
    st.plotly_chart(charts.matrix_heatmap(est.matrix, "Matrice estimée P̂", est.counts), width="stretch")

    with st.form("create_mle"):
        name = st.text_input("Nom du nouveau modèle", value=f"EMV α={alpha:g} — {est.n_transitions} transitions")
        default = st.checkbox("Définir comme modèle par défaut")
        if st.form_submit_button("Enregistrer ce modèle", type="primary"):
            mid = run_action(lambda: services.models.create_from_observations(name, alpha, make_default=default))
            if mid:
                st.session_state["model_select"] = mid
                flash(f"Modèle n° {mid} créé ({N_STATES ** 2} probabilités insérées en une transaction).")
                st.rerun()


def _custom_tab(services, loaded) -> None:
    st.markdown("Saisissez une matrice (par exemple pour simuler l'effet d'un traitement). "
                "Chaque **ligne doit sommer à 1** ; la base refuse toute matrice non stochastique.")
    df = pd.DataFrame(loaded.chain.P.round(4), index=STATE_LABELS, columns=STATE_LABELS)
    edited = st.data_editor(df, width="stretch", key=f"editor_{loaded.meta['id']}",
                            column_config={c: st.column_config.NumberColumn(c, min_value=0.0, max_value=1.0,
                                                                            step=0.01, format="%.4f")
                                           for c in STATE_LABELS})
    M = edited.to_numpy(dtype=float)
    sums = M.sum(axis=1)
    ok = np.all(np.abs(sums - 1) <= config.PROBABILITY_TOLERANCE)
    st.dataframe(pd.DataFrame({"Ligne": STATE_LABELS, "Somme": sums,
                               "Valide": ["✔" if abs(s - 1) <= config.PROBABILITY_TOLERANCE else "✘ ≠ 1" for s in sums]}),
                 hide_index=True)
    c1, c2 = st.columns(2)
    if c1.button("Normaliser les lignes (diviser par la somme)", disabled=bool(ok) or np.any(sums == 0)):
        st.session_state[f"normalized_{loaded.meta['id']}"] = (M / sums[:, None]).round(6)
    norm = st.session_state.get(f"normalized_{loaded.meta['id']}")
    if norm is not None and not ok:
        st.info("Matrice normalisée proposée (copiez-la ou enregistrez-la directement) :")
        st.dataframe(matrix_frame(norm, 6), width="stretch")
    with st.form("create_custom"):
        name = st.text_input("Nom du modèle personnalisé")
        desc = st.text_input("Description / hypothèse")
        use_norm = st.checkbox("Enregistrer la version normalisée", value=norm is not None and not ok,
                               disabled=norm is None or ok)
        default = st.checkbox("Définir comme modèle par défaut")
        if st.form_submit_button("Enregistrer la matrice", type="primary"):
            matrix = norm if (use_norm and norm is not None) else M
            mid = run_action(lambda: services.models.create_custom(name, matrix, desc, make_default=default))
            if mid:
                st.session_state["model_select"] = mid
                flash(f"Modèle personnalisé n° {mid} créé.")
                st.rerun()


def _manage_tab(services, meta) -> None:
    with st.form(f"meta_{meta['id']}"):
        name = st.text_input("Nom", value=meta["name"])
        desc = st.text_area("Description", value=meta["description"] or "")
        if st.form_submit_button("Enregistrer"):
            if run_action(lambda: services.models.update_meta(meta["id"], name, desc) or True):
                flash("Modèle renommé.")
                st.rerun()
    st.caption("Les probabilités d'un modèle ne sont pas modifiables : pour changer la matrice, créez un nouveau "
               "modèle (versionnage). Un trigger SQL interdit toute modification des probabilités d'un modèle "
               "déjà utilisé par une prédiction, ce qui garantit la reproductibilité de l'historique.")
    c1, c2 = st.columns(2)
    if c1.button("Définir comme modèle par défaut", disabled=bool(meta["is_default"])):
        if run_action(lambda: services.models.set_default(meta["id"]) or True):
            flash(f"« {meta['name']} » est maintenant le modèle par défaut.")
            st.rerun()
    if c2.button("Supprimer ce modèle", disabled=bool(meta["is_default"])):
        if run_action(lambda: services.models.delete(meta["id"]) or True):
            st.session_state.pop("model_select", None)
            flash("Modèle supprimé.")
            st.rerun()
    if meta["is_default"]:
        st.caption("Le modèle par défaut ne peut pas être supprimé.")
    elif meta["n_predictions"]:
        st.caption(f"Ce modèle a servi à {meta['n_predictions']} prédiction(s) : sa suppression sera refusée "
                   "(clé étrangère ON DELETE RESTRICT).")


def render() -> None:
    services = get_services()
    st.title("Modèles de Markov")
    show_flash()
    models = services.models.list()
    st.dataframe(pd.DataFrame([{
        "N°": m["id"], "Nom": m["name"], "Méthode": METHODS[m["method"]], "Par défaut": "★" if m["is_default"] else "",
        "Transitions utilisées": m["n_transitions"], "α": m["smoothing"], "Prédictions": m["n_predictions"],
        "Créé le": m["created_at"],
    } for m in models]), hide_index=True, width="stretch")

    ids = [m["id"] for m in models]
    cur = st.session_state.get("model_select")
    meta = st.selectbox("Modèle à examiner", models, index=ids.index(cur) if cur in ids else 0,
                        format_func=lambda m: f"n° {m['id']} — {m['name']}" + ("  ★" if m["is_default"] else ""))
    st.session_state["model_select"] = meta["id"]
    loaded = services.models.load(meta["id"])
    if meta["description"]:
        st.caption(meta["description"])

    t1, t2, t3, t4, t5 = st.tabs([":material/grid_on: Matrice & graphe", ":material/insights: Propriétés",
                                  ":material/query_stats: Estimer depuis les données",
                                  ":material/tune: Matrice personnalisée", ":material/settings: Gérer"])
    with t1:
        left, right = st.columns([1, 1])
        with left:
            st.plotly_chart(charts.matrix_heatmap(loaded.chain.P, "Matrice de transition P",
                                                  loaded.counts if loaded.counts.sum() else None),
                            width="stretch")
        with right:
            thr = st.slider("Masquer les arcs de probabilité ≤", 0.0, 0.3, 0.03, 0.01)
            st.graphviz_chart(charts.transition_graph_dot(loaded.chain.P, thr), width="stretch")
        st.dataframe(matrix_frame(loaded.chain.P), width="stretch")
        st.caption("Lecture : la ligne i donne la loi de l'état du lendemain sachant l'état i aujourd'hui ; "
                   "chaque ligne somme à 1.")
    with t2:
        _properties_tab(loaded)
    with t3:
        _estimation_tab(services)
    with t4:
        _custom_tab(services, loaded)
    with t5:
        _manage_tab(services, meta)
