"""Graphiques Plotly (interactifs : survol, zoom, légende cliquable).

Conventions : une couleur fixe par état (palette validée pour le daltonisme),
une seule échelle d'ordonnées par graphique, légende + table de données
disponibles à côté de chaque graphique.
"""
from __future__ import annotations

from datetime import date
from typing import Sequence

import numpy as np
import plotly.graph_objects as go

from markov_health.core.states import HEALTH_STATES, STATE_COLORS, STATE_LABELS

FONT = dict(family="system-ui, -apple-system, 'Segoe UI', sans-serif", size=13, color="#191919")
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
# Rampe séquentielle mono-teinte (bleu clair → bleu foncé) pour les matrices
BLUE_SCALE = [[0.0, "#f4f9ff"], [0.15, "#cce3fd"], [0.35, "#84b9f3"], [0.6, "#338ced"],
              [0.8, "#1b64be"], [1.0, "#0e3d7e"]]


def _layout(fig: go.Figure, title: str, height: int = 380, **kwargs) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=15), x=0, xanchor="left"),
        font=FONT, height=height, margin=dict(l=10, r=10, t=50, b=10),
        plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1, title=None),
        hoverlabel=dict(font=FONT, bgcolor="#ffffff"),
        **kwargs,
    )
    fig.update_xaxes(gridcolor=GRID, linecolor=AXIS, zeroline=False)
    fig.update_yaxes(gridcolor=GRID, linecolor=AXIS, zeroline=False)
    return fig


def distribution_evolution(dist: np.ndarray, x: Sequence | None = None, stacked: bool = False,
                           title: str = "Évolution des probabilités π_j(n) par état") -> go.Figure:
    """π(n) au cours du temps : une courbe (ou une aire empilée) par état."""
    x = list(range(dist.shape[0])) if x is None else list(x)
    fig = go.Figure()
    for j, s in enumerate(HEALTH_STATES):
        fig.add_trace(go.Scatter(
            x=x, y=dist[:, j], name=s.label, mode="lines" if len(x) > 40 else "lines+markers",
            line=dict(color=s.color, width=2), marker=dict(size=7, line=dict(color="#fff", width=1)),
            stackgroup="one" if stacked else None,
            hovertemplate=f"{s.label} : %{{y:.2%}}<extra></extra>",
        ))
    fig = _layout(fig, title, hovermode="x unified")
    fig.update_yaxes(title="Probabilité", tickformat=".0%", range=[0, 1.02] if stacked else None, rangemode="tozero")
    fig.update_xaxes(title="Date" if x and isinstance(x[0], date) else "Pas n (jours)")
    return fig


def distribution_bars(pi: np.ndarray, title: str, highlight: int | None = None) -> go.Figure:
    """Distribution à un instant donné (barres horizontales, valeurs affichées)."""
    labels = [f"{s.index} · {s.label}" for s in HEALTH_STATES]
    fig = go.Figure(go.Bar(
        x=pi, y=labels, orientation="h", marker=dict(color=STATE_COLORS, line=dict(color="#fff", width=2)),
        text=[f"{p:.1%}" for p in pi], textposition="outside", cliponaxis=False,
        hovertemplate="%{y} : %{x:.2%}<extra></extra>",
    ))
    fig = _layout(fig, title, height=300, showlegend=False)
    fig.update_xaxes(tickformat=".0%", range=[0, max(1e-9, float(np.max(pi))) * 1.2], title="Probabilité")
    fig.update_yaxes(autorange="reversed")
    if highlight is not None:
        fig.add_annotation(x=pi[highlight], y=labels[highlight], text="  ← plus probable", showarrow=False,
                           xanchor="left", xshift=45, font=dict(color="#666666"))
    return fig


def matrix_heatmap(P: np.ndarray, title: str, counts: np.ndarray | None = None, digits: int = 3) -> go.Figure:
    """Carte de chaleur d'une matrice de transition (ligne = état de départ)."""
    text = [[f"{P[i, j]:.{digits}f}" for j in range(P.shape[1])] for i in range(P.shape[0])]
    custom = counts if counts is not None else np.zeros_like(P)
    fig = go.Figure(go.Heatmap(
        z=P, x=[f"→ {l}" for l in STATE_LABELS], y=[f"{l} →" for l in STATE_LABELS],
        text=text, texttemplate="%{text}", colorscale=BLUE_SCALE, zmin=0, zmax=1,
        xgap=2, ygap=2, customdata=custom,
        hovertemplate=("P(X<sub>n+1</sub> = %{x} | X<sub>n</sub> = %{y}) = %{z:.4f}"
                       + ("<br>transitions observées : %{customdata}" if counts is not None else "")
                       + "<extra></extra>"),
        colorbar=dict(title="p<sub>ij</sub>", thickness=12, tickformat=".1f"),
    ))
    fig = _layout(fig, title, height=380)
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(side="top", showgrid=False)
    return fig


