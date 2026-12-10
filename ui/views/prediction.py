"""Prédiction : π(n) = π(0) · P^n appliquée au patient sélectionné."""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import streamlit as st

from markov_health import config
from markov_health.core.states import CRITICAL_INDEX, HEALTH_STATES, N_STATES, STATE_LABELS
from markov_health.services import PredictionOutcome
from ui import charts
from ui.common import (distribution_frame, flash, get_services, matrix_frame, run_action, select_patient,
                       show_flash, state_badge)

STANDARD_HORIZONS = [1, 3, 7, 14, 30, 60, 90]


def _fmt(x: float) -> str:
    return f"{x:.4f}".rstrip("0").rstrip(".") if x else "0"


def _interpretation(o: PredictionOutcome) -> str:
    s0, sn = HEALTH_STATES[o.initial_state], HEALTH_STATES[o.most_likely_state]
    final = o.distributions[-1]
    better = final[:o.initial_state].sum()
    worse = final[o.initial_state + 1:].sum()
    txt = [
        f"Partant de l'état **{s0.label}** le {o.start_date:%d/%m/%Y}, l'état le plus probable dans "
        f"**{o.horizon} jour(s)** ({o.dates[-1]:%d/%m/%Y}) est **{sn.label}** avec une probabilité de "
        f"**{o.most_likely_prob:.1%}**.",
        f"Probabilité d'être dans un état **moins grave** qu'aujourd'hui : **{better:.1%}** ; "
        f"**identique** : **{final[o.initial_state]:.1%}** ; **plus grave** : **{worse:.1%}**.",
        f"Gravité attendue E[X_n] = **{o.expected_severity:.2f}** sur une échelle de 0 (Sain) à 4 (Critique).",
        f"Probabilité de passer **au moins une fois** par l'état Critique d'ici J+{o.horizon} : **{o.critical_risk:.1%}**.",
    ]
    if o.expected_recovery is not None and o.initial_state != 0:
        txt.append(f"Temps moyen avant le premier retour à l'état Sain : **{o.expected_recovery:.1f} jours**.")
    if o.convergence_step is not None:
        txt.append(f"Au-delà d'environ **{o.convergence_step} jours**, la prédiction ne dépend presque plus de "
                   f"l'état initial (distance à la loi stationnaire < 0,001) : l'horizon informatif est limité.")
    return "\n".join(f"- {t}" for t in txt)


def _detailed_calculation(o: PredictionOutcome) -> None:
    P, d = o.P, o.distributions
    i = o.initial_state
    st.markdown("#### 1. Distribution initiale π(0)")
    st.markdown(f"Le patient est observé dans l'état **{STATE_LABELS[i]}** : π(0) est le vecteur de Dirac "
                f"δ<sub>{i}</sub> (probabilité 1 sur l'état {i}, 0 ailleurs).", unsafe_allow_html=True)
    st.latex(r"\pi(0) = \big(" + ",\\ ".join(_fmt(x) for x in d[0]) + r"\big)")
    st.markdown("#### 2. Matrice de transition P (pas = 1 jour)")
    st.dataframe(matrix_frame(P), width="stretch")
    st.markdown("#### 3. Premier pas : π(1) = π(0) · P")
    st.markdown(f"Multiplier δ<sub>{i}</sub> par P revient à **extraire la ligne {i}** de P :",
                unsafe_allow_html=True)
    st.latex(r"\pi(1) = \big(" + ",\\ ".join(_fmt(x) for x in d[1]) + r"\big)")
    if o.horizon >= 2:
        st.markdown("#### 4. Deuxième pas : π(2) = π(1) · P, composante par composante")
        st.markdown("Formule des probabilités totales : "
                    r"$\pi_j(2) = \sum_{l} \pi_l(1)\, p_{lj}$")
        nz = [l for l in range(N_STATES) if d[1][l] > 0]
        for j in range(N_STATES):
            terms = " + ".join(rf"{_fmt(d[1][l])} \times {_fmt(P[l, j])}" for l in nz)
            st.latex(rf"\pi_{{\text{{{STATE_LABELS[j]}}}}}(2) = {terms} = {d[2][j]:.4f}")
        st.markdown(f"Vérification : Σ<sub>j</sub> π<sub>j</sub>(2) = {d[2].sum():.6f}", unsafe_allow_html=True)
    st.markdown(f"#### {5 if o.horizon >= 2 else 4}. Généralisation : π({o.horizon}) = π(0) · P<sup>{o.horizon}</sup>",
                unsafe_allow_html=True)
    st.markdown(f"Par récurrence (équations de Chapman–Kolmogorov), P<sup>(n)</sup> = P<sup>n</sup>. "
                f"La ligne {i} de P<sup>{o.horizon}</sup> est exactement π({o.horizon}) :", unsafe_allow_html=True)
    st.dataframe(matrix_frame(o.Pn), width="stretch")
    st.latex(rf"\pi({o.horizon}) = \big(" + ",\\ ".join(f"{x:.4f}" for x in d[-1]) + r"\big)")
    if o.horizon >= 2:
        m = o.horizon // 2
        ck = np.abs(np.linalg.matrix_power(P, m) @ np.linalg.matrix_power(P, o.horizon - m) - o.Pn).max()
        st.caption(f"Contrôle Chapman–Kolmogorov : max |P^{m}·P^{o.horizon - m} − P^{o.horizon}| = {ck:.2e}")


