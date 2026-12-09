from pathlib import Path

import pytest

from wfnet.constraints import Above, validate_relation
from wfnet.layout import Layout, relation_holds
from wfnet.network import parse_dot


def model(number):
    path = Path(__file__).resolve().parents[1] / "modele_dot" / f"model{number}.dot"
    return parse_dot(path.read_text())


def test_relation_contract():
    for check in (lambda r: validate_relation(r, {"p"}), lambda r: relation_holds(Layout({}, []), r)):
        with pytest.raises(ValueError, match="unsupported relation type"):
            check(object())
    with pytest.raises(ValueError, match="malformed"):
        validate_relation(Above(("p",)), {"p"})


def test_rank_after_column_merge_and_multiple_cycles():
    from wfnet.constraints import SameColumn
    from wfnet.resolution import placement
    from wfnet.ranking import rank
    for number in ("02", "51"):
        net = model(number)
        arcs = net.arcs.copy()
        merge = SameColumn(net.arcs[0])
        plan = placement(net, [merge], strict_forward=False)
        ranking = rank(net, plan)
        assert ranking == rank(net, plan)
        assert ranking.relaxed and ranking.levels[merge.nodes[0]] == ranking.levels[merge.nodes[1]]
        assert net.arcs == arcs

from collections import Counter

from wfnet.constrained import constrained_layout
from wfnet.constraints import Instruction, SameColumn, parse_instructions
from wfnet.network import Network, Node
from drawing_checks import check_clearance_and_routing


def draw(net, text="", side="above"):
    inputs = parse_instructions(text, {n.id for n in net.nodes})
    result = constrained_layout(net, inputs, side)
    assert Counter((r.tail, r.head) for r in result.layout.routes) == Counter(net.arcs)
    assert all(relation_holds(result.layout, i.relation) for i in inputs)
    check_clearance_and_routing(net, result.layout)
    return result