def state_timeline(dates: Sequence, states: Sequence[int], title: str = "Historique des états observés") -> go.Figure:
    """Trajectoire observée X_t (escalier) : axe Y ordonné par gravité."""
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=list(dates), y=list(states), mode="lines", line=dict(color="#c2c2c2", width=2, shape="hv"),
                             hoverinfo="skip", showlegend=False))
    for s in HEALTH_STATES:
        idx = [i for i, v in enumerate(states) if v == s.index]
        if idx:
            fig.add_trace(go.Scatter(
                x=[dates[i] for i in idx], y=[s.index] * len(idx), mode="markers", name=s.label,
                marker=dict(color=s.color, size=9, line=dict(color="#fff", width=1.5)),
                hovertemplate="%{x|%d/%m/%Y} : " + s.label + "<extra></extra>"))
    fig = _layout(fig, title, height=320)
    fig.update_yaxes(tickvals=list(range(len(STATE_LABELS))), ticktext=STATE_LABELS, range=[-0.5, 4.5])
    return fig


def single_series(x: Sequence, y: Sequence[float], title: str, y_title: str, color: str = "#257de0",
                  percent: bool = False, y_range: list | None = None) -> go.Figure:
    fig = go.Figure(go.Scatter(
        x=list(x), y=list(y), mode="lines", line=dict(color=color, width=2), fill="tozeroy",
        fillcolor="rgba(37,125,224,0.08)" if color == "#257de0" else "rgba(123,47,160,0.08)",
        hovertemplate="%{y:" + (".2%" if percent else ".3f") + "}<extra></extra>", showlegend=False))
    fig = _layout(fig, title, height=300, hovermode="x unified")
    fig.update_yaxes(title=y_title, tickformat=".0%" if percent else None, range=y_range)
    fig.update_xaxes(title="Pas n (jours)")
    return fig


def monte_carlo_comparison(exact: np.ndarray, simulated: np.ndarray, n_runs: int) -> go.Figure:
    """Probabilités exactes π(0)P^n (lignes) vs fréquences simulées (points)."""
    x = list(range(exact.shape[0]))
    fig = go.Figure()
    for j, s in enumerate(HEALTH_STATES):
        fig.add_trace(go.Scatter(x=x, y=exact[:, j], name=f"{s.label} (exact)", mode="lines",
                                 line=dict(color=s.color, width=2), legendgroup=s.label,
                                 hovertemplate=f"{s.label} exact : %{{y:.2%}}<extra></extra>"))
        fig.add_trace(go.Scatter(x=x, y=simulated[:, j], name=f"{s.label} (simulé)", mode="markers",
                                 marker=dict(color=s.color, size=8, symbol="circle-open", line=dict(width=2)),
                                 legendgroup=s.label, showlegend=False,
                                 hovertemplate=f"{s.label} simulé : %{{y:.2%}}<extra></extra>"))
    fig = _layout(fig, f"Calcul exact (lignes) vs simulation de Monte-Carlo, {n_runs:,} trajectoires (cercles)".replace(",", " "),
                  hovermode="x unified")
    fig.update_yaxes(tickformat=".0%", title="Probabilité", rangemode="tozero")
    fig.update_xaxes(title="Pas n (jours)")
    return fig


def convergence_chart(tv: np.ndarray) -> go.Figure:
    """Distance en variation totale d_TV(δ_i P^n, π*) pour chaque état de départ i (échelle log)."""
    x = list(range(tv.shape[0]))
    fig = go.Figure()
    for i, s in enumerate(HEALTH_STATES):
        fig.add_trace(go.Scatter(x=x, y=np.maximum(tv[:, i], 1e-12), name=f"départ {s.label}", mode="lines",
                                 line=dict(color=s.color, width=2),
                                 hovertemplate=f"départ {s.label} : %{{y:.2e}}<extra></extra>"))
    fig = _layout(fig, "Convergence vers la loi stationnaire : d_TV(π(n), π*)", hovermode="x unified")
    fig.update_yaxes(type="log", title="Distance (échelle log)", exponentformat="power")
    fig.update_xaxes(title="Pas n (jours)")
    return fig


def count_bars(labels: Sequence[str], values: Sequence[int], colors: Sequence[str], title: str,
               y_title: str = "Patients") -> go.Figure:
    fig = go.Figure(go.Bar(x=list(labels), y=list(values), marker=dict(color=list(colors), line=dict(color="#fff", width=2)),
                           text=list(values), textposition="outside", cliponaxis=False,
                           hovertemplate="%{x} : %{y}<extra></extra>"))
    fig = _layout(fig, title, height=320, showlegend=False)
    fig.update_yaxes(title=y_title, rangemode="tozero")
    return fig


def transition_graph_dot(P: np.ndarray, threshold: float = 0.0) -> str:
    """Graphe orienté de la chaîne au format DOT (arc i → j si p_ij > seuil)."""
    lines = ['digraph G {', 'rankdir=LR; bgcolor="transparent";',
             'node [shape=circle, style="filled", fontname="Segoe UI", fontcolor="white", width=1.1, fixedsize=true];',
             'edge [fontname="Segoe UI", fontsize=10, color="#9c9c9c", arrowsize=0.7];']
    for s in HEALTH_STATES:
        lines.append(f'{s.index} [label="{s.label}", fillcolor="{s.color}"];')
    for i in range(P.shape[0]):
        for j in range(P.shape[1]):
            p = P[i, j]
            if p > threshold:
                width = 0.6 + 3.5 * p
                lines.append(f'{i} -> {j} [label="{p:.2f}", penwidth={width:.2f}];')
    lines.append("}")
    return "\n".join(lines)
