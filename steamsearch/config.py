"""Impostazioni condivise da tutti i motori."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
CORPUS_PATH = ROOT / "data" / "processed" / "corpus.jsonl"
INDEX_DIR = ROOT / "data" / "indexes"
DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://steamsearch:steamsearch@127.0.0.1:5433/steamsearch"
)

# Campi cercati quando la query non ne specifica uno.
DEFAULT_FIELDS = ("title", "description")
# Campi con valori multipli, interrogabili con la sintassi campo:valore.
LIST_FIELDS = ("genres", "tags", "categories", "developers", "publishers")
