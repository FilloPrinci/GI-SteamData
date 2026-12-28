"""Scarica il dataset Steam, lo pulisce e ne estrae un campione riproducibile.

Fonte: FronkonGames/steam-games-dataset su Hugging Face (licenza CC BY 4.0).
Uso:   python scripts/prepare_dataset.py [--input FILE_O_CARTELLA] [--size 10000]
"""

import argparse
import html
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from steamsearch.config import CORPUS_PATH, RAW_DIR
from steamsearch.corpus import Game, write_corpus

DATASET = "FronkonGames/steam-games-dataset"
COLUMNS = [
    "AppID", "Name", "Release date", "Price", "About the game", "Supported languages",
    "Positive", "Negative", "Developers", "Publishers", "Categories", "Genres", "Tags",
]
ADULT_LABELS = {"sexual content", "nudity", "nsfw", "hentai"}
MIN_DESCRIPTION_LENGTH = 200
SEED = 42


def download() -> Path:
    """Scarica i file Parquet del dataset (una volta sola: poi usa la copia locale)."""
    from huggingface_hub import snapshot_download

    snapshot_download(
        DATASET, repo_type="dataset", revision="refs/convert/parquet",
        allow_patterns="default/train/*.parquet", local_dir=RAW_DIR,
    )
    return RAW_DIR


def load(source: Path) -> pd.DataFrame:
    files = [source] if source.is_file() else sorted(source.rglob("*.parquet"))
    if not files:
        raise SystemExit(f"Nessun file Parquet in {source}")
    return pd.concat((pd.read_parquet(f, columns=COLUMNS) for f in files), ignore_index=True)


def clean_text(text: str) -> str:
    """Toglie HTML, link e spazi ripetuti."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    text = re.sub(r"https?://\S+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def split_list(text: str) -> list[str]:
    """Separa i valori sulle virgole senza spazio: 'Foo, Inc.,Bar' -> ['Foo, Inc.', 'Bar']."""
    return [item.strip() for item in re.split(r",(?!\s)", text) if item.strip()]


def is_adult(row: pd.Series) -> bool:
    labels = {label.lower() for label in split_list(row["Genres"]) + split_list(row["Tags"])}
    return bool(labels & ADULT_LABELS)


def is_mostly_latin(text: str) -> bool:
    """Scarta le descrizioni in cirillico, cinese ecc. (gli analyzer sono inglesi)."""
    return sum(char.isascii() for char in text) >= 0.9 * len(text)


def clean(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Applica i filtri uno alla volta e registra quanti giochi restano a ogni passo."""
    text_columns = frame.columns.difference(["AppID", "Price", "Positive", "Negative"])
    frame = frame.copy()
    frame[text_columns] = frame[text_columns].fillna("").astype(str)
    frame["Name"] = frame["Name"].map(clean_text)
    frame["About the game"] = frame["About the game"].map(clean_text)
    frame["reviews"] = frame["Positive"].fillna(0) + frame["Negative"].fillna(0)
    steps = {"iniziali": len(frame)}

    def keep(label: str, mask: pd.Series) -> None:
        nonlocal frame
        frame = frame[mask]
        steps[label] = len(frame)

    keep("con titolo, generi e tag",
         (frame["Name"] != "") & (frame["Genres"] != "") & (frame["Tags"] != ""))
    keep("con descrizione abbastanza lunga",
         frame["About the game"].str.len() >= MIN_DESCRIPTION_LENGTH)
    keep("in inglese", frame["Supported languages"].str.contains("English")
         & frame["About the game"].map(is_mostly_latin).astype(bool))
    keep("senza contenuti per adulti", ~frame.apply(is_adult, axis=1).astype(bool))
    frame = frame.sort_values(["reviews", "AppID"], ascending=[False, True])
    keep("senza duplicati", ~(frame["AppID"].duplicated()
                              | frame["Name"].str.lower().duplicated()))
    return frame, steps


def sample(frame: pd.DataFrame, size: int) -> pd.DataFrame:
    """Metà giochi più recensiti (riconoscibili) e metà casuali (coda lunga)."""
    if len(frame) <= size:
        return frame.sort_values("AppID")
    popular = frame.head(size // 2)
    others = frame.iloc[size // 2:].sample(size - size // 2, random_state=SEED)
    return pd.concat([popular, others]).sort_values("AppID")


def to_game(row: pd.Series) -> Game:
    return Game(
        app_id=int(row["AppID"]),
        title=row["Name"],
        description=row["About the game"],
        genres=split_list(row["Genres"]),
        tags=split_list(row["Tags"]),
        categories=split_list(row["Categories"]),
        developers=split_list(row["Developers"]),
        publishers=split_list(row["Publishers"]),
        release_date=row["Release date"],
        price=0.0 if pd.isna(row["Price"]) else float(row["Price"]),
        reviews=int(row["reviews"]),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", type=Path, help="Parquet già scaricato (file o cartella)")
    parser.add_argument("--size", type=int, default=10_000, help="numero di giochi del campione")
    parser.add_argument("--output", type=Path, default=CORPUS_PATH)
    args = parser.parse_args()

    frame, steps = clean(load(args.input or download()))
    chosen = sample(frame, args.size)
    steps["campione finale"] = len(chosen)
    write_corpus((to_game(row) for _, row in chosen.iterrows()), args.output)

    words = chosen["About the game"].str.split().str.len()
    stats = {"passi": steps, "seme": SEED, "parole_medie_descrizione": round(float(words.mean()), 1)}
    stats_path = args.output.with_name("corpus_stats.json")
    stats_path.write_text(json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf-8")
    for label, count in steps.items():
        print(f"{count:>8}  {label}")
    print(f"Corpus salvato in {args.output}")


if __name__ == "__main__":
    main()
