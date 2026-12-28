"""Elenco dei motori disponibili."""

from steamsearch.engines.base import SearchEngine

ENGINES = ("whoosh", "postgres", "pylucene")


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
