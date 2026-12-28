"""Il documento della collezione e la sua lettura/scrittura su disco."""

import json
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Game:
    """Un gioco Steam, cioè un documento della collezione."""

    app_id: int
    title: str
    description: str
    genres: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)
    developers: list[str] = field(default_factory=list)
    publishers: list[str] = field(default_factory=list)
    release_date: str = ""
    price: float = 0.0
    reviews: int = 0


def write_corpus(games: Iterable[Game], path: Path) -> None:
    """Salva un gioco per riga, in formato JSON Lines."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as out:
        for game in games:
            out.write(json.dumps(asdict(game), ensure_ascii=False) + "\n")


def read_corpus(path: Path) -> Iterator[Game]:
    """Legge i giochi uno alla volta."""
    with path.open(encoding="utf-8") as lines:
        for line in lines:
            yield Game(**json.loads(line))
