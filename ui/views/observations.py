"""Saisie et historique des observations (états de santé constatés)."""
from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from markov_health import config
from markov_health.core.estimation import count_transitions
from markov_health.core.states import HEALTH_STATES, N_STATES, STATE_LABELS
from ui import charts
from ui.common import flash, get_services, run_action, select_patient, show_flash, state_badge


def _obs_fields(prefix: str, d: dict | None = None) -> dict:
    d = d or {}
    c1, c2 = st.columns([2, 1])
    state = c1.selectbox("État de santé *", HEALTH_STATES, index=int(d.get("state_id", 0)), key=f"{prefix}_state",
                         format_func=lambda s: f"{s.index} · {s.label} — {s.description}")
    when = c2.date_input("Date *", value=date.fromisoformat(d["observed_on"]) if d.get("observed_on") else date.today(),
                         max_value=date.today(), key=f"{prefix}_date", format="DD/MM/YYYY")
    st.caption("Constantes vitales (facultatives, à titre informatif — l'état est attribué par le clinicien).")
    v1, v2, v3, v4 = st.columns(4)
    temp = v1.number_input("Température (°C)", 30.0, 45.0, value=d.get("temperature"), step=0.1, key=f"{prefix}_t")
    hr = v2.number_input("Fréq. cardiaque (bpm)", 20, 250, value=d.get("heart_rate"), key=f"{prefix}_hr")
    spo2 = v3.number_input("SpO2 (%)", 50, 100, value=d.get("spo2"), key=f"{prefix}_spo2")
    bp = v4.number_input("PA systolique (mmHg)", 50, 260, value=d.get("systolic_bp"), key=f"{prefix}_bp")
    notes = st.text_input("Notes", value=d.get("notes") or "", key=f"{prefix}_notes", max_chars=1000)
    return {"state_id": state.index, "observed_on": when, "temperature": temp, "heart_rate": hr,
            "spo2": spo2, "systolic_bp": bp, "notes": notes}


def render() -> None:
    services = get_services()
    st.title("Observations de santé")
    show_flash()
    patient = select_patient(services, "obs_patient")
    if patient is None:
        return

    observations = services.observations.list_by_patient(patient["id"])
    last = observations[-1] if observations else None
    st.markdown(f"**{patient['last_name']} {patient['first_name']}** · né(e) le {patient['birth_date']} · "
                f"{len(observations)} observation(s) · état actuel : "
                f"{state_badge(last['state_id'] if last else None)}", unsafe_allow_html=True)

    with st.expander(":material/add_circle: Nouvelle observation", expanded=not observations):
        with st.form(f"new_obs_{patient['id']}"):
            data = _obs_fields(f"new{patient['id']}")
            if st.form_submit_button("Enregistrer l'observation", type="primary"):
                if run_action(lambda: services.observations.add(patient["id"], data)):
                    flash("Observation enregistrée.")
                    st.rerun()

    if not observations:
        st.info("Aucune observation pour ce patient.")
        return

    dates = [date.fromisoformat(o["observed_on"]) for o in observations]
    states = [o["state_id"] for o in observations]
    st.plotly_chart(charts.state_timeline(dates, states), width="stretch")

    left, right = st.columns([3, 2])
    with left:
        st.markdown("**Historique**")
        df = pd.DataFrame([{
            "id": o["id"], "Date": o["observed_on"], "État": f"{o['state_id']} · {o['state_label']}",
            "T (°C)": o["temperature"], "FC": o["heart_rate"], "SpO2": o["spo2"], "PAS": o["systolic_bp"],
            "Notes": o["notes"],
        } for o in reversed(observations)])
        st.dataframe(df, hide_index=True, width="stretch", height=320)
    with right:
        # Transitions « en un pas » propres à ce patient : contribution à l'estimation EMV
        seqs, current = [], [states[0]]
        for prev_d, d, s in zip(dates[:-1], dates[1:], states[1:]):
            if (d - prev_d).days == config.TIME_STEP_DAYS:
                current.append(s)
            else:
                seqs.append(current)
                current = [s]
        seqs.append(current)
        N = count_transitions(seqs, N_STATES)
        st.markdown(f"**Transitions observées pour ce patient** ({int(N.sum())} au total)")
        st.dataframe(pd.DataFrame(N, index=[f"de {l}" for l in STATE_LABELS], columns=STATE_LABELS),
                     width="stretch")
        st.caption(f"n_ij = nombre de passages i → j entre deux observations séparées de "
                   f"{config.TIME_STEP_DAYS} jour. Ces comptages alimentent l'estimateur du maximum de vraisemblance.")

    st.subheader("Modifier ou supprimer une observation")
    obs_by_id = {o["id"]: o for o in observations}
    sel = st.selectbox("Observation", list(reversed(list(obs_by_id))),
                       format_func=lambda i: f"{obs_by_id[i]['observed_on']} — {obs_by_id[i]['state_label']}",
                       key=f"edit_obs_select_{patient['id']}")
    o = obs_by_id[sel]
    with st.form(f"edit_obs_{sel}"):
        data = _obs_fields(f"edit{sel}", o)
        c1, c2 = st.columns([1, 4])
        save = c1.form_submit_button("Enregistrer", type="primary")
        delete = c2.form_submit_button("Supprimer cette observation")
    if save and run_action(lambda: services.observations.update(sel, data) or True):
        flash("Observation modifiée.")
        st.rerun()
    if delete and run_action(lambda: services.observations.delete(sel) or True):
        flash("Observation supprimée.")
        st.rerun()
