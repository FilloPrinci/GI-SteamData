import pytest

from steamsearch.engines.base import QueryError
from steamsearch.engines.whoosh_engine import WhooshEngine


@pytest.fixture
def engine(tmp_path, games):
    engine = WhooshEngine(tmp_path / "whoosh")
    assert engine.build(games) == len(games)
    return engine


def ids(engine, query, ranking="bm25"):
    return [result.app_id for result in engine.search(query, ranking)]


@pytest.mark.parametrize("ranking", WhooshEngine.rankings)
def test_keyword_query_ranks_best_match_first(engine, ranking):
    assert ids(engine, "zombie", ranking) == [1, 2]


def test_stemming_unifies_word_forms(engine):
    assert set(ids(engine, "zombies")) == set(ids(engine, "zombie"))


def test_field_query(engine):
    assert set(ids(engine, "tags:horror")) == {1, 3}
    assert set(ids(engine, 'developers:"the dev co"')) == {4}


def test_field_combined_with_text(engine):
    assert ids(engine, "tags:horror AND zombie") == [1]


def test_phrase_is_stricter_than_keywords(engine):
    assert set(ids(engine, "open world")) == {4, 5}
    assert ids(engine, '"open world"') == [4]


def test_wildcard(engine):
    assert ids(engine, "ghost*") == [3]


def test_rankings_give_different_scores(engine):
    bm25, tfidf = (engine.search("zombie", r)[0].score for r in ("bm25", "tfidf"))
    assert bm25 != tfidf


def test_rebuild_replaces_old_documents(engine, games):
    engine.build(games[:1])
    assert ids(engine, "zombie") == [1]


def test_invalid_requests(engine, tmp_path):
    with pytest.raises(ValueError):
        engine.search("zombie", "pagerank")
    with pytest.raises(QueryError):
        engine.search("  ", "bm25")
    with pytest.raises(QueryError):
        engine.search("the", "bm25")
    with pytest.raises(FileNotFoundError):
        WhooshEngine(tmp_path / "missing").search("zombie", "bm25")
