"""Historique global : prédictions enregistrées et journal d'audit (triggers SQL)."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ui.common import get_services

TABLES = {"Toutes": None, "Patients": "patients", "Observations": "observations",
          "Modèles": "transition_models", "Prédictions": "predictions"}


def render() -> None:
    services = get_services()
    st.title("Historique")

    st.subheader("Toutes les prédictions enregistrées")
    preds = services.predictions.list()
    if preds:
        st.dataframe(pd.DataFrame([{
            "N°": p["id"], "Calculée le (UTC)": p["created_at"],
            "Patient": f"{p['record_number']} {p['last_name']} {p['first_name']}",
            "Départ": p["start_date"], "État initial": p["initial_label"], "Horizon": f"J+{p['horizon']}",
            "Plus probable": f"{p['most_likely_label']} ({p['most_likely_prob']:.0%})",
            "E[Xₙ]": round(p["expected_severity"], 2), "Risque critique": p["critical_risk"],
            "Retour à Sain (j)": None if p["expected_recovery"] is None else round(p["expected_recovery"], 1),
            "Modèle": p["model_name"],
        } for p in preds]), hide_index=True, width="stretch",
            column_config={"Risque critique": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1)})
    else:
        st.info("Aucune prédiction enregistrée.")

    st.subheader("Journal d'audit")
    st.caption("Alimenté automatiquement par des triggers SQL, dans la même transaction que l'opération "
               "journalisée : une opération annulée (ROLLBACK) ne laisse aucune trace dans le journal.")
    c1, c2 = st.columns([1, 1])
    table = c1.selectbox("Table", list(TABLES))
    limit = c2.select_slider("Nombre d'entrées", [50, 100, 300, 1000, 5000], value=300)
    log = services.audit_log(limit, TABLES[table])
    if log:
        st.dataframe(pd.DataFrame([{"N°": e["id"], "Date (UTC)": e["logged_at"], "Table": e["table_name"],
                                    "Action": e["action"], "Enregistrement": e["record_id"], "Détails": e["details"]}
                                   for e in log]), hide_index=True, width="stretch", height=420)
    else:
        st.caption("Journal vide.")
