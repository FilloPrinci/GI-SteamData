import pytest

from steamsearch.engines.base import QueryError
from steamsearch.engines.postgres_query import Group, Not, Parser, Term


def test_precedence():
    a, b, c = (Term("text", letter) for letter in "abc")
    assert Parser("a AND b c").parse() == Group("OR", (Group("AND", (a, b)), c))
    assert Parser("a AND NOT (b OR c)").parse() == Group("AND", (a, Not(Group("OR", (b, c)))))


@pytest.mark.parametrize("query", [
    "(zombie", "zombie)", "zombie AND", "AND", '"zombie', "color:red", "zo*bie", "tags:",
])
def test_syntax_errors(query):
    with pytest.raises(QueryError):
        Parser(query).parse()
