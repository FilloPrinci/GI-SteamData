"""Misure di efficacia calcolate sui primi k risultati.

I voti vanno da 0 a 2. Precision e Average Precision hanno bisogno di un sì o un
no, quindi contano come pertinenti solo i 2; NDCG usa anche i voti intermedi.
"""

from collections.abc import Collection, Sequence
from math import log2

RELEVANT = 2


def precision(votes: Sequence[int], k: int) -> float:
    """Quota di risultati pertinenti; i posti vuoti contano come errori."""
    return sum(vote >= RELEVANT for vote in votes[:k]) / k


def average_precision(votes: Sequence[int], all_votes: Collection[int], k: int) -> float:
    """Media della Precision nei punti in cui compare un gioco pertinente.

    Premia chi mette in alto i giochi giusti. Si divide per quanti giochi pertinenti
    si potevano trovare al massimo nei primi k posti.
    """
    possible = min(k, sum(vote >= RELEVANT for vote in all_votes))
    if not possible:
        return 0.0
    hits, total = 0, 0.0
    for position, vote in enumerate(votes[:k], start=1):
        if vote >= RELEVANT:
            hits += 1
            total += hits / position
    return total / possible


def dcg(votes: Sequence[int]) -> float:
    """Somma dei voti, ridotti man mano che si scende nella classifica."""
    return sum(vote / log2(position + 1) for position, vote in enumerate(votes, start=1))


def ndcg(votes: Sequence[int], all_votes: Collection[int], k: int) -> float:
    """DCG diviso per quello della classifica ideale: 1 è il massimo."""
    ideal = dcg(sorted(all_votes, reverse=True)[:k])
    return dcg(votes[:k]) / ideal if ideal else 0.0
