"""Interfaccia da terminale per creare gli indici e provare le query."""

import argparse
import time

from steamsearch.config import CORPUS_PATH
from steamsearch.corpus import read_corpus
from steamsearch.engines.base import SearchEngine


def load_engine(name: str) -> SearchEngine:
    """Importa solo il motore richiesto: gli altri possono non essere installati."""
    if name == "whoosh":
        from steamsearch.engines.whoosh_engine import WhooshEngine

        return WhooshEngine()
    if name == "postgres":
        from steamsearch.engines.postgres_engine import PostgresEngine

        return PostgresEngine()
    if name == "pylucene":
        from steamsearch.engines.pylucene_engine import PyLuceneEngine

        return PyLuceneEngine()
    raise ValueError(f"Motore sconosciuto: {name}")


ENGINES = ("whoosh", "postgres", "pylucene")


def main() -> None:
    parser = argparse.ArgumentParser(prog="steamsearch", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    index_cmd = commands.add_parser("index", help="crea l'indice di un motore")
    index_cmd.add_argument("engine", choices=ENGINES)

    search_cmd = commands.add_parser("search", help="esegue una query")
    search_cmd.add_argument("engine", choices=ENGINES)
    search_cmd.add_argument("query")
    search_cmd.add_argument("-r", "--ranking", help="variante di ranking (predefinita: la prima del motore)")
    search_cmd.add_argument("-k", type=int, default=10, help="numero di risultati")

    args = parser.parse_args()
    engine = load_engine(args.engine)
    try:
        if args.command == "index":
            start = time.perf_counter()
            count = engine.build(read_corpus(CORPUS_PATH))
            print(f"{count} documenti indicizzati in {time.perf_counter() - start:.1f} s")
            return
        results = engine.search(args.query, args.ranking or engine.rankings[0], args.k)
    except (ValueError, OSError) as error:
        parser.exit(1, f"Errore: {error}\n")
    for position, result in enumerate(results, start=1):
        print(f"{position:>3}. {result.score:8.3f}  {result.title}  [{result.app_id}]")
    if not results:
        print("Nessun risultato.")


if __name__ == "__main__":
    main()
