"""Linguaggio di interrogazione per PostgreSQL.

PostgreSQL non ha una sintassi per cercare in un campo, quindi la aggiungiamo:
parole, "frasi", prefissi*, campo:valore, AND, OR, NOT e parentesi. Due termini
senza operatore sono in OR, come negli altri motori.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass

from psycopg import sql

from steamsearch.config import LIST_FIELDS
from steamsearch.engines.base import QueryError

TEXT_FIELD = "text"  # titolo e descrizione insieme: è la ricerca predefinita
STEMMED_FIELDS = (TEXT_FIELD, "title", "description")
FIELDS = STEMMED_FIELDS + LIST_FIELDS

TOKEN = re.compile(r'\s*(?:([()])|(?:(\w+):)?(?:"([^"]*)"|([^\s()":]+)))')


@dataclass(frozen=True)
class Term:
    field: str
    text: str
    prefix: bool = False

    @property
    def tsquery(self) -> sql.Composable:
        """Espressione SQL che trasforma il termine in un tsquery."""
        config = sql.Literal("english" if self.field in STEMMED_FIELDS else "simple")
        if self.prefix:
            return sql.SQL("to_tsquery({}, {})").format(config, sql.Literal(self.text + ":*"))
        return sql.SQL("phraseto_tsquery({}, {})").format(config, sql.Literal(self.text))


@dataclass(frozen=True)
class Not:
    child: "Node"


@dataclass(frozen=True)
class Group:
    operator: str  # "AND" oppure "OR"
    children: tuple["Node", ...]


Node = Term | Not | Group


def make_group(operator: str, nodes: list[Node]) -> Node:
    return nodes[0] if len(nodes) == 1 else Group(operator, tuple(nodes))


def tokenize(query: str) -> list[str | Term]:
    tokens: list[str | Term] = []
    position, end = 0, len(query.rstrip())
    while position < end:
        match = TOKEN.match(query, position)
        if not match:
            raise QueryError(f"Sintassi non valida vicino a: {query[position:].strip()}")
        position = match.end()
        bracket, field, phrase, word = match.groups()
        if bracket or (field is None and word in ("AND", "OR", "NOT")):
            tokens.append(bracket or word)
            continue
        if field is not None and field not in FIELDS:
            raise QueryError(f"Campo sconosciuto: {field}")
        field = field or TEXT_FIELD
        if phrase is not None:
            tokens.append(Term(field, phrase))
        elif re.fullmatch(r"\w+\*", word):
            tokens.append(Term(field, word[:-1], prefix=True))
        elif "*" in word:
            raise QueryError("PostgreSQL accetta '*' solo alla fine di una parola")
        else:
            tokens.append(Term(field, word))
    return tokens


class Parser:
    """Parser a discesa ricorsiva: NOT lega più di AND, AND più di OR."""

    def __init__(self, query: str):
        self.tokens = tokenize(query)
        self.position = 0

    def parse(self) -> Node:
        node = self.parse_or()
        if self.peek() is not None:
            raise QueryError("Parentesi chiusa di troppo")
        return node

    def peek(self) -> str | Term | None:
        return self.tokens[self.position] if self.position < len(self.tokens) else None

    def accept(self, token: str) -> bool:
        if self.peek() == token:
            self.position += 1
            return True
        return False

    def parse_or(self) -> Node:
        nodes = [self.parse_and()]
        while self.accept("OR") or self.peek() not in (None, ")"):
            nodes.append(self.parse_and())
        return make_group("OR", nodes)

    def parse_and(self) -> Node:
        nodes = [self.parse_not()]
        while self.accept("AND"):
            nodes.append(self.parse_not())
        return make_group("AND", nodes)

    def parse_not(self) -> Node:
        if self.accept("NOT"):
            return Not(self.parse_not())
        if self.accept("("):
            node = self.parse_or()
            if not self.accept(")"):
                raise QueryError("Manca una parentesi chiusa")
            return node
        token = self.peek()
        if not isinstance(token, Term):
            raise QueryError("Manca un termine da cercare")
        self.position += 1
        return token


def terms(node: Node) -> list[Term]:
    if isinstance(node, Term):
        return [node]
    if isinstance(node, Not):
        return terms(node.child)
    return [term for child in node.children for term in terms(child)]


def prune(node: Node, keep: Callable[[Term], bool], keep_not: bool = True) -> Node | None:
    """Toglie dall'albero i termini scartati da `keep` (e le negazioni, se richiesto)."""
    if isinstance(node, Term):
        return node if keep(node) else None
    if isinstance(node, Not):
        child = prune(node.child, keep, keep_not) if keep_not else None
        return Not(child) if child else None
    children = [c for c in (prune(c, keep, keep_not) for c in node.children) if c]
    return make_group(node.operator, children) if children else None


def match_condition(node: Node) -> sql.Composable:
    """Condizione WHERE: ogni termine è cercato nel tsvector del suo campo."""
    if isinstance(node, Term):
        return sql.SQL("{} @@ {}").format(sql.Identifier(f"{node.field}_vector"), node.tsquery)
    if isinstance(node, Not):
        return sql.SQL("NOT ({})").format(match_condition(node.child))
    separator = sql.SQL(f" {node.operator} ")
    return sql.SQL("({})").format(separator.join(match_condition(c) for c in node.children))


def rank_query(node: Node) -> sql.Composable:
    """Unisce i termini di un solo campo in un unico tsquery, usato per il punteggio."""
    if isinstance(node, Term):
        return node.tsquery
    assert isinstance(node, Group)
    separator = sql.SQL(" && " if node.operator == "AND" else " || ")
    return sql.SQL("({})").format(separator.join(rank_query(c) for c in node.children))


def score_expression(node: Node, function: str) -> sql.Composable:
    """Somma dei punteggi ottenuti in ogni campo; i termini negati non contano."""
    parts = []
    for field in dict.fromkeys(term.field for term in terms(node)):
        field_node = prune(node, lambda term: term.field == field, keep_not=False)
        if field_node:
            parts.append(sql.SQL("{}({}, {})").format(
                sql.SQL(function), sql.Identifier(f"{field}_vector"), rank_query(field_node)))
    if not parts:
        raise QueryError("Serve almeno un termine non negato")
    return sql.SQL(" + ").join(parts)
