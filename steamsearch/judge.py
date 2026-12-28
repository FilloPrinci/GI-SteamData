"""Raccolta dei giudizi di rilevanza, dati a mano da terminale.

Con il pooling si giudicano solo i giochi trovati nei primi risultati di almeno
una configurazione: controllarne 10.000 per ogni query sarebbe impossibile.
"""

import argparse
import csv
import json
import random
import textwrap
from collections.abc import Iterable
from pathlib import Path

from steamsearch.config import (
    AI_JUDGMENTS_PATH, CORPUS_PATH, JUDGMENTS_PATH, UIN_PATH,
)
from steamsearch.corpus import Game, read_corpus
from steamsearch.engines import ENGINES, load_engine
from steamsearch.engines.base import SearchEngine
from steamsearch.uin import Uin, read_uins

POOL_DEPTH = 10
Judgments = dict[tuple[int, int], int]  # (numero UIN, app_id) -> voto da 0 a 2


def read_judgments(path: Path) -> Judgments:
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as source:
        # Se un gioco compare due volte vale l'ultimo voto: è così che si corregge.
        return {(int(row["uin"]), int(row["app_id"])): int(row["relevance"])
                for row in csv.DictReader(source)}


def append_judgment(path: Path, uin: int, game: Game, relevance: int) -> None:
    """Aggiunge un voto al file, così un'interruzione non fa perdere nulla."""
    is_new = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", newline="", encoding="utf-8") as target:
        writer = csv.writer(target)
        if is_new:
            writer.writerow(["uin", "app_id", "title", "relevance"])
        writer.writerow([uin, game.app_id, game.title, relevance])


def build_pool(uin: Uin, engines: Iterable[SearchEngine], depth: int = POOL_DEPTH) -> list[int]:
    """Unisce i primi risultati di tutte le configurazioni, in ordine casuale ma fisso."""
    found = {result.app_id for engine in engines for ranking in engine.rankings
             for result in engine.search(uin.query, ranking, depth)}
    pool = sorted(found)
    random.Random(uin.number).shuffle(pool)
    return pool


def ask(game: Game, current: int | None = None) -> int | None:
    """Mostra il gioco e chiede il voto; None significa smettere.

    Se il gioco ha già un voto, Invio lo conferma.
    """
    print(f"\n{game.title}")
    print(f"  Generi:    {', '.join(game.genres)}")
    print(f"  Tag:       {', '.join(game.tags)}")
    print(f"  Categorie: {', '.join(game.categories)}")
    print(textwrap.fill(textwrap.shorten(game.description, 700, placeholder=" [...]"),
                        width=90, initial_indent="  ", subsequent_indent="  "))
    keep = "" if current is None else f", Invio = resta {current}"
    while True:
        answer = input(f"Voto (0 = no, 1 = in parte, 2 = sì{keep}, q = esci): ").strip().lower()
        if answer == "" and current is not None:
            return current
        if answer == "q":
            return None
        if answer in ("0", "1", "2"):
            return int(answer)


def review(numbers: list[int]) -> None:
    """Ripropone i voti già dati per le UIN indicate."""
    games = {game.app_id: game for game in read_corpus(CORPUS_PATH)}
    judgments = read_judgments(JUDGMENTS_PATH)
    for uin in read_uins(UIN_PATH):
        if uin.number not in numbers:
            continue
        print(f"\n{'=' * 90}\nUIN {uin.number}: {uin.description}")
        for (number, app_id), current in judgments.items():
            if number != uin.number:
                continue
            relevance = ask(games[app_id], current)
            if relevance is None:
                return
            if relevance != current:
                append_judgment(JUDGMENTS_PATH, number, games[app_id], relevance)


def find_missing(judgments: Judgments) -> list[tuple[Uin, list[int]]]:
    """Per ogni UIN, i giochi del pool che non hanno ancora un voto dato a mano."""
    engines = [load_engine(name) for name in ENGINES]
    return [(uin, [app_id for app_id in build_pool(uin, engines)
                   if (uin.number, app_id) not in judgments])
            for uin in read_uins(UIN_PATH)]


