from collections import Counter
from pathlib import Path

import pytest

from wfnet.constrained import constrained_layout
from wfnet.constraints import parse_instructions
from wfnet.network import parse_dot


def net_with_loop(interior, extra=""):
    places = [n for n in interior if n.startswith("p")]
    transitions = [n for n in interior if n not in places]
    dot = (
        "digraph { node [shape=circle]; source; anchor; sink; "
        + "".join(n + ";" for n in places)
        + "node [shape=square]; enter; leave; "
        + "".join(n + ";" for n in transitions)
        + "source -> enter -> anchor -> leave -> sink; "
        + " -> ".join(("anchor", *interior, "anchor"))
        + ";"
        + extra
        + "}"
    )
    return parse_dot(dot)


@pytest.mark.parametrize("side,number", [("above", 14), ("below", 13)])
def test_reciprocal(side, number):
    net = net_with_loop(("retry",))
    result = constrained_layout(net, return_side=side)
    (item,) = [p for p in result.report["templates"] if p["template"] == number]
    assert item["accepted"] and all(item["checks"].values())
    assert Counter(net.arcs) == Counter((r.tail, r.head) for r in result.layout.routes)
    text = "Umieść anchor nad retry." if side == "above" else "Umieść retry nad anchor."
    inputs = parse_instructions(text, result.layout.boxes)
    assert any(
        p["template"] == number and not p["accepted"] and p["reason"]
        for p in constrained_layout(net, inputs, side).report["templates"]
    )


def test_real_reciprocals():
    net = parse_dot(Path("modele_dot/model43.dot").read_text())
    loops = [p for p in constrained_layout(net).report["templates"] if p["template"] == 14]
    assert len(loops) == 2
    assert all(p["accepted"] or p["reason"] for p in loops)


@pytest.mark.parametrize(
    "inner,upper", [(("run", "pa", "back"), 15), (("run", "pa", "mid", "pb", "back"), 17)]
)
@pytest.mark.parametrize("side", ["above", "below"])
def test_side_loop_contract(inner, upper, side):
    num = upper + (side == "below")
    for extra in ("", "side [shape=square]; source -> side -> sink;"):
        net = net_with_loop(inner, extra)
        result = constrained_layout(net, return_side=side)
        (p,) = [p for p in result.report["templates"] if p["template"] == num]
        assert p["accepted"] and all(p["checks"].values())
        boxes = result.layout.boxes
        xs = [boxes[n].center[0] for n in inner]
        assert xs == sorted(xs, reverse=True) and len(set(xs)) == len(xs)
        assert len({boxes[n].center[1] for n in inner}) == 1
        assert boxes[inner[len(inner) // 2]].center[0] == boxes["anchor"].center[0]
        assert Counter(net.arcs) == Counter((r.tail, r.head) for r in result.layout.routes)
        phrase = f"Umieść anchor i {inner[0]} w jednym wierszu."
        result = constrained_layout(net, parse_instructions(phrase, boxes), side)
        assert any(p["template"] == num and p["reason"] for p in result.report["templates"])
    negative = net_with_loop(inner, "run -> sink;")
    assert not any(
        p["template"] == num for p in constrained_layout(negative, return_side=side).report["templates"]
    )


@pytest.mark.parametrize("side", ["above", "below"])
def test_shared_anchor(side):
    from wfnet.__main__ import read_workflow

    net, _ = read_workflow(Path("modele_dot/model30.dot"))
    items = constrained_layout(net, return_side=side).report["templates"]
    loops = [p for p in items if p["template"] >= 15]
    assert len(loops) == 2
    assert all((p["accepted"] and all(p["checks"].values())) or p["reason"] for p in loops)


@pytest.mark.parametrize("side,number", [("above", 14), ("below", 13)])
def test_two_reciprocals_and_external_transition(side, number):
    extra = "after [shape=circle]; second [shape=square]; finish [shape=square]; leave -> after -> finish -> sink; after -> second -> after;"
    net = net_with_loop(("retry",), extra)
    results = constrained_layout(net, return_side=side).report["templates"]
    loops = [p for p in results if p["template"] == number]
    assert len(loops) == 2 and all(p["accepted"] and all(p["checks"].values()) for p in loops)
    net = net_with_loop(("retry",), "retry -> sink;")
    results = constrained_layout(net, return_side=side).report["templates"]
    (rejected,) = [p for p in results if p["template"] == number]
    assert not rejected["proposed"] and rejected["reason"]


def test_candidate_selection_excludes_invalid_columns():
    net = net_with_loop(("retry",))
    inputs = parse_instructions("Umieść source i enter w jednej kolumnie.", {n.id for n in net.nodes})
    result = constrained_layout(net, inputs)
    alternatives = result.report["alternatives"]
    assert "error" in alternatives["baseline_columns"]
    best = min(a["score"] for a in alternatives.values() if "score" in a)
    assert alternatives[result.report["selected"]]["score"] == best
    assert result.report["metrics"]["satisfied"] == 1
