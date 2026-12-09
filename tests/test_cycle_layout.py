import pytest

from wfnet.cycle_layout import orient_cycle, orient_short_cycle
from wfnet.network import Network, Node
from wfnet.templates import detect_return_cycles


def ring_with_context():
    places = [Node(n, "place", n) for n in ("source", "z_entry", "a_exit", "sink")]
    transitions = [Node(n, "transition", "action") for n in ("enter", "run", "retry", "leave")]
    arcs = [("source", "enter"), ("enter", "z_entry"), ("z_entry", "run"), ("run", "a_exit"),
            ("a_exit", "retry"), ("retry", "z_entry"), ("a_exit", "leave"), ("leave", "sink")]
    return Network(places + transitions, arcs)


def test_orientation_uses_workflow_context_even_when_both_transitions_are_isolated():
    net = ring_with_context()
    expected = ("z_entry", "run", "a_exit", "retry")
    assert orient_short_cycle(net) == expected
    assert orient_short_cycle(Network(net.nodes[::-1], net.arcs[::-1])) == expected


def test_ambiguous_entry_and_exit_are_reported():
    net = ring_with_context()
    net.arcs.extend([("enter", "a_exit"), ("z_entry", "leave")])
    with pytest.raises(ValueError, match="ambiguous return transition.*baseline"):
        orient_short_cycle(net)


def test_six_node_orientation_rotates_to_entry():
    net = ring_with_context()
    net.arcs.remove(("run", "a_exit"))
    net.nodes.extend([Node("b_middle", "place", "middle"), Node("review", "transition", "action")])
    net.arcs.extend([("run", "b_middle"), ("b_middle", "review"), ("review", "a_exit")])
    assert detect_return_cycles(net, 6) == [("a_exit", "retry", "z_entry", "run", "b_middle", "review")]
    assert orient_cycle(net) == ("z_entry", "run", "b_middle", "review", "a_exit", "retry")


def test_six_node_ring_ignores_external_arcs_but_rejects_internal_chords():
    nodes = [Node(n, "place", n) for n in ("a", "b", "c", "outside")]
    nodes += [Node(n, "transition", "action") for n in ("x", "y", "z")]
    arcs = [("a", "x"), ("x", "b"), ("b", "y"), ("y", "c"), ("c", "z"), ("z", "a"),
            ("x", "outside"), ("a", "x")]
    ring = ("a", "x", "b", "y", "c", "z")
    assert detect_return_cycles(Network(nodes[::-1], arcs[::-1]), 6) == [ring]
    for extra in [("a", "y"), ("y", "a"), ("a", "z")]:
        assert detect_return_cycles(Network(nodes, arcs + [extra]), 6) == []


def test_reciprocal_pair_is_listed_once_in_place_first_order():
    net = Network([Node("waiting", "place", "Q"), Node("again", "transition", "R")],
                  [("again", "waiting"), ("waiting", "again"), ("waiting", "again")])
    assert detect_return_cycles(net, 2) == [("waiting", "again")]
    assert detect_return_cycles(Network(net.nodes, [("again", "waiting")]), 2) == []