def _show_outcome(o: PredictionOutcome) -> None:
    services = get_services()
    final = o.distributions[-1]

    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        st.markdown("**État initial**")
        st.markdown(state_badge(o.initial_state), unsafe_allow_html=True)
        st.caption(f"le {o.start_date:%d/%m/%Y}" + (" (dernière observation)" if o.base_observation else " (choisi)"))
    with c2:
        st.markdown(f"**Plus probable à J+{o.horizon}**")
        st.markdown(state_badge(o.most_likely_state), unsafe_allow_html=True)
        st.caption(f"probabilité {o.most_likely_prob:.1%}")
    c3.metric("Gravité attendue E[Xₙ]", f"{o.expected_severity:.2f} / 4",
              delta=f"{o.expected_severity - o.initial_state:+.2f}", delta_color="inverse")
    c4.metric(f"Risque Critique ≤ J+{o.horizon}", f"{o.critical_risk:.1%}")
    c5.metric("Retour à Sain (moy.)", "0 j" if o.initial_state == 0 else
              (f"{o.expected_recovery:.1f} j" if o.expected_recovery is not None else "∞"))

    st.markdown(_interpretation(o))

    tab_evo, tab_hor, tab_calc, tab_ind, tab_mc = st.tabs([
        ":material/show_chart: Évolution", ":material/date_range: Horizons", ":material/function: Calcul détaillé",
        ":material/monitoring: Indicateurs", ":material/casino: Vérification Monte-Carlo"])

    with tab_evo:
        stacked = st.toggle("Aires empilées (la somme vaut toujours 100 %)", value=False, key="stacked")
        st.plotly_chart(charts.distribution_evolution(o.distributions, o.dates, stacked=stacked), width="stretch")
        left, right = st.columns(2)
        with left:
            st.plotly_chart(charts.distribution_bars(final, f"π({o.horizon}) — distribution au {o.dates[-1]:%d/%m/%Y}",
                                                     highlight=o.most_likely_state), width="stretch")
        with right:
            st.plotly_chart(charts.distribution_bars(o.stationary, "π* — loi stationnaire (très long terme)",
                                                     highlight=int(o.stationary.argmax())), width="stretch")
        with st.expander("Table des distributions π(n)"):
            st.dataframe(distribution_frame(o.distributions, o.dates).style.format(
                {**{l: "{:.2%}" for l in STATE_LABELS}, "Σ": "{:.6f}"}), hide_index=True, width="stretch")

    with tab_hor:
        st.markdown("Prédictions pour des horizons usuels, calculées directement par "
                    r"$\pi(n) = \pi(0)\,P^n$ (indépendamment de l'horizon choisi).")
        loaded = services.models.load(o.model["id"])
        pi0 = loaded.chain.initial_distribution(o.initial_state)
        absorb = loaded.chain.absorbing_version(CRITICAL_INDEX)
        rows = []
        for n in STANDARD_HORIZONS:
            pn = loaded.chain.distribution_at(pi0, n)
            ml = int(pn.argmax())
            rows.append({"Horizon": f"J+{n}", **{l: pn[j] for j, l in enumerate(STATE_LABELS)},
                         "Plus probable": f"{STATE_LABELS[ml]} ({pn[ml]:.0%})",
                         "E[Xₙ]": float(pn @ np.arange(N_STATES)),
                         "Risque Critique ≤ n": float(absorb.distribution_at(pi0, n)[CRITICAL_INDEX])})
        rows.append({"Horizon": "∞ (π*)", **{l: o.stationary[j] for j, l in enumerate(STATE_LABELS)},
                     "Plus probable": f"{STATE_LABELS[int(o.stationary.argmax())]} ({o.stationary.max():.0%})",
                     "E[Xₙ]": float(o.stationary @ np.arange(N_STATES)), "Risque Critique ≤ n": 1.0})
        st.dataframe(pd.DataFrame(rows).style.format({**{l: "{:.1%}" for l in STATE_LABELS},
                                                      "E[Xₙ]": "{:.2f}", "Risque Critique ≤ n": "{:.1%}"}),
                     hide_index=True, width="stretch")
        st.caption("Le risque d'atteindre l'état Critique « un jour » vaut 1 pour une chaîne irréductible "
                   "(tout état est visité presque sûrement) — seul le risque à horizon fini est informatif.")

    with tab_calc:
        _detailed_calculation(o)

    with tab_ind:
        x = list(range(o.horizon + 1))
        left, right = st.columns(2)
        left.plotly_chart(charts.single_series(x, o.severity_series, "Gravité attendue E[Xₙ] = Σ j·π_j(n)",
                                               "Gravité (0 = Sain … 4 = Critique)", y_range=[0, 4.05]),
                          width="stretch")
        right.plotly_chart(charts.single_series(x, o.critical_risk_series,
                                                "Probabilité d'avoir atteint l'état Critique avant n",
                                                "P(T_Critique ≤ n)", color="#7b2fa0", percent=True, y_range=[0, 1.02]),
                           width="stretch")
        st.caption("Le risque cumulé est calculé sur la chaîne modifiée où l'état Critique est rendu absorbant "
                   "(p̃₄₄ = 1) : [π(0)·P̃ⁿ]₄ = P(T_Critique ≤ n).")

    with tab_mc:
        st.markdown("On **simule** un grand nombre de trajectoires aléatoires X₀, X₁, … de la chaîne "
                    "(tirage de X_{t+1} selon la ligne P[X_t, ·]) et on compare les fréquences observées aux "
                    "probabilités exactes. La loi des grands nombres garantit la convergence.")
        c1, c2 = st.columns([1, 3])
        n_runs = c1.select_slider("Nombre de trajectoires", [500, 1000, 5000, 10000, 50000], value=5000)
        seed = c1.number_input("Graine aléatoire", 0, 10_000, 42)
        steps = min(o.horizon, 60)
        loaded = services.models.load(o.model["id"])
        sim = loaded.chain.monte_carlo(o.distributions[0], steps, n_runs, np.random.default_rng(int(seed)))
        err = np.abs(sim - o.distributions[:steps + 1]).max()
        c1.metric("Écart max |simulé − exact|", f"{err:.3f}")
        c1.caption(f"Ordre de grandeur attendu : 1/√N ≈ {1 / np.sqrt(n_runs):.3f}")
        c2.plotly_chart(charts.monte_carlo_comparison(o.distributions[:steps + 1], sim, n_runs), width="stretch")

    st.divider()
    if o.saved_id:
        st.success(f"Prédiction enregistrée (n° {o.saved_id}).")
    elif st.button(":material/save: Enregistrer cette prédiction dans l'historique", type="primary"):
        pid = run_action(lambda: services.predictions.save(o))
        if pid:
            flash(f"Prédiction n° {pid} enregistrée ({(o.horizon + 1) * N_STATES} probabilités en une transaction).")
            st.rerun()


