"""Verifica che i tre sistemi siano installati e rispondano."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from steamsearch.config import DATABASE_URL


def check_whoosh() -> str:
    import whoosh

    return whoosh.versionstring()


def check_postgres() -> str:
    import psycopg

    with psycopg.connect(DATABASE_URL, connect_timeout=5) as connection:
        matched = connection.execute(
            "SELECT to_tsvector('english', 'zombies') @@ to_tsquery('english', 'zombie')"
        ).fetchone()[0]
        if not matched:
            raise RuntimeError("la configurazione 'english' non funziona")
        return connection.execute("SHOW server_version").fetchone()[0]


def check_pylucene() -> str:
    import lucene

    lucene.initVM(vmargs=["-Djava.awt.headless=true"])
    from org.apache.lucene.search.similarities import BM25Similarity, ClassicSimilarity
    from org.apache.lucene.util import Version

    BM25Similarity(), ClassicSimilarity()
    return str(Version.LATEST)


def main() -> int:
    failures = 0
    checks = {"Whoosh": check_whoosh, "PostgreSQL": check_postgres, "PyLucene": check_pylucene}
    for name, check in checks.items():
        try:
            print(f"[OK]     {name} {check()}")
        except Exception as error:  # qui interessa segnalare qualunque problema
            failures += 1
            print(f"[ERRORE] {name}: {error}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