def export(path: Path) -> None:
    """Salva i giochi senza voto, senza indicare quale motore li ha trovati."""
    games = {game.app_id: game for game in read_corpus(CORPUS_PATH)}
    count = 0
    with path.open("w", encoding="utf-8") as target:
        for uin, pool in find_missing(read_judgments(JUDGMENTS_PATH)):
            for app_id in pool:
                game = games[app_id]
                target.write(json.dumps({
                    "uin": uin.number, "app_id": app_id, "title": game.title,
                    "genres": game.genres, "tags": game.tags, "categories": game.categories,
                    "description": textwrap.shorten(game.description, 700, placeholder=" [...]"),
                }, ensure_ascii=False) + "\n")
                count += 1
    print(f"{count} giochi da votare salvati in {path}")


def main() -> None:
    games = {game.app_id: game for game in read_corpus(CORPUS_PATH)}
    judgments = read_judgments(JUDGMENTS_PATH)
    proposals = read_judgments(AI_JUDGMENTS_PATH)
    todo = find_missing(judgments)
    left = sum(len(pool) for _, pool in todo)
    print(f"Voti già dati: {len(judgments)}. Da dare: {left}.")
    for uin, pool in todo:
        if not pool:
            continue
        print(f"\n{'=' * 90}\nUIN {uin.number}: {uin.description}")
        for app_id in pool:
            # Se c'è una proposta dell'AI, Invio la conferma.
            relevance = ask(games[app_id], proposals.get((uin.number, app_id)))
            if relevance is None:
                print(f"Salvato. Restano {left} voti.")
                return
            append_judgment(JUDGMENTS_PATH, uin.number, games[app_id], relevance)
            left -= 1
    print("\nTutti i voti sono stati dati.")


def review(numbers: list[int]) -> None:
    """Ripropone i voti già dati per le UIN indicate."""
    games = {game.app_id: game for game in read_corpus(CORPUS_PATH)}
    judgments = read_judgments(JUDGMENTS_PATH)
    for uin in read_uins(UIN_PATH):
        if uin.number not in numbers:
            continue
        print(f"\n{'=' * 90}\nUIN {uin.number}: {uin.description}")
        for (number, app_id), current in judgments.items():
            if number != uin.number:
                continue
            relevance = ask(games[app_id], current)
            if relevance is None:
                return
            if relevance != current:
                append_judgment(JUDGMENTS_PATH, number, games[app_id], relevance)


def main() -> None:
    games = {game.app_id: game for game in read_corpus(CORPUS_PATH)}
    engines = [load_engine(name) for name in ENGINES]
    judgments = read_judgments(JUDGMENTS_PATH)
    todo = [(uin, [app_id for app_id in build_pool(uin, engines)
                   if (uin.number, app_id) not in judgments])
            for uin in read_uins(UIN_PATH)]
    left = sum(len(pool) for _, pool in todo)
    print(f"Voti già dati: {len(judgments)}. Da dare: {left}.")
    for uin, pool in todo:
        if not pool:
            continue
        print(f"\n{'=' * 90}\nUIN {uin.number}: {uin.description}")
        for app_id in pool:
            relevance = ask(games[app_id])
            if relevance is None:
                print(f"Salvato. Restano {left} voti.")
                return
            append_judgment(JUDGMENTS_PATH, uin.number, games[app_id], relevance)
            left -= 1
    print("\nTutti i voti sono stati dati.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="steamsearch.judge")
    parser.add_argument("--review", type=int, nargs="+", metavar="UIN",
                        help="rivede i voti già dati per queste UIN")
    parser.add_argument("--export", type=Path, metavar="FILE",
                        help="salva in un file i giochi ancora senza voto")
    args = parser.parse_args()
    try:
        if args.review:
            review(args.review)
        elif args.export:
            export(args.export)
        else:
            main()
    except (OSError, ValueError) as error:
        raise SystemExit(f"Errore: {error}") from None
    except (KeyboardInterrupt, EOFError):
        print("\nInterrotto: i voti dati finora sono salvati.")
