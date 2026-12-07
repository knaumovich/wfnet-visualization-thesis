from collections import Counter
from pathlib import Path

import pytest

from drawing_checks import check_clearance_and_routing
from wfnet.constraints import parse_instructions
from wfnet.tikz import fragment
from wfnet.layout import ALIGN_TOLERANCE, baseline_layout, rules_layout
from wfnet.network import parse_dot, validate
from wfnet.templates import detect_templates

DATA = Path(__file__).resolve().parents[1] / "modele_dot"


def coordinates(layout, names, axis):
    return [layout.boxes[n].center[axis] for n in names]


def assert_column(layout, *names):
    xs = coordinates(layout, names, 0)
    assert max(xs) - min(xs) <= ALIGN_TOLERANCE


def assert_row(layout, *names):
    xs, ys = (coordinates(layout, names, i) for i in (0, 1))
    assert max(ys) - min(ys) <= ALIGN_TOLERANCE
    assert all(b - a > ALIGN_TOLERANCE for a, b in zip(xs, xs[1:]))


@pytest.fixture
def laid_out(request):
    net = parse_dot((DATA / f"{request.param}.dot").read_text())
    layout, decisions = rules_layout(net)
    assert Counter(d.match for d in decisions) == Counter(detect_templates(net))
    assert all(d.reason is None for d in decisions)
    return net, layout


@pytest.mark.parametrize("laid_out", ["model02"], indirect=True)
def test_model02_template4_and_topology(laid_out):
    net, layout = laid_out
    assert set(layout.boxes) == {n.id for n in net.nodes}
    assert Counter((r.tail, r.head) for r in layout.routes) == Counter(net.arcs)
    xs = coordinates(baseline_layout(net), ("t5", "t6"), 0)
    assert abs(xs[0] - xs[1]) > ALIGN_TOLERANCE
    assert_column(layout, "t5", "t6")
    assert_column(layout, "t1", "t2")
    assert_column(layout, "t3", "t4")
    assert_row(layout, "t2", "p2", "t5")


@pytest.mark.parametrize("laid_out", ["model03"], indirect=True)
def test_model03_branch_rows(laid_out):
    _, layout = laid_out
    assert_row(layout, "t1", "p1", "t2")
    assert_row(layout, "t3", "p2", "t4")
    assert_row(layout, "p3", "t5", "p4")
    assert_column(layout, "t1", "t3")
    assert_column(layout, "t2", "t4")
    assert abs(layout.boxes["p1"].center[1] - layout.boxes["p2"].center[1]) > 40


@pytest.mark.parametrize("laid_out", ["model08"], indirect=True)
def test_model08_uneven_branches(laid_out):
    _, layout = laid_out
    assert_column(layout, "p1", "p2", "p3")
    assert_column(layout, "p5", "p6", "p7")
    assert_row(layout, "p1", "t1", "p4", "t4", "p7")
    assert_row(layout, "p2", "t2", "p5")
    assert_row(layout, "p3", "t3", "p6")


@pytest.mark.parametrize("laid_out", ["model02", "model03", "model08"], indirect=True)
def test_final_node_clearance_and_routing(laid_out):
    check_clearance_and_routing(*laid_out)


def test_impossible_column_is_reported_and_arcs_still_point_forward():
    net = parse_dot("""
        digraph { node [shape=circle]; start; mid; end;
                  node [shape=square]; a; b;
                  start -> a -> mid -> b -> end; start -> b; }
    """)
    validate(net)
    layout, decisions = rules_layout(net)
    skipped = {(d.match.template, d.match.center, d.match.relation.nodes): d.reason
               for d in decisions if d.reason}
    assert set(skipped) == {(3, "start", ("a", "b")), (6, "b", ("mid", "start"))}
    assert all("left-to-right" in reason for reason in skipped.values())
    assert all(layout.boxes[a].center[0] < layout.boxes[b].center[0] for a, b in net.arcs)