def _history(patient_id: int) -> None:
    services = get_services()
    preds = services.predictions.list(patient_id)
    st.subheader(f"Historique des prédictions du patient ({len(preds)})")
    if not preds:
        st.caption("Aucune prédiction enregistrée.")
        return
    st.dataframe(pd.DataFrame([{
        "N°": p["id"], "Calculée le": p["created_at"], "Départ": p["start_date"], "État initial": p["initial_label"],
        "Horizon": f"J+{p['horizon']}", "Plus probable": f"{p['most_likely_label']} ({p['most_likely_prob']:.0%})",
        "E[Xₙ]": round(p["expected_severity"], 2), "Risque critique": p["critical_risk"], "Modèle": p["model_name"],
    } for p in preds]), hide_index=True, width="stretch",
        column_config={"Risque critique": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1)})

    by_id = {p["id"]: p for p in preds}
    c1, c2 = st.columns([3, 1])
    sel = c1.selectbox("Consulter une prédiction enregistrée", list(by_id),
                       format_func=lambda i: f"n° {i} — {by_id[i]['created_at']} — J+{by_id[i]['horizon']}")
    meta, dist = services.predictions.get_with_results(sel)
    start = date.fromisoformat(meta["start_date"])
    st.plotly_chart(charts.distribution_evolution(
        dist, [start + pd.Timedelta(days=t).to_pytimedelta() for t in range(dist.shape[0])],
        title=f"Prédiction n° {sel} relue depuis la base (modèle « {meta['model_name']} »)"),
        width="stretch")
    c2.write("")
    c2.write("")
    if c2.button("Supprimer cette prédiction", key=f"del_pred_{sel}"):
        if run_action(lambda: services.predictions.delete(sel) or True):
            flash(f"Prédiction n° {sel} supprimée.")
            st.rerun()


