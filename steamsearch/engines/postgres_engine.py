"""Motore PostgreSQL: tsvector con indici GIN, varianti ts_rank e ts_rank_cd."""

from collections.abc import Iterable

import psycopg
from psycopg import sql

from steamsearch.config import DATABASE_URL, LIST_FIELDS
from steamsearch.corpus import Game
from steamsearch.engines.base import QueryError, SearchEngine, SearchResult
from steamsearch.engines.postgres_query import (
    FIELDS, Parser, match_condition, prune, score_expression, terms,
)

COLUMNS = ("app_id", "title", "description", *LIST_FIELDS)


def create_table_sql() -> str:
    """Tabella con un tsvector per campo, calcolato da PostgreSQL a ogni inserimento."""
    # La stopword 'the' tra titolo e descrizione occupa una posizione: così una
    # frase non può iniziare nel titolo e finire nella descrizione.
    vectors = {
        "text": "to_tsvector('english', title) || to_tsvector('english', 'the ' || description)",
        "title": "to_tsvector('english', title)",
        "description": "to_tsvector('english', description)",
        # 'simple' mette solo in minuscolo: niente stemming né stopword per nomi e tag.
        **{name: f"to_tsvector('simple', {name})" for name in LIST_FIELDS},
    }
    lines = ["app_id integer PRIMARY KEY"]
    lines += [f"{name} text NOT NULL" for name in COLUMNS[1:]]
    lines += [f"{name}_vector tsvector GENERATED ALWAYS AS ({expression}) STORED"
              for name, expression in vectors.items()]
    return f"CREATE TABLE games ({', '.join(lines)})"


class PostgresEngine(SearchEngine):
    name = "postgres"
    # ts_rank conta le occorrenze; ts_rank_cd premia anche i termini vicini tra loro.
    rankings = ("ts_rank", "ts_rank_cd")

    def __init__(self, url: str = DATABASE_URL, schema: str = "public"):
        self.url = url
        self.schema = schema

    def _connect(self) -> psycopg.Connection:
        try:
            connection = psycopg.connect(self.url, connect_timeout=5)
        except psycopg.OperationalError:
            raise ConnectionError(
                "PostgreSQL non risponde: avvialo con 'scripts/db.sh start'") from None
        connection.execute(
            sql.SQL("SET search_path TO {}").format(sql.Identifier(self.schema)))
        return connection

    def build(self, games: Iterable[Game]) -> int:
        count = 0
        with self._connect() as connection, connection.cursor() as cursor:
            cursor.execute("DROP TABLE IF EXISTS games")
            cursor.execute(create_table_sql())
            with cursor.copy(f"COPY games ({', '.join(COLUMNS)}) FROM STDIN") as copy:
                for game in games:
                    lists = [", ".join(getattr(game, name)) for name in LIST_FIELDS]
                    copy.write_row((game.app_id, game.title, game.description, *lists))
                    count += 1
            # GIN è l'indice invertito di PostgreSQL: da ogni parola ai documenti.
            for field in FIELDS:
                cursor.execute(f"CREATE INDEX ON games USING gin ({field}_vector)")
            cursor.execute("ANALYZE games")
        return count

    def _search(self, query: str, ranking: str, k: int) -> list[SearchResult]:
        tree = Parser(query).parse()
        with self._connect() as connection:
            tree = self._drop_stopwords(connection, tree)
            statement = sql.SQL(
                "SELECT app_id, title, {score} AS score FROM games WHERE {condition} "
                "ORDER BY score DESC, app_id LIMIT {k}"
            ).format(score=score_expression(tree, ranking), condition=match_condition(tree),
                     k=sql.Literal(k))
            try:
                rows = connection.execute(statement).fetchall()
            except psycopg.errors.UndefinedTable:
                raise FileNotFoundError(
                    "Indice PostgreSQL assente: esegui prima 'index postgres'") from None
        return [SearchResult(app_id, title, float(score)) for app_id, title, score in rows]

    @staticmethod
    def _drop_stopwords(connection: psycopg.Connection, tree):
        """Elimina i termini che PostgreSQL riduce a nulla: renderebbero falso ogni AND."""
        found = list(dict.fromkeys(terms(tree)))
        sizes = connection.execute(sql.SQL("SELECT {}").format(sql.SQL(", ").join(
            sql.SQL("numnode({})").format(term.tsquery) for term in found))).fetchone()
        useful = {term for term, size in zip(found, sizes) if size > 0}
        tree = prune(tree, useful.__contains__)
        if tree is None:
            raise QueryError("La query contiene solo stopword")
        return tree
