import pytest

from wfnet.network import Network, Node, parse_dot, validate


def test_dot_defaults_subgraphs_and_repeated_labels():
    net = parse_dot("""
        digraph { node [shape=circle]; start; finish [label="F"];
          subgraph cluster_work { node [shape=square, label="A"]; one; two; }
          start -> one -> finish; start -> two -> finish;
        }
    """)
    assert set(net.nodes) == {
        Node("start", "place", "start"), Node("finish", "place", "F"),
        Node("one", "transition", "A"), Node("two", "transition", "A"),
    }
    assert set(net.arcs) == {("start", "one"), ("one", "finish"), ("start", "two"), ("two", "finish")}
    assert validate(net) == ("start", "finish")


@pytest.mark.parametrize("source,expected", [
    ("graph { p [shape=circle] }", "directed"),
    ("digraph { t [shape=triangle] }", "unsupported shape"),
    ("digraph {", "syntax error"),
])
def test_invalid_dot(source, expected):
    with pytest.raises(ValueError, match=expected):
        validate(parse_dot(source))


@pytest.mark.parametrize("arcs,expected", [
    ([("p", "q")], "connect a place and a transition"),
    ([("p", "t"), ("t", "q"), ("r", "t")], "one source"),
    ([("p", "t"), ("t", "q"), ("t", "r")], "one sink"),
    ([("t", "p")], "one source, a place"),
    ([("p", "t")], "one sink, a place"),
    ([("p", "t"), ("t", "q"), ("r", "u"), ("u", "r"), ("u", "q")], "unreachable from source: r, u"),
    ([("p", "t"), ("t", "q"), ("r", "u"), ("u", "r"), ("p", "u")], "cannot reach sink: r, u"),
])
def test_structural_validation(arcs, expected):
    ids = sorted({name for arc in arcs for name in arc})
    nodes = [Node(i, "transition" if i in {"t", "u"} else "place", i) for i in ids]
    with pytest.raises(ValueError, match=expected):
        validate(Network(nodes, arcs))
