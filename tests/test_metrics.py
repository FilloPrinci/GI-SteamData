"""Valori attesi calcolati a mano."""

import pytest

from steamsearch.metrics import average_precision, ndcg, precision


def test_precision_counts_only_full_votes_and_missing_results():
    assert precision([2, 1, 2, 0], k=4) == 0.5
    assert precision([2], k=4) == 0.25
    assert precision([], k=4) == 0


def test_average_precision():
    # Pertinenti in posizione 1 e 3 su 2 possibili: (1/1 + 2/3) / 2
    assert average_precision([2, 0, 2, 1], [2, 2, 1, 0], k=4) == pytest.approx(5 / 6)
    # Un pertinente non trovato abbassa il valore: (1/1) / 2
    assert average_precision([2, 0], [2, 2], k=2) == 0.5
    assert average_precision([1, 0], [1, 0], k=2) == 0


def test_ndcg():
    assert ndcg([2, 1, 0], [0, 1, 2], k=3) == 1
    # DCG = 0 + 2/log2(3); ideale = 2
    assert ndcg([0, 2], [2, 0], k=2) == pytest.approx(0.6309, abs=1e-4)
    assert ndcg([], [2], k=2) == 0
