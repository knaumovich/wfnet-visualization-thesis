import pytest

from wfnet.network import Network, Node
from wfnet.templates import Diamond, Match, SameColumn, SameRow, detect_diamonds, detect_short_cycles, detect_templates


def test_place_with_two_incoming_transitions():
    net = Network([
        Node("archive", "place", "done"),
        Node("accept", "transition", "check"), Node("review", "transition", "check"),
    ], [("review", "archive"), ("accept", "archive")])
    assert detect_templates(net) == [
        Match(4, "archive", SameColumn(("accept", "review"))),
    ]


def chain(nodes):
    return Network(nodes, [(a.id, b.id) for a, b in zip(nodes, nodes[1:])])


@pytest.mark.parametrize("kinds,number", [
    (("place", "transition", "place", "transition", "place"), 1),
    (("transition", "place", "transition", "place"), 2),
])
def test_maximal_chain(kinds, number):
    nodes = [Node(f"id_{i}", kind, "label") for i, kind in enumerate(kinds)]
    net = chain(nodes)
    assert detect_templates(net) == [Match(number, None, SameRow(tuple(n.id for n in nodes)))]


@pytest.mark.parametrize("kind,split,number", [
    ("place", True, 3), ("place", False, 4),
    ("transition", True, 5), ("transition", False, 6),
])
def test_three_siblings_are_one_match(kind, split, number):
    neighbors = ("blue", "green", "red")
    other = "transition" if kind == "place" else "place"
    nodes = [Node("hub", kind, "hub")] + [Node(n, other, "same") for n in neighbors]
    arcs = [("hub", n) if split else (n, "hub") for n in reversed(neighbors)]
    assert detect_templates(Network(nodes, arcs)) == [Match(number, "hub", SameColumn(neighbors))]


def test_one_distinct_neighbor_is_insufficient():
    nodes = [Node("a", "place", "a"), Node("b", "transition", "b")]
    assert detect_templates(Network(nodes, [("a", "b"), ("a", "b")])) == []


def test_split_and_join_cut_only_the_branch_facing_edges():
    # Each branch has an interior of three. The upstream chain can end at the
    # split and the downstream chain can start at the join.
    paths = [
        ("open", "prepare", "split"), ("split", "upper", "work-u", "finish-u", "join"),
        ("split", "lower", "work-l", "finish-l", "join"), ("join", "close", "done"),
    ]
    places = {"open", "split", "work-u", "work-l", "join", "done"}
    nodes = [Node(n, "place" if n in places else "transition", n)
             for n in sorted({n for path in paths for n in path})]
    arcs = [arc for path in paths for arc in zip(path, path[1:])]
    rows = [m.relation.nodes for m in detect_templates(Network(nodes, arcs))
            if isinstance(m.relation, SameRow)]
    assert set(rows) == {paths[0], paths[1][1:-1], paths[2][1:-1], paths[3]}


def test_renamed_place_diamond():
    nodes = [
        Node("start", "place", "S"), Node("west", "transition", "action"),
        Node("east", "transition", "action"), Node("finish", "place", "F"),
    ]
    arcs = [("start", "west"), ("west", "finish"), ("start", "east"), ("east", "finish")]
    assert detect_diamonds(Network(nodes, arcs)) == [
        Diamond(7, "start", ("east", "west"), "finish"),
    ]


def test_transition_diamond_allows_context_at_both_ends():
    places = ("before", "red", "blue", "after")
    nodes = [Node(n, "place", n) for n in places]
    nodes += [Node(n, "transition", n) for n in ("fork", "merge")]
    arcs = [("before", "fork"), ("fork", "red"), ("fork", "blue"),
            ("red", "merge"), ("blue", "merge"), ("merge", "after")]
    expected = [Diamond(8, "fork", ("blue", "red"), "merge")]
    assert detect_diamonds(Network(nodes, arcs)) == expected
    assert detect_diamonds(Network(nodes[::-1], arcs[::-1])) == expected


@pytest.mark.parametrize("removed,added", [
    ([], [("fork", "third")]),                         # three split outputs
    ([], [("other", "upper")]),                        # extra branch predecessor
    ([], [("lower", "other")]),                        # extra branch successor
    ([("lower", "merge")], [("lower", "other")]),       # different joins
    ([], [("third", "merge")]),                        # extra join predecessor
    ([("lower", "merge"), ("upper", "merge")],
     [("lower", "fork"), ("upper", "fork")]),           # split and join coincide
])
def test_inexact_diamonds_are_rejected(removed, added):
    nodes = [Node(n, "place", n) for n in ("fork", "merge", "other")]
    nodes += [Node(n, "transition", n) for n in ("lower", "upper", "third")]
    arcs = [("fork", "upper"), ("fork", "lower"), ("upper", "merge"), ("lower", "merge")]
    assert detect_diamonds(Network(nodes, [arc for arc in arcs if arc not in removed] + added)) == []


def test_short_cycle_keeps_directed_order_and_allows_external_arcs():
    nodes = [Node(n, "place", n) for n in ("draft", "review", "archive")]
    nodes += [Node(n, "transition", "action") for n in ("submit", "revise")]
    arcs = [("draft", "submit"), ("submit", "review"), ("review", "revise"),
            ("revise", "draft"), ("submit", "archive"), ("draft", "submit")]
    expected = [("draft", "submit", "review", "revise")]
    assert detect_short_cycles(Network(nodes, arcs)) == expected
    assert detect_short_cycles(Network(nodes[::-1], arcs[::-1])) == expected


@pytest.mark.parametrize("arcs", [
    [("p", "a"), ("a", "p")],
    [("p", "a"), ("a", "q"), ("p", "b"), ("b", "q")],
    [("p", "a"), ("a", "q"), ("q", "b"), ("b", "p"), ("p", "b")],
    [("p", "a"), ("a", "q"), ("q", "b"), ("b", "r"), ("r", "c"), ("c", "p")],
], ids=["two-node-loop", "forward-diamond", "extra-reverse-arc", "six-node-loop"])
def test_short_cycle_excludes_other_motifs(arcs):
    nodes = [Node(n, "place", n) for n in ("p", "q", "r")]
    nodes += [Node(n, "transition", n) for n in ("a", "b", "c")]
    assert detect_short_cycles(Network(nodes, arcs)) == []


def test_overlapping_cycles_keep_each_distinct_path():
    nodes = [Node(n, "place", n) for n in ("p", "q")]
    nodes += [Node(n, "transition", n) for n in ("a", "b", "c")]
    arcs = [("p", "b"), ("b", "q"), ("p", "a"), ("a", "q"), ("q", "c"), ("c", "p")]
    assert detect_short_cycles(Network(nodes, arcs)) == [("p", "a", "q", "c"), ("p", "b", "q", "c")]
