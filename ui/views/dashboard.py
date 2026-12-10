"""Tableau de bord : synthèse des patients, du modèle par défaut et des prédictions."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from markov_health.core.states import CRITICAL_INDEX, HEALTH_STATES
from ui import charts
from ui.common import get_services, state_label


def render() -> None:
    services = get_services()
    st.title("Tableau de bord")
    st.caption("Prédiction de l'état de santé d'un patient par chaîne de Markov — "
               "**données synthétiques, démonstration académique, aucune validité clinique.**")

    stats = services.dashboard_stats()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Patients", stats["n_patients"], border=True)
    c2.metric("Observations", stats["n_observations"], border=True)
    c3.metric("Prédictions enregistrées", stats["n_predictions"], border=True)
    c4.metric("Modèles de Markov", stats["n_models"], border=True)

    model = services.models.load()
    chain = model.chain
    pi_star = chain.stationary_distribution()
    props = chain.properties()

    left, right = st.columns(2)
    with left:
        cur = stats["current_states"]
        st.plotly_chart(charts.count_bars([r["label"] for r in cur], [r["n_patients"] for r in cur],
                                          [r["color"] for r in cur], "Patients par état actuel (dernière observation)"),
                        width="stretch")
    with right:
        st.plotly_chart(charts.distribution_bars(pi_star, "Loi stationnaire π* du modèle par défaut (long terme)",
                                                 highlight=int(pi_star.argmax())),
                        width="stretch")

    st.subheader(f"Modèle par défaut : {model.meta['name']}")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Méthode", {"reference": "Experts", "mle": "Max. vraisemblance", "custom": "Personnalisée"}[model.meta["method"]])
    m2.metric("Irréductible", "Oui" if props.irreducible else "Non")
    m3.metric("Apériodique", "Oui" if props.aperiodic else "Non")
    m4.metric("Pas de temps", f"{model.meta['time_step_days']} jour")
    left, right = st.columns([3, 2])
    with left:
        st.plotly_chart(charts.matrix_heatmap(chain.P, "Matrice de transition P (p_ij = P(X_{n+1}=j | X_n=i))",
                                              model.counts if model.counts.sum() else None),
                        width="stretch")
    with right:
        st.markdown("**Patients à surveiller** (dernier état Sévère ou Critique)")
        patients = services.patients.list()
        at_risk = [p for p in patients if p["last_state_id"] is not None and p["last_state_id"] >= CRITICAL_INDEX - 1]
        if at_risk:
            risk = chain.n_step_matrix(7)[:, CRITICAL_INDEX]
            df = pd.DataFrame([{
                "Dossier": p["record_number"], "Patient": f"{p['last_name']} {p['first_name']}",
                "État actuel": state_label(p["last_state_id"]),
                "Dernière obs.": p["last_observed_on"],
                "P(Critique à J+7)": risk[p["last_state_id"]],
            } for p in at_risk]).sort_values("P(Critique à J+7)", ascending=False)
            st.dataframe(df, hide_index=True, width="stretch",
                         column_config={"P(Critique à J+7)": st.column_config.ProgressColumn(
                             format="percent", min_value=0, max_value=1)})
        else:
            st.success("Aucun patient en état sévère ou critique.")

    st.subheader("Dernières prédictions")
    preds = services.predictions.list(limit=10)
    if preds:
        st.dataframe(pd.DataFrame([{
            "Date calcul": p["created_at"], "Patient": f"{p['record_number']} {p['last_name']} {p['first_name']}",
            "État initial": p["initial_label"], "Horizon (j)": p["horizon"],
            "État le plus probable": f"{p['most_likely_label']} ({p['most_likely_prob']:.0%})",
            "Gravité attendue": round(p["expected_severity"], 2),
            "Risque critique": p["critical_risk"], "Modèle": p["model_name"],
        } for p in preds]), hide_index=True, width="stretch",
            column_config={"Risque critique": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1)})
    else:
        st.info("Aucune prédiction enregistrée pour l'instant (page **Prédiction**).")

    with st.expander("Légende des états de santé"):
        st.dataframe(pd.DataFrame([{"Indice": s.index, "État": s.label, "Description": s.description}
                                   for s in HEALTH_STATES]), hide_index=True, width="stretch")
