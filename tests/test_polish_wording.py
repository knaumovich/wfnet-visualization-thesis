from collections import Counter
import json
from pathlib import Path

import pytest

from drawing_checks import read_tikz_geometry
from wfnet.__main__ import read_workflow, render
from wfnet.constraints import Above, LeftOf, SameColumn, SameRow, parse_instructions

ROOT = Path(__file__).resolve().parents[1]
MODELS = sorted((ROOT / "modele_dot").glob("*.dot"))


@pytest.mark.parametrize("old,new,expected", [
    ("Umieść A nad B.", "A jest nad B.", Above(("A", "B"))),
    ("Umieść A pod B.", "A jest pod B.", Above(("B", "A"))),
    ("Umieść A po lewej stronie B.", "A jest na lewo od B.", LeftOf(("A", "B"))),
    ("Umieść A po prawej stronie B.", "A jest na prawo od B.", LeftOf(("B", "A"))),
    ("Umieść B i A w jednym wierszu.", "W jednym wierszu: B, A.", SameRow(("A", "B"))),
    ("Umieść B i A w jednej kolumnie.", "W jednej kolumnie: B, A.", SameColumn(("A", "B"))),
])
def test_equivalent_wording_preserves_source(old, new, expected):
    instructions = parse_instructions(f"{old}\n\n  {new} ", {"A", "B"})
    assert [i.relation for i in instructions] == [expected, expected]
    assert (instructions[1].line, instructions[1].text) == (3, f"  {new} ")


def test_ambiguous_operands_list_both_meanings_and_csv_resolves_them():
    ids = {"x", "y nad z", "x nad y", "z"}
    with pytest.raises(ValueError, match="line 2: ambiguous") as exc:
        parse_instructions("\nUmieść x nad y nad z.", ids)
    assert 'Above("x", "y nad z")' in str(exc.value)
    assert 'Above("x nad y", "z")' in str(exc.value)
    assert parse_instructions("Ułóż od góry do dołu: x, y nad z.", ids)[0].relation.nodes == ("x", "y nad z")


def test_declarative_ids_remain_literal():
    ids = {"A jest nad B", "B."}
    assert parse_instructions("A jest nad B jest pod B..", ids)[0].relation == Above(("B.", "A jest nad B"))
    with pytest.raises(ValueError, match="unknown node ID 'b'"):
        parse_instructions("A jest pod b.", {"A", "B"})


def test_mixed_wording_conflict_keeps_previous_export(tmp_path):
    model = ROOT / "modele_dot/model02.dot"
    source = tmp_path / "input.txt"
    source.write_text("t3 jest nad t4.")
    render(model, tmp_path, False, "constrained", source)
    previous = {p: p.read_bytes() for p in tmp_path.glob("figure.*")}
    previous[tmp_path / "result.json"] = (tmp_path / "result.json").read_bytes()
    source.write_text("t3 jest nad t4.\n\nUmieść t4 nad t3.")
    with pytest.raises(ValueError, match="contradictory") as exc:
        render(model, tmp_path, False, "constrained", source)
    assert "line 1" in str(exc.value) and "line 3" in str(exc.value)
    assert all(p.read_bytes() == data for p, data in previous.items())


@pytest.mark.parametrize("model", MODELS, ids=lambda path: path.stem)
def test_declarative_order_in_exported_corpus(model, tmp_path):
    net, first = read_workflow(model)
    last, = {node.id for node in net.nodes} - {tail for tail, _ in net.arcs}
    source = tmp_path / "input.txt"
    source.write_text(f"{last} jest na prawo od {first}.")
    render(model, tmp_path, False, "constrained", source)
    drawing = read_tikz_geometry(tmp_path / "figure.tikz")
    assert set(drawing.boxes) == {n.id for n in net.nodes}
    assert Counter((r.tail, r.head) for r in drawing.routes) == Counter(net.arcs)
    a, b = drawing.boxes[first], drawing.boxes[last]
    assert b.center[0] - a.center[0] - (a.width + b.width) / 2 >= 35.99
    metrics = json.loads((tmp_path / "result.json").read_text())["metrics"]
    assert metrics["requested"] == metrics["satisfied"] == 1


@pytest.mark.parametrize("phrase,axis", [("W jednym wierszu", 1), ("W jednej kolumnie", 0)])
def test_three_node_alignment_in_export(phrase, axis, tmp_path):
    ids = ("t1", "t3", "t5")
    source = tmp_path / "input.txt"
    source.write_text(f"{phrase}: " + ", ".join(ids))
    render(ROOT / "modele_dot/model02.dot", tmp_path, False, "constrained", source)
    drawing = read_tikz_geometry(tmp_path / "figure.tikz")
    coords = [drawing.boxes[n].center[axis] for n in ids]
    assert max(coords) - min(coords) <= 0.01


def test_documented_example_matches_imperative_geometry(tmp_path):
    model = ROOT / "modele_dot/model02.dot"
    declarative = ROOT / "examples/model02_declarative.txt"
    imperative = tmp_path / "commands.txt"
    imperative.write_text("Umieść t3 nad t4.\nUmieść p4 po prawej stronie p0.\n"
                          "Umieść p0 i p1 w jednym wierszu.\nUmieść p1 i p4 w jednym wierszu.")
    for directory, instructions in (("statements", declarative), ("commands", imperative)):
        render(model, tmp_path / directory, False, "constrained", instructions)
    statements = read_tikz_geometry(tmp_path / "statements/figure.tikz")
    commands = read_tikz_geometry(tmp_path / "commands/figure.tikz")
    assert statements == commands
