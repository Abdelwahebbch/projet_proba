"""Tests du moteur mathématique (résultats comparés à des formules analytiques)."""
import numpy as np
import pytest

from markov_health.core.estimation import count_transitions, estimate_transition_matrix
from markov_health.core.markov import MarkovChain, expected_severity
from markov_health.core.states import REFERENCE_MATRIX
from markov_health.exceptions import MarkovModelError

A, B = 0.3, 0.1
TWO_STATE = np.array([[1 - A, A], [B, 1 - B]])


def test_rejects_non_stochastic_matrix():
    with pytest.raises(MarkovModelError):
        MarkovChain([[0.5, 0.4], [0.2, 0.8]])          # ligne 0 somme à 0.9
    with pytest.raises(MarkovModelError):
        MarkovChain([[1.2, -0.2], [0.5, 0.5]])         # probabilité négative
    with pytest.raises(MarkovModelError):
        MarkovChain([[1.0, 0.0, 0.0]])                 # non carrée


def test_reference_matrix_is_stochastic():
    assert np.allclose(REFERENCE_MATRIX.sum(axis=1), 1.0)
    MarkovChain(REFERENCE_MATRIX)


def test_two_state_stationary_distribution_closed_form():
    # π* = (b/(a+b), a/(a+b))
    pi = MarkovChain(TWO_STATE).stationary_distribution()
    assert np.allclose(pi, [B / (A + B), A / (A + B)])


def test_two_state_n_step_closed_form():
    # p_00^(n) = b/(a+b) + a/(a+b) (1-a-b)^n
    chain = MarkovChain(TWO_STATE)
    for n in (1, 2, 5, 20):
        expected = B / (A + B) + A / (A + B) * (1 - A - B) ** n
        assert chain.n_step_matrix(n)[0, 0] == pytest.approx(expected)


def test_chapman_kolmogorov():
    chain = MarkovChain(REFERENCE_MATRIX)
    assert np.allclose(chain.n_step_matrix(7), chain.n_step_matrix(3) @ chain.n_step_matrix(4))


def test_evolve_matches_matrix_power():
    chain = MarkovChain(REFERENCE_MATRIX)
    pi0 = chain.initial_distribution(3)
    traj = chain.evolve(pi0, 15)
    for t in (0, 1, 7, 15):
        assert np.allclose(traj[t], pi0 @ np.linalg.matrix_power(REFERENCE_MATRIX, t))
    assert np.allclose(traj.sum(axis=1), 1.0)


def test_mean_first_passage_two_state():
    # Depuis l'état 1, temps d'atteinte de 0 ~ Géométrique(b) → espérance 1/b
    m = MarkovChain(TWO_STATE).mean_first_passage_times(0)
    assert m[0] == 0 and m[1] == pytest.approx(1 / B)


def test_kac_mean_recurrence():
    chain = MarkovChain(REFERENCE_MATRIX)
    pi = chain.stationary_distribution()
    m = chain.mean_first_passage_times(0)
    # Temps de retour en 0 : 1 + Σ_j p_0j m_j  doit valoir 1/π*_0 (théorème de Kac)
    assert 1 + REFERENCE_MATRIX[0] @ m == pytest.approx(1 / pi[0])


def test_properties_reference_chain():
    props = MarkovChain(REFERENCE_MATRIX).properties()
    assert props.irreducible and props.aperiodic and props.regular
    assert props.absorbing_states == []


def test_periodic_chain_detected():
    props = MarkovChain([[0, 1], [1, 0]]).properties()
    assert props.irreducible and props.period == 2 and not props.regular


def test_reducible_chain_hitting_and_passage():
    # 0 → 1 ou 2 ; 1 et 2 absorbants. Atteindre 1 depuis 0 : proba 0.5, temps moyen infini
    chain = MarkovChain([[0.0, 0.5, 0.5], [0, 1, 0], [0, 0, 1]])
    assert chain.hitting_probabilities(1)[0] == pytest.approx(0.5)
    assert np.isinf(chain.mean_first_passage_times(1)[0])
    assert not chain.properties().irreducible
    assert chain.properties().absorbing_states == [1, 2]


def test_probability_of_reaching_within():
    chain = MarkovChain(TWO_STATE)
    # Depuis 0, P(T_1 ≤ n) = 1 - (1-a)^n
    for n in (1, 3, 10):
        assert chain.probability_of_reaching_within(chain.initial_distribution(0), 1, n) == pytest.approx(1 - (1 - A) ** n)


def test_monte_carlo_agrees_with_exact():
    chain = MarkovChain(REFERENCE_MATRIX)
    pi0 = chain.initial_distribution(2)
    exact = chain.evolve(pi0, 10)
    mc = chain.monte_carlo(pi0, 10, n_runs=40_000, rng=np.random.default_rng(0))
    assert np.abs(mc - exact).max() < 0.015


def test_expected_severity():
    assert expected_severity([0, 0, 1, 0, 0]) == 2
    assert expected_severity([0.5, 0, 0, 0, 0.5]) == 2


def test_mle_counts_and_estimate():
    N = count_transitions([[0, 0, 1, 0], [1, 1]], 2)
    assert N.tolist() == [[1, 1], [1, 1]]
    est = estimate_transition_matrix(np.array([[3, 1], [0, 0]]), fallback=np.array([[1, 0], [0.4, 0.6]]))
    assert np.allclose(est.matrix, [[0.75, 0.25], [0.4, 0.6]])
    assert est.fallback_rows == [1]


def test_mle_laplace_smoothing():
    est = estimate_transition_matrix(np.array([[3, 1], [0, 0]]), smoothing=1.0)
    assert np.allclose(est.matrix, [[4 / 6, 2 / 6], [0.5, 0.5]])


def test_mle_is_consistent():
    """Sur une longue trajectoire simulée, l'EMV retrouve la matrice génératrice."""
    chain = MarkovChain(REFERENCE_MATRIX)
    path = chain.simulate(0, 200_000, np.random.default_rng(1))
    est = estimate_transition_matrix(count_transitions([path], 5))
    assert np.abs(est.matrix - REFERENCE_MATRIX).max() < 0.02
