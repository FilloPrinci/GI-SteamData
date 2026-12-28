import json

import pytest

from steamsearch import judge
from steamsearch.config import UIN_PATH
from steamsearch.engines.postgres_query import Parser, terms
from steamsearch.engines.whoosh_engine import WhooshEngine
from steamsearch.uin import Uin, read_uins


def test_benchmark_respects_the_assignment():
    uins = read_uins(UIN_PATH)
    assert [uin.number for uin in uins] == list(range(1, 11))
    with_fields = [u for u in uins if any(t.field != "text" for t in terms(Parser(u.query).parse()))]
    assert len(with_fields) >= 3


@pytest.fixture
def setup(tmp_path, games, monkeypatch):
    engine = WhooshEngine(tmp_path / "whoosh")
    engine.build(games)
    monkeypatch.setattr(judge, "ENGINES", ("whoosh",))
    monkeypatch.setattr(judge, "load_engine", lambda name: engine)
    monkeypatch.setattr(judge, "read_corpus", lambda path: games)
    monkeypatch.setattr(judge, "read_uins", lambda path: [Uin(1, "d", "f", "zombie"),
                                                         Uin(2, "d", "f", "tags:horror")])
    monkeypatch.setattr(judge, "JUDGMENTS_PATH", tmp_path / "judgments.csv")
    monkeypatch.setattr(judge, "AI_JUDGMENTS_PATH", tmp_path / "judgments_ai.csv")
    return tmp_path / "judgments.csv"


def test_stop_and_resume(setup, monkeypatch):
    answers = iter(["2", "boh", "0", "q"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    judge.main()
    first = judge.read_judgments(setup)
    assert {key[0] for key in first} == {1}
    assert sorted(first.values()) == [0, 2]

    answers = iter(["1", "1"])
    judge.main()
    final = judge.read_judgments(setup)
    assert first.items() <= final.items()
    assert set(final) == {(1, 1), (1, 2), (2, 1), (2, 3)}


def test_review_changes_only_new_votes(setup, monkeypatch, games):
    judge.append_judgment(setup, 1, games[0], 2)
    judge.append_judgment(setup, 1, games[1], 0)
    answers = iter(["", "1"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    judge.review([1])
    assert judge.read_judgments(setup) == {(1, 1): 2, (1, 2): 1}
    assert len(setup.read_text(encoding="utf-8").splitlines()) == 4  # intestazione e tre voti


def test_export_contains_only_missing_games(setup, games, tmp_path):
    judge.append_judgment(setup, 1, games[0], 2)
    judge.export(tmp_path / "pool.jsonl")
    rows = [json.loads(line) for line in (tmp_path / "pool.jsonl").read_text().splitlines()]
    assert {(row["uin"], row["app_id"]) for row in rows} == {(1, 2), (2, 1), (2, 3)}


def test_enter_confirms_ai_proposal(setup, games, monkeypatch):
    for game in games[:2]:
        judge.append_judgment(judge.AI_JUDGMENTS_PATH, 1, game, 1)
    answers = iter(["", "2", "q"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    judge.main()
    assert sorted(judge.read_judgments(setup).values()) == [1, 2]
