"""Mini-collezione inventata: i risultati attesi si controllano a mano."""

import pytest

from steamsearch.corpus import Game


@pytest.fixture
def games() -> list[Game]:
    return [
        Game(1, "Night of Zombies", "Survive a zombie outbreak in an abandoned city.",
             genres=["Action"], tags=["Horror", "Zombies"], developers=["Red Lamp"]),
        Game(2, "Quiet Farm", "Grow crops and relax. One zombie scarecrow guards the field.",
             genres=["Simulation"], tags=["Relaxing", "Farming Sim"], developers=["Green Hill"]),
        Game(3, "Haunted Manor", "Explore a dark house full of ghosts.",
             genres=["Adventure"], tags=["Horror"], developers=["Red Lamp"]),
        Game(4, "Island Builder", "An open world survival game about crafting tools.",
             genres=["Indie"], tags=["Open World", "Crafting"], developers=["The Dev Co"]),
        Game(5, "World Atlas", "Open maps of the world and learn geography.",
             genres=["Casual"], tags=["Education"], developers=["Green Hill"]),
    ]
