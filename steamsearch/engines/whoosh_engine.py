"""Motore Whoosh: indice su file, varianti BM25F e TF-IDF."""

import shutil
from collections.abc import Iterable
from pathlib import Path

from whoosh import index, scoring
from whoosh.analysis import StandardAnalyzer, StemmingAnalyzer
from whoosh.fields import ID, TEXT, Schema
from whoosh.qparser import MultifieldParser, OrGroup
from whoosh.query import NullQuery

from steamsearch.config import DEFAULT_FIELDS, INDEX_DIR, LIST_FIELDS
from steamsearch.corpus import Game
from steamsearch.engines.base import QueryError, SearchEngine, SearchResult


def build_schema() -> Schema:
    """Titolo e descrizione con stemming; nomi e tag solo in minuscolo."""
    # Lo stemming unisce "zombies" e "zombie"; le stopword inglesi sono scartate.
    prose = StemmingAnalyzer()
    # Per nomi propri e tag stemming e stopword farebbero perdere precisione.
    names = StandardAnalyzer(stoplist=None, minsize=1)
    return Schema(
        app_id=ID(stored=True, unique=True),
        title=TEXT(analyzer=prose, stored=True),
        description=TEXT(analyzer=prose),
        **{name: TEXT(analyzer=names) for name in LIST_FIELDS},
    )


class WhooshEngine(SearchEngine):
    name = "whoosh"
    _models = {"bm25": scoring.BM25F, "tfidf": scoring.TF_IDF}
    rankings = tuple(_models)

    def __init__(self, index_dir: Path = INDEX_DIR / "whoosh"):
        self.index_dir = index_dir
        self._index = None

    def build(self, games: Iterable[Game]) -> int:
        self._index = None
        shutil.rmtree(self.index_dir, ignore_errors=True)
        self.index_dir.mkdir(parents=True)
        ix = index.create_in(self.index_dir, build_schema())
        writer = ix.writer(limitmb=256)
        count = 0
        for game in games:
            writer.add_document(
                app_id=str(game.app_id),
                title=game.title,
                description=game.description,
                **{name: ", ".join(getattr(game, name)) for name in LIST_FIELDS},
            )
            count += 1
        writer.commit(optimize=True)
        return count

    def _open(self) -> index.Index:
        if self._index is None:
            if not index.exists_in(self.index_dir):
                raise FileNotFoundError("Indice Whoosh assente: esegui prima 'index whoosh'")
            self._index = index.open_dir(self.index_dir)
        return self._index

    def _search(self, query: str, ranking: str, k: int) -> list[SearchResult]:
        ix = self._open()
        # OrGroup: basta un termine per trovare un documento, poi decide il ranking.
        parser = MultifieldParser(list(DEFAULT_FIELDS), ix.schema, group=OrGroup)
        parsed = parser.parse(query)
        if parsed == NullQuery:
            raise QueryError("La query contiene solo stopword")
        with ix.searcher(weighting=self._models[ranking]()) as searcher:
            hits = searcher.search(parsed, limit=k)
            return [
                SearchResult(int(hit["app_id"]), hit["title"], float(hit.score))
                for hit in hits
            ]
