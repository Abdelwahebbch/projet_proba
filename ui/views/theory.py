"""Fondements théoriques : rendu de docs/THEORIE.md + exemple calculé en direct."""
from __future__ import annotations

import numpy as np
import streamlit as st

from markov_health import config
from markov_health.core.states import N_STATES, STATE_LABELS
from ui import charts
from ui.common import get_services, matrix_frame


def render() -> None:
    st.title("Fondements théoriques")
    services = get_services()

    with st.expander(":material/calculate: Exemple interactif avec le modèle par défaut", expanded=True):
        loaded = services.models.load()
        chain = loaded.chain
        c1, c2 = st.columns(2)
        i = c1.select_slider("État initial i", list(range(N_STATES)), value=2, format_func=lambda k: STATE_LABELS[k])
        n = c2.slider("Nombre de pas n", 1, 60, 7)
        pi0 = chain.initial_distribution(i)
        st.latex(r"\pi(%d) = \pi(0)\,P^{%d} = \delta_{%d}\,P^{%d} = \text{ligne } %d \text{ de } P^{%d}" % (n, n, i, n, i, n))
        st.dataframe(matrix_frame(chain.n_step_matrix(n)), width="stretch")
        dist = chain.evolve(pi0, n)
        st.plotly_chart(charts.distribution_evolution(dist), width="stretch")
        pi = chain.stationary_distribution()
        st.latex(r"\pi^* = (" + ",\\ ".join(f"{x:.4f}" for x in pi) + r"), \quad \|\pi^* P - \pi^*\|_\infty = "
                 + f"{np.abs(pi @ chain.P - pi).max():.1e}")

    path = config.THEORY_DOC_PATH
    if path.exists():
        st.markdown(path.read_text(encoding="utf-8"))
    else:
        st.error(f"Document introuvable : {path}")
