"""Lettura delle UIN dal file di testo del benchmark."""

import re
from dataclasses import dataclass
from pathlib import Path

LABELS = {"Descrizione": "description", "Caratteristica": "feature", "Query": "query"}


@dataclass(frozen=True)
class Uin:
    number: int
    description: str
    feature: str
    query: str


def read_uins(path: Path) -> list[Uin]:
    uins = []
    text = re.sub(r"^#.*\n?", "", path.read_text(encoding="utf-8"), flags=re.MULTILINE)
    for block in re.split(r"\n\s*\n", text.strip()):
        header, *lines = block.splitlines()
        values = dict(line.split(": ", 1) for line in lines)
        fields = {name: values[label].strip() for label, name in LABELS.items()}
        uins.append(Uin(int(header.removeprefix("UIN ")), **fields))
    return uins
