"""Éléments partagés de l'interface : accès aux services, badges, gestion d'erreurs."""
from __future__ import annotations

from typing import Any, Callable

import numpy as np
import pandas as pd
import streamlit as st

from markov_health.core.states import HEALTH_STATES, STATE_LABELS
from markov_health.exceptions import AppError, ValidationError
from markov_health.services import Services, build_services


@st.cache_resource(show_spinner=False)
def get_services() -> Services:
    """Instance unique des services (le schéma est créé / vérifié au premier appel)."""
    return build_services()


def state_badge(index: int | None) -> str:
    """Badge HTML coloré + libellé (la couleur n'est jamais seule porteuse du sens)."""
    if index is None:
        return "<span style='color:#666'>—</span>"
    s = HEALTH_STATES[int(index)]
    return (f"<span style='display:inline-flex;align-items:center;gap:.4em;padding:.15em .6em;"
            f"border-radius:999px;border:1px solid {s.color};font-weight:600'>"
            f"<span style='width:.7em;height:.7em;border-radius:50%;background:{s.color}'></span>"
            f"{s.index} · {s.label}</span>")


def state_label(index: int | None) -> str:
    return "—" if index is None or pd.isna(index) else f"{int(index)} · {STATE_LABELS[int(index)]}"


def run_action(action: Callable[[], Any], success: str | None = None) -> Any:
    """Exécute une action métier et affiche proprement les erreurs attendues.

    Retourne le résultat de l'action, ou None si une erreur a été affichée.
    """
    try:
        result = action()
    except ValidationError as exc:
        st.error("**Données invalides :**\n" + "\n".join(f"- {e}" for e in exc.errors))
        return None
    except AppError as exc:
        st.error(f"**Opération refusée :** {exc}")
        return None
    if success:
        st.toast(success, icon=":material/check_circle:")
    return result


def flash(message: str) -> None:
    """Message à afficher après un st.rerun()."""
    st.session_state["_flash"] = message


def show_flash() -> None:
    msg = st.session_state.pop("_flash", None)
    if msg:
        st.success(msg)


def matrix_frame(P: np.ndarray, digits: int = 4) -> pd.DataFrame:
    return pd.DataFrame(np.round(P, digits), index=[f"de {l}" for l in STATE_LABELS],
                        columns=[f"vers {l}" for l in STATE_LABELS])


def distribution_frame(dist: np.ndarray, dates=None) -> pd.DataFrame:
    df = pd.DataFrame(dist, columns=STATE_LABELS)
    df.insert(0, "Pas n", range(len(df)))
    if dates is not None:
        df.insert(1, "Date", [d.isoformat() for d in dates])
    df["Σ"] = dist.sum(axis=1)
    return df


def patient_option_label(p: dict) -> str:
    return f"{p['record_number']} — {p['last_name']} {p['first_name']}"


def select_patient(services: Services, key: str, help_text: str | None = None) -> dict | None:
    """Sélecteur de patient partagé (mémorise le dernier patient choisi entre les pages)."""
    patients = services.patients.list()
    if not patients:
        st.info("Aucun patient enregistré. Créez-en un dans la page **Patients** "
                "ou lancez `python -m scripts.seed_demo` pour générer des données de démonstration.")
        return None
    ids = [p["id"] for p in patients]
    current = st.session_state.get("selected_patient_id")
    index = ids.index(current) if current in ids else 0
    chosen = st.selectbox("Patient", patients, index=index, key=key,
                          format_func=patient_option_label, help=help_text)
    st.session_state["selected_patient_id"] = chosen["id"]
    return chosen
