import pytest

from wfnet.constraints import Above, Instruction, SameColumn, SameRow, parse_instructions
from wfnet.network import Network, Node
from wfnet.resolution import resolve


@pytest.mark.parametrize("sentence,relation", [
    ("Umieść A-2 nad Łąka.", Above(("A-2", "Łąka"))),
    ("Umieść Łąka pod A-2", Above(("A-2", "Łąka"))),
    ("Umieść Łąka i A-2 w jednej kolumnie.", SameColumn(("A-2", "Łąka"))),
    ("Umieść Łąka i A-2 w jednym wierszu", SameRow(("A-2", "Łąka"))),
])
def test_parse_polish(sentence, relation):
    original = "  " + sentence + "  "
    assert parse_instructions("\n \t\n" + original + "\n", {"A-2", "Łąka"}) == [
        Instruction(3, original, relation)
    ]


def test_ids_with_spaces_grammar_words_and_punctuation():
    ids = {"x nad y", "y.", "right column"}
    parsed = parse_instructions("Umieść x nad y i right column w jednym wierszu.\n"
                                "Umieść x nad y nad y..", ids)
    assert parsed[0].relation == SameRow(("right column", "x nad y"))
    assert parsed[1].relation == Above(("x nad y", "y."))


@pytest.mark.parametrize("sentence,message", [
    ("Umieść a nad B.", "line 3: unknown node ID 'a'"),
    ("Umieść A nad C.", "line 3: unknown node ID 'C'"),
    ("Umieść A obok B.", "example: Umieść A nad B."),
])
def test_parse_diagnostic(sentence, message):
    with pytest.raises(ValueError) as exc:
        parse_instructions("\n\n" + sentence, {"A", "B"})
    assert "line 3:" in str(exc.value) and message in str(exc.value)


@pytest.mark.parametrize("relations", [
    [Above(("a", "b")), Above(("b", "a"))],
    [Above(("a", "b")), Above(("b", "c")), Above(("c", "a"))],
    [SameRow(("a", "b")), Above(("b", "a"))],
    [SameRow(("a", "b")), SameRow(("b", "c")), Above(("a", "c"))],
    [SameRow(("a", "b")), SameColumn(("a", "b"))],
    [Above(("a", "a"))],
])
def test_user_conflict_without_graphviz(relations):
    net = Network([Node(name, "place", name) for name in "abcxy"], [])
    independent = Instruction(1, "", Above(("x", "y")))
    inputs = [Instruction(i, "", rel) for i, rel in enumerate(relations, 3)]
    with pytest.raises(ValueError, match="contradictory user requirements") as exc:
        resolve(net, [], [independent, *inputs])
    assert independent.describe() not in str(exc.value)
    assert all(i.describe() in str(exc.value) for i in inputs)
