"""Interfaccia comune: CLI, benchmark e pagina web usano solo questa."""

from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass

from steamsearch.corpus import Game


class QueryError(ValueError):
    """La query non è valida per il motore scelto."""


@dataclass(frozen=True)
class SearchResult:
    app_id: int
    title: str
    score: float


class SearchEngine(ABC):
    """Un motore di ricerca con una o più varianti di ranking."""

    name: str
    rankings: tuple[str, ...]

    @abstractmethod
    def build(self, games: Iterable[Game]) -> int:
        """Ricrea l'indice da zero e restituisce il numero di documenti."""

    @abstractmethod
    def _search(self, query: str, ranking: str, k: int) -> list[SearchResult]:
        """Esegue la ricerca vera e propria, specifica di ogni motore."""

    def search(self, query: str, ranking: str, k: int = 10) -> list[SearchResult]:
        """Restituisce i primi k risultati, dal più al meno rilevante.

        La query è scritta nel linguaggio di interrogazione del motore.
        """
        if ranking not in self.rankings:
            raise ValueError(
                f"Ranking '{ranking}' non disponibile per {self.name}: "
                f"scegli tra {', '.join(self.rankings)}"
            )
        if k < 1:
            raise ValueError("k deve essere almeno 1")
        if not query.strip():
            raise QueryError("La query è vuota")
        return self._search(query, ranking, k)
