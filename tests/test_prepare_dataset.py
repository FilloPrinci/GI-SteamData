import json
import sys

import pandas as pd

from scripts import prepare_dataset as prep
from steamsearch.corpus import read_corpus

LONG = "A long english description of the game. " * 10


def row(app_id, **changes):
    base = {
        "AppID": app_id, "Name": f"Game {app_id}", "Release date": "Jan 1, 2020", "Price": 9.99,
        "About the game": LONG, "Supported languages": "['English']", "Positive": app_id,
        "Negative": 0, "Developers": "Foo, Inc.,Bar", "Publishers": "Foo, Inc.",
        "Categories": "Single-player", "Genres": "Action,Indie", "Tags": "Horror,Open World",
    }
    return base | changes


def test_split_list_keeps_commas_inside_names():
    assert prep.split_list("Foo, Inc.,Bar") == ["Foo, Inc.", "Bar"]
    assert prep.split_list("") == []


def test_clean_text_removes_markup():
    assert prep.clean_text("<b>Fast</b> &amp;  fun https://x.y/z now") == "Fast & fun now"


def test_filters():
    frame = pd.DataFrame([
        row(1),
        row(2, **{"About the game": "Too short"}),
        row(3, **{"Supported languages": "['Russian']"}),
        row(4, Tags="Nudity,Action"),
        row(5, Tags=None),
        row(6, Name="GAME 1"),  # stesso titolo del gioco 1, ma con più recensioni
        row(7, **{"About the game": "Это описание игры на русском языке. " * 10}),
    ])
    cleaned, steps = prep.clean(frame)
    assert cleaned["AppID"].tolist() == [6]
    assert steps["iniziali"] == 7


def test_sample_is_reproducible_and_keeps_popular_games():
    frame, _ = prep.clean(pd.DataFrame([row(i) for i in range(1, 101)]))
    first, second = prep.sample(frame, 20), prep.sample(frame, 20)
    assert first["AppID"].tolist() == second["AppID"].tolist()
    assert len(first) == 20
    assert set(range(91, 101)) <= set(first["AppID"])


def test_script_end_to_end(tmp_path, monkeypatch):
    source, output = tmp_path / "raw.parquet", tmp_path / "corpus.jsonl"
    pd.DataFrame([row(i) for i in range(1, 31)]).to_parquet(source)
    monkeypatch.setattr(sys, "argv", ["prep", "--input", str(source), "--output", str(output),
                                      "--size", "10"])
    prep.main()
    games = list(read_corpus(output))
    assert len(games) == 10
    assert games[0].developers == ["Foo, Inc.", "Bar"]
    stats = json.loads((tmp_path / "corpus_stats.json").read_text())
    assert stats["passi"]["campione finale"] == 10
