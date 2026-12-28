"""Gli stessi controlli per tutti i motori: devono interpretare le query allo stesso modo."""

import psycopg
import pytest

from steamsearch.config import DATABASE_URL
from steamsearch.engines.base import QueryError
from steamsearch.engines.postgres_engine import PostgresEngine
from steamsearch.engines.whoosh_engine import WhooshEngine

TEST_SCHEMA = "steamsearch_test"  # separato, per non toccare i dati veri


@pytest.fixture
def test_schema():
    try:
        connection = psycopg.connect(DATABASE_URL, autocommit=True, connect_timeout=3)
    except psycopg.OperationalError:
        pytest.skip("PostgreSQL non attivo: avvialo con scripts/db.sh start")
    with connection:
        connection.execute(f"DROP SCHEMA IF EXISTS {TEST_SCHEMA} CASCADE")
        connection.execute(f"CREATE SCHEMA {TEST_SCHEMA}")
        yield TEST_SCHEMA
        connection.execute(f"DROP SCHEMA {TEST_SCHEMA} CASCADE")


@pytest.fixture(params=["whoosh", "postgres", "pylucene"])
def empty_engine(request, tmp_path):
    if request.param == "whoosh":
        return WhooshEngine(tmp_path / "whoosh")
    if request.param == "pylucene":
        pytest.importorskip("lucene", reason="PyLucene non installato: esegui ./setup.sh")
        from steamsearch.engines.pylucene_engine import PyLuceneEngine

        return PyLuceneEngine(tmp_path / "pylucene")
    return PostgresEngine(schema=request.getfixturevalue("test_schema"))


@pytest.fixture
def engine(empty_engine, games):
    assert empty_engine.build(games) == len(games)
    return empty_engine


def ids(engine, query, ranking=None):
    return [r.app_id for r in engine.search(query, ranking or engine.rankings[0])]


def test_keyword_query_ranks_best_match_first(engine):
    for ranking in engine.rankings:
        assert ids(engine, "zombie", ranking) == [1, 2]


@pytest.mark.parametrize("query, expected", [
    ("zombies", {1, 2}),                    # stemming
    ("ZOMBIE", {1, 2}),                     # maiuscole
    ("tags:horror", {1, 3}),                # campo
    ("tags:zombie", set()),                 # nei tag niente stemming
    ('developers:"the dev co"', {4}),       # nei nomi niente stopword
    ("title:zombies", {1}),
    ("tags:horror AND zombie", {1}),        # campo e testo libero
    ("tags:horror AND NOT zombie", {3}),
    ("(ghosts OR crops) AND dark", {3}),
    ("open world", {4, 5}),                 # termini in OR
    ("open AND world", {4, 5}),
    ('"open world"', {4}),                  # frase esatta
    ("the AND zombie", {1, 2}),             # stopword ignorata
    ("ghost*", {3}),                        # prefisso
    ("unicorn", set()),
])
def test_query_language(engine, query, expected):
    assert set(ids(engine, query)) == expected


def test_phrase_does_not_cross_fields(engine):
    # "Atlas" chiude il titolo del gioco 5 e "Open" apre la sua descrizione.
    assert ids(engine, '"atlas open"') == []


def test_rankings_give_different_scores(engine):
    first, second = (engine.search("open AND world", r) for r in engine.rankings)
    assert [r.score for r in first] != [r.score for r in second]


def test_k_limits_results(engine):
    assert len(engine.search("zombie", engine.rankings[0], k=1)) == 1


def test_rebuild_replaces_old_documents(engine, games):
    engine.build(games[:1])
    assert ids(engine, "zombie") == [1]


def test_invalid_requests(engine):
    with pytest.raises(ValueError):
        engine.search("zombie", "pagerank")
    for query in ("  ", "the"):
        with pytest.raises(QueryError):
            ids(engine, query)


def test_missing_index(empty_engine):
    with pytest.raises(FileNotFoundError):
        ids(empty_engine, "zombie")