def test_earlier_compatible_column_wins_when_groups_conflict():
    # x -> via -> z precludes putting both x and z in y's column.
    net = parse_dot("""
        digraph { node [shape=circle]; start; b; a; via; end;
                  node [shape=square]; begin; x; y; z;
                  start -> begin; begin -> {a b}; a -> {x y}; b -> {y z};
                  x -> via -> z; {y z} -> end; }
    """)
    validate(net)
    layout, decisions = rules_layout(net)
    splits = {d.match.center: d.reason for d in decisions if d.match.template == 3}
    assert splits["a"] is None
    assert "left-to-right" in splits["b"]
    assert_column(layout, "x", "y")
    assert layout.boxes["z"].center[0] > layout.boxes["x"].center[0]


@pytest.mark.parametrize("demo", ["t3_above", "t4_above"])
def test_supervisor_demo_final_geometry_and_routes(demo):
    net = parse_dot((DATA / "model02.dot").read_text())
    source, _ = validate(net)
    text = (DATA.parent / "examples" / f"{demo}.txt").read_text(encoding="utf-8")
    instructions = parse_instructions(text, {n.id for n in net.nodes})
    layout, decisions = rules_layout(net, instructions)
    upper, lower = ("t3", "t4") if demo == "t3_above" else ("t4", "t3")
    high, low = layout.boxes[upper], layout.boxes[lower]
    assert high.center[1] - high.height / 2 - (low.center[1] + low.height / 2) >= 35.99
    assert_column(layout, "t5", "t6")
    assert any(d.match.template == 4 and d.match.center == "p4" and not d.reason for d in decisions)
    assert len(net.nodes) == 11 and len(net.arcs) == 12
    assert set(layout.boxes) == {n.id for n in net.nodes}
    assert Counter((r.tail, r.head) for r in layout.routes) == Counter(net.arcs)
    check_clearance_and_routing(net, layout)
    drawing = fragment(net, source, layout)
    source_index = next(i for i, n in enumerate(net.nodes) if n.id == source)
    assert drawing.count(r"\node[token]") == 1
    assert rf"\node[token] at (n{source_index}.center)" in drawing


def test_user_row_overrides_sibling_columns_and_keeps_nodes_separate():
    net = parse_dot((DATA / "model02.dot").read_text())
    requirements = parse_instructions("\nUmieść t4 i t3 w jednym wierszu.", {n.id for n in net.nodes})
    layout, decisions = rules_layout(net, requirements)
    a, b = layout.boxes["t3"], layout.boxes["t4"]
    assert abs(a.center[1] - b.center[1]) <= ALIGN_TOLERANCE
    assert abs(a.center[0] - b.center[0]) > (a.width + b.width) / 2
    skipped = {(d.match.template, d.match.center): d.reason for d in decisions if d.reason}
    assert set(skipped) == {(3, "p1"), (4, "p3")}
    assert all('line 2 SameRow("t3", "t4")' in reason for reason in skipped.values())
    assert Counter(net.arcs) == Counter((r.tail, r.head) for r in layout.routes)


def test_multiple_instructions_and_equivalent_repetitions():
    net = parse_dot((DATA / "model02.dot").read_text())
    ids = {n.id for n in net.nodes}
    text = ("Umieść p0 nad p4.\nUmieść t3 pod t4.\n"
            "Umieść p1 i p2 w jednej kolumnie.\nUmieść p3 i p1 w jednym wierszu.")
    layout, _ = rules_layout(net, parse_instructions(text, ids))
    assert_column(layout, "p1", "p2")
    assert abs(layout.boxes["p1"].center[1] - layout.boxes["p3"].center[1]) <= ALIGN_TOLERANCE
    for high, low in [("p0", "p4"), ("t4", "t3")]:
        assert layout.boxes[high].center[1] - layout.boxes[low].center[1] >= 68 - ALIGN_TOLERANCE
    repeated = text + "\nUmieść t4 nad t3.\nUmieść p2 i p1 w jednej kolumnie."
    assert rules_layout(net, parse_instructions(repeated, ids))[0] == layout