@pytest.mark.parametrize("number,text,path", [
    ("05", "Umieść p4 nad p5.", ("p1","t1","p3","t2")),
    ("06", "Umieść p2 nad p4.", ("p3","t3","p5","t4")),
    ("44", "Umieść p2 nad p3.", ("p1","t1","p4","t4","p7","t6")),
])
@pytest.mark.parametrize("side", ["above", "below"])
def test_local_side(number, text, path, side):
    for instruction in ("", text):
        result = draw(model(number), instruction, side)
        row, back = path[:-1], path[-1]
        middle = row[len(row)//2]
        boxes = result.layout.boxes
        assert all(boxes[a].center[0] < boxes[b].center[0] for a,b in zip(row,row[1:]))
        assert len({boxes[n].center[1] for n in row}) == 1
        assert boxes[middle].center[0] == boxes[back].center[0]
        pair = (back, middle) if side == "above" else (middle, back)
        assert relation_holds(result.layout, Above(pair))
        if number == "05":
            assert (boxes["p2"].center[1]-boxes[middle].center[1])*(boxes[back].center[1]-boxes[middle].center[1]) < 0


@pytest.mark.parametrize("text", ["Umieść t3 nad t4.", "Umieść t4 nad t3.", "Umieść p0 i t1 w jednej kolumnie."])
def test_model02(text):
    r = draw(model("02"), text)
    assert relation_holds(r.layout, SameColumn(("t5","t6")))


def test_user_overrides_cycle_and_failures():
    net = model("05")
    r = draw(net, "Umieść t1 nad t2.")
    assert any(p["template"] == 9 and p["status"] == "skipped" and p["reason"] for p in r.report["templates"])
    for text in ("Umieść t1 nad t2.\nUmieść t2 nad t1.",
                 "Umieść t1 i t2 w jednej kolumnie.\nUmieść t1 i t2 w jednym wierszu."):
        with pytest.raises(ValueError, match="contradictory") as error:
            draw(net, text)
        assert all(line in str(error.value) for line in text.splitlines())
    for relation in (Above(("x","p1")), object()):
        with pytest.raises(ValueError, match="line 4.*original"):
            constrained_layout(net, [Instruction(4, "original", relation)])


def test_multiple_rings_and_overlapping_candidates():
    def fixture(paths):
        arcs = sorted({edge for path in paths for edge in zip(path, path[1:])})
        nodes = [Node(n, "place" if n.startswith("p") else "transition", n)
                 for n in sorted({n for edge in arcs for n in edge})]
        return Network(nodes, arcs)
    paths = [("p0","enter","p1","run","p2","link","p3","work","p4","end","p5"),
             ("p2","back","p1"), ("p4","retry","p3")]
    net = fixture(paths)
    r = draw(net)
    assert sum(p["template"] == 9 and p["status"] == "applied" for p in r.report["templates"]) == 2
    overlap = fixture(paths + [("p1","alternative","p2")])
    r = draw(overlap)
    assert sum(p["template"] == 9 for p in r.report["templates"]) == 3
    assert r == draw(overlap)
    reciprocal = fixture(paths + [("p1","repeat","p1")])
    item, = [p for p in draw(reciprocal).report["templates"] if p["template"] == 14]
    assert item["status"] == "applied" and all(item["checks"].values())

from corpus_scenarios import SCENARIOS


@pytest.mark.parametrize("number", SCENARIOS)
def test_corpus(number):
    net = model(number)
    for text in ("", SCENARIOS[number]):
        result = draw(net, text)
        assert all(p["reason"] for p in result.report["templates"] if p["status"] == "skipped")


def test_report_publication(tmp_path, monkeypatch):
    from wfnet.__main__ import render
    dot = Path(__file__).resolve().parents[1] / "modele_dot/model02.dot"
    out = tmp_path / "out"
    render(dot, out, False, "constrained")
    previous = {p.name:p.read_bytes() for p in out.iterdir()}
    render(dot, out, False, "constrained")
    assert previous == {p.name:p.read_bytes() for p in out.iterdir()}
    monkeypatch.setattr("wfnet.__main__.compile_pdf", lambda path: (_ for _ in ()).throw(ValueError("failed")))
    with pytest.raises(ValueError, match="PDF compilation failed"):
        render(dot, out, True, "constrained")
    with pytest.raises(ValueError, match="contradictory"):
        render(dot, out, False, "constrained", dot.parents[1] / "examples/conflict.txt")
    assert previous == {p.name:p.read_bytes() for p in out.iterdir()}
    render(dot, out, False, "baseline")
    assert not (out / "result.json").exists()


def test_validator_rejects_corrupted_geometry():
    from dataclasses import replace
    from wfnet.validation import validate_drawing
    net = model("02")
    drawing = draw(net).layout
    r = drawing.routes[0]
    for broken in (replace(r, points=r.points[:-1]),
                   replace(r, points=((float("nan"), 1), *r.points[1:])),
                   replace(r, points=(drawing.boxes[r.tail].center, *r.points[1:])),
                   replace(r, head=r.tail)):
        with pytest.raises(ValueError):
            validate_drawing(net, replace(drawing, routes=[broken, *drawing.routes[1:]]))


def test_mixed_shared_diamonds():
    dot = """digraph {
      node [shape=circle]; p; mid; q;
      node [shape=square]; a; b; c; d;
      p -> a -> mid; p -> b -> mid; mid -> c -> q; mid -> d -> q;
    }"""
    result = draw(parse_dot(dot), "Umieść a nad b.\nUmieść d nad c.")
    diamonds = [p for p in result.report["templates"] if p["template"] == 7]
    assert len(diamonds) == 2
    for p in diamonds:
        start, a, b, end = p["members"]
        boxes = result.layout.boxes
        if p["status"] == "applied":
            mid = (boxes[a].center[1] + boxes[b].center[1]) / 2
            assert boxes[start].center[1] == pytest.approx(mid, abs=.01)
            assert boxes[end].center[1] == pytest.approx(mid, abs=.01)
        else:
            assert p["reason"]
