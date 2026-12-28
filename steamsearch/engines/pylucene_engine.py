"""Motore PyLucene: indice su file, varianti BM25 e TF-IDF."""

import shutil
from collections.abc import Iterable
from pathlib import Path

import lucene

from steamsearch.config import DEFAULT_FIELDS, INDEX_DIR, LIST_FIELDS
from steamsearch.corpus import Game
from steamsearch.engines.base import QueryError, SearchEngine, SearchResult

# La macchina virtuale Java si avvia una volta sola e prima di importare le classi.
if lucene.getVMEnv() is None:
    logging_config = Path(__file__).with_name("java_logging.properties")
    lucene.initVM(vmargs=[
        "-Djava.awt.headless=true",
        "--enable-native-access=ALL-UNNAMED",  # evita un avviso delle versioni recenti di Java
        f"-Djava.util.logging.config.file={logging_config}",
    ])

from java.nio.file import Paths  # noqa: E402
from java.util import HashMap  # noqa: E402
from org.apache.lucene.analysis.en import EnglishAnalyzer  # noqa: E402
from org.apache.lucene.analysis.miscellaneous import PerFieldAnalyzerWrapper  # noqa: E402
from org.apache.lucene.analysis.standard import StandardAnalyzer  # noqa: E402
from org.apache.lucene.document import Document, Field, StringField, TextField  # noqa: E402
from org.apache.lucene.index import (  # noqa: E402
    DirectoryReader, IndexWriter, IndexWriterConfig,
)
from org.apache.lucene.queryparser.classic import (  # noqa: E402
    MultiFieldQueryParser, QueryParser,
)
from org.apache.lucene.search import IndexSearcher  # noqa: E402
from org.apache.lucene.search.similarities import (  # noqa: E402
    BM25Similarity, ClassicSimilarity,
)
from org.apache.lucene.store import FSDirectory  # noqa: E402


def build_analyzer() -> PerFieldAnalyzerWrapper:
    """Titolo e descrizione con stemming e stopword; nomi e tag solo in minuscolo."""
    by_field = HashMap()
    for name in DEFAULT_FIELDS:
        by_field.put(name, EnglishAnalyzer())
    return PerFieldAnalyzerWrapper(StandardAnalyzer(), by_field)


class PyLuceneEngine(SearchEngine):
    name = "pylucene"
    # ClassicSimilarity è il TF-IDF di Lucene, con normalizzazione sulla lunghezza.
    _models = {"bm25": BM25Similarity, "tfidf": ClassicSimilarity}
    rankings = tuple(_models)

    def __init__(self, index_dir: Path = INDEX_DIR / "pylucene"):
        self.index_dir = index_dir

    def build(self, games: Iterable[Game]) -> int:
        lucene.getVMEnv().attachCurrentThread()
        shutil.rmtree(self.index_dir, ignore_errors=True)
        self.index_dir.mkdir(parents=True)
        directory = FSDirectory.open(Paths.get(str(self.index_dir)))
        writer = IndexWriter(directory, IndexWriterConfig(build_analyzer()))
        count = 0
        try:
            for game in games:
                writer.addDocument(self._to_document(game))
                count += 1
            writer.commit()
        finally:
            writer.close()
            directory.close()
        return count

    @staticmethod
    def _to_document(game: Game) -> Document:
        document = Document()
        document.add(StringField("app_id", str(game.app_id), Field.Store.YES))
        document.add(TextField("title", game.title, Field.Store.YES))
        document.add(TextField("description", game.description, Field.Store.NO))
        for name in LIST_FIELDS:
            document.add(TextField(name, ", ".join(getattr(game, name)), Field.Store.NO))
        return document

    @staticmethod
    def _parse(query: str):
        # Senza operatori il parser mette i termini in OR.
        parser = MultiFieldQueryParser(list(DEFAULT_FIELDS), build_analyzer())
        try:
            # In MultiFieldQueryParser 'parse' è anche statico e JCC sceglie quello:
            # chiamandolo dalla classe madre si ottiene il metodo normale.
            parsed = QueryParser.parse(parser, query)
        except lucene.JavaError as error:
            message = error.getJavaException().getMessage()
            raise QueryError(f"Sintassi non valida: {message}") from None
        if not parsed.toString():
            raise QueryError("La query contiene solo stopword")
        return parsed

    def _search(self, query: str, ranking: str, k: int) -> list[SearchResult]:
        # Serve quando la ricerca parte da un thread diverso, come nella pagina web.
        lucene.getVMEnv().attachCurrentThread()
        if not self.index_dir.exists():
            raise FileNotFoundError("Indice PyLucene assente: esegui prima 'index pylucene'")
        parsed = self._parse(query)
        directory = FSDirectory.open(Paths.get(str(self.index_dir)))
        reader = DirectoryReader.open(directory)
        try:
            searcher = IndexSearcher(reader)
            searcher.setSimilarity(self._models[ranking]())
            stored = searcher.storedFields()
            results = []
            for hit in searcher.search(parsed, k).scoreDocs:
                document = stored.document(hit.doc)
                results.append(SearchResult(
                    int(document.get("app_id")), document.get("title"), float(hit.score)))
            return results
        finally:
            reader.close()
            directory.close()