def render() -> None:
    services = get_services()
    st.title("Prédiction de l'état de santé")
    show_flash()
    patient = select_patient(services, "pred_patient")
    if patient is None:
        return

    latest = services.observations.latest(patient["id"])
    models = services.models.list()
    c1, c2 = st.columns([2, 1])
    model = c1.selectbox("Modèle de Markov (matrice P)", models,
                         format_func=lambda m: m["name"] + ("  ★ par défaut" if m["is_default"] else ""))
    horizon = c2.number_input("Horizon n (jours)", 1, config.MAX_HORIZON, value=14, step=1)

    options = ["last", "manual"] if latest else ["manual"]
    mode = st.radio("État initial X₀", options, horizontal=True,
                    format_func=lambda m: (f"Dernière observation : {STATE_LABELS[latest['state_id']]} "
                                           f"({latest['observed_on']})") if m == "last" else
                    "Choisir manuellement (scénario « et si ? »)")
    initial = None
    if mode == "manual":
        initial = st.select_slider("État initial", options=list(range(N_STATES)),
                                   value=latest["state_id"] if latest else 0, format_func=lambda i: STATE_LABELS[i])

    key = (patient["id"], model["id"], int(horizon), initial)
    if st.button(":material/play_arrow: Calculer la prédiction", type="primary") or \
            st.session_state.get("pred_key") == key:
        if st.session_state.get("pred_key") != key:
            outcome = run_action(lambda: services.predictions.compute(patient["id"], int(horizon), model["id"], initial))
            st.session_state["pred_key"] = key if outcome else None
            st.session_state["pred_outcome"] = outcome
        outcome = st.session_state.get("pred_outcome")
        if outcome:
            _show_outcome(outcome)
    st.divider()
    _history(patient["id"])
