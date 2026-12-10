"""Point d'entrée de l'interface Streamlit.

Lancement :  streamlit run app.py
"""
from __future__ import annotations

import streamlit as st

st.set_page_config(page_title="Markov Santé — Prédiction de l'état de santé", page_icon="🩺", layout="wide")

from ui.common import get_services  # noqa: E402
from ui.views import dashboard, history, model, observations, patients, prediction, theory  # noqa: E402

# Initialisation (schéma + modèle de référence) avant l'affichage de toute page
get_services()

pages = {
    "Application": [
        st.Page(dashboard.render, title="Tableau de bord", icon=":material/dashboard:", url_path="dashboard", default=True),
        st.Page(patients.render, title="Patients", icon=":material/group:", url_path="patients"),
        st.Page(observations.render, title="Observations", icon=":material/stethoscope:", url_path="observations"),
        st.Page(prediction.render, title="Prédiction", icon=":material/trending_up:", url_path="prediction"),
    ],
    "Modèle & analyse": [
        st.Page(model.render, title="Modèles de Markov", icon=":material/hub:", url_path="modeles"),
        st.Page(history.render, title="Historique & audit", icon=":material/history:", url_path="historique"),
        st.Page(theory.render, title="Théorie", icon=":material/school:", url_path="theorie"),
    ],
}

with st.sidebar:
    st.markdown("### 🩺 Markov Santé")
    st.caption("Chaîne de Markov à temps discret · 5 états · pas = 1 jour")

st.navigation(pages).run()

with st.sidebar:
    st.divider()
    st.caption("⚠️ Projet académique — données **synthétiques**. "
               "Ce n'est pas un dispositif médical validé.")
