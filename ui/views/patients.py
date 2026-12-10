"""Gestion des patients : CRUD complet."""
from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from markov_health.core.states import HEALTH_STATES
from ui.common import flash, get_services, patient_option_label, run_action, show_flash, state_label


def _patient_fields(prefix: str, defaults: dict | None = None) -> dict:
    d = defaults or {}
    c1, c2 = st.columns(2)
    last = c1.text_input("Nom *", value=d.get("last_name", ""), key=f"{prefix}_last", max_chars=80)
    first = c2.text_input("Prénom *", value=d.get("first_name", ""), key=f"{prefix}_first", max_chars=80)
    c3, c4, c5 = st.columns(3)
    birth = c3.date_input("Date de naissance *", value=date.fromisoformat(d["birth_date"]) if d.get("birth_date") else date(1980, 1, 1),
                          min_value=date(1900, 1, 1), max_value=date.today(), key=f"{prefix}_birth", format="DD/MM/YYYY")
    sex = c4.radio("Sexe *", ["F", "M"], index=["F", "M"].index(d.get("sex", "F")), horizontal=True, key=f"{prefix}_sex",
                   format_func=lambda s: "Femme" if s == "F" else "Homme")
    phone = c5.text_input("Téléphone", value=d.get("phone") or "", key=f"{prefix}_phone")
    notes = st.text_area("Notes", value=d.get("notes") or "", key=f"{prefix}_notes", max_chars=1000, height=80)
    return {"last_name": last, "first_name": first, "birth_date": birth, "sex": sex, "phone": phone, "notes": notes}


def render() -> None:
    services = get_services()
    st.title("Patients")
    show_flash()

    tab_list, tab_new, tab_edit = st.tabs([":material/list: Liste", ":material/person_add: Nouveau patient",
                                           ":material/edit: Modifier / supprimer"])

    # ------------------------------------------------------------------ Liste
    with tab_list:
        search = st.text_input("Rechercher (nom, prénom, n° de dossier)", placeholder="ex. Trabelsi ou PAT-00003")
        patients = services.patients.list(search or None)
        st.caption(f"{len(patients)} patient(s)")
        if patients:
            st.dataframe(pd.DataFrame([{
                "Dossier": p["record_number"], "Nom": p["last_name"], "Prénom": p["first_name"],
                "Naissance": p["birth_date"], "Sexe": p["sex"],
                "État actuel": state_label(p["last_state_id"]), "Dernière obs.": p["last_observed_on"],
                "Observations": p["n_observations"], "Prédictions": p["n_predictions"],
            } for p in patients]), hide_index=True, width="stretch")

    # ------------------------------------------------------------------ Création
    with tab_new:
        st.markdown("La création du patient et de sa **première observation** est **atomique** "
                    "(une seule transaction : tout est enregistré, ou rien).")
        with st.form("new_patient", clear_on_submit=False):
            data = _patient_fields("new")
            st.markdown("**Première observation (optionnelle)**")
            with_obs = st.checkbox("Enregistrer l'état de santé actuel", value=True)
            o1, o2 = st.columns(2)
            obs_state = o1.selectbox("État de santé", HEALTH_STATES, format_func=lambda s: f"{s.index} · {s.label} — {s.description}")
            obs_date = o2.date_input("Date d'observation", value=date.today(), max_value=date.today(), format="DD/MM/YYYY")
            submitted = st.form_submit_button("Créer le patient", type="primary")
        if submitted:
            obs = {"state_id": obs_state.index, "observed_on": obs_date} if with_obs else None
            pid = run_action(lambda: services.patients.create(data, obs))
            if pid:
                p = services.patients.get(pid)
                st.session_state["selected_patient_id"] = pid
                flash(f"Patient {p['record_number']} — {p['last_name']} {p['first_name']} créé.")
                st.rerun()

    # ------------------------------------------------------------------ Modification / suppression
    with tab_edit:
        all_patients = services.patients.list()
        if not all_patients:
            st.info("Aucun patient.")
            return
        ids = [p["id"] for p in all_patients]
        cur = st.session_state.get("selected_patient_id")
        chosen = st.selectbox("Patient à modifier", all_patients, index=ids.index(cur) if cur in ids else 0,
                              format_func=patient_option_label, key="edit_patient_select")
        st.session_state["selected_patient_id"] = chosen["id"]
        p = services.patients.get(chosen["id"])
        st.caption(f"Créé le {p['created_at']} · modifié le {p['updated_at']} (UTC)")
        with st.form(f"edit_patient_{p['id']}"):
            data = _patient_fields(f"edit{p['id']}", p)
            saved = st.form_submit_button("Enregistrer les modifications", type="primary")
        # « or True » : update() ne renvoie rien ; run_action renvoie None seulement en cas d'erreur
        if saved and run_action(lambda: services.patients.update(p["id"], data) or True):
            flash("Patient mis à jour.")
            st.rerun()

        st.divider()
        st.markdown("**Zone dangereuse**")
        st.warning(f"Supprimer ce patient supprime aussi, **en cascade et dans une seule transaction**, "
                   f"ses {chosen['n_observations']} observation(s) et {chosen['n_predictions']} prédiction(s).")
        confirm = st.text_input(f"Pour confirmer, tapez le numéro de dossier **{p['record_number']}**", key=f"confirm_{p['id']}")
        if st.button("Supprimer définitivement", type="secondary", disabled=confirm.strip() != p["record_number"]):
            ok = run_action(lambda: services.patients.delete(p["id"]) or True)
            if ok:
                st.session_state.pop("selected_patient_id", None)
                flash(f"Patient {p['record_number']} supprimé.")
                st.rerun()
