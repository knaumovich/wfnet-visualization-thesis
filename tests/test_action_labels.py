import json
from pathlib import Path

import pytest

from drawing_checks import read_tikz_geometry
from wfnet.__main__ import read_workflow, render
from wfnet.constraints import Above, LeftOf, parse_workflow_instructions
from wfnet.network import Network, Node

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "modele_dot/model02.dot"


@pytest.mark.parametrize("text,expected", [
    ('Akcja "c" jest nad akcją "d".', Above(("t3", "t4"))),
    ('Akcja "c" jest pod t4.', Above(("t4", "t3"))),
    ('t3 jest na lewo od akcji "d".', LeftOf(("t3", "t4"))),
    ('Akcja "c" jest na prawo od akcji "d".', LeftOf(("t4", "t3"))),
    ('Umieść akcję "c" po lewej stronie akcji "d".', LeftOf(("t3", "t4"))),
])
def test_directional_reference(text, expected):
    net, _ = read_workflow(MODEL)
    instruction, = parse_workflow_instructions("\n" + text, net)
    assert (instruction.line, instruction.text, instruction.relation) == (2, text, expected)


def test_label_and_id_with_same_spelling():
    net = Network([Node("x", "place", "x"), Node("t", "transition", "x")], [])
    instruction, = parse_workflow_instructions('Akcja "x" jest pod x.', net)
    assert instruction.relation == Above(("x", "t"))


def test_escaped_label_with_grammar_words():
    label = 'Łuk "A" jest nad B\\C.'
    net = Network([Node("t", "transition", label), Node("p", "place", "p")], [])
    text = f"p jest pod akcją {json.dumps(label, ensure_ascii=False)}."
    assert parse_workflow_instructions(text, net)[0].relation == Above(("t", "p"))


@pytest.mark.parametrize("label", ["p1", "C", "missing"])
def test_missing_transition_labels_include_line(label):
    net, _ = read_workflow(MODEL)
    with pytest.raises(ValueError, match=f"line 2: unknown action label '{label}'"):
        parse_workflow_instructions(f'\np0 jest nad akcją "{label}".', net)


def test_render_by_label_matches_id_geometry_and_reports_source(tmp_path):
    example = ROOT / "examples/model02_action_labels.txt"
    ids = tmp_path / "ids.txt"
    ids.write_text("t3 jest nad t4.")
    for name, instructions in (("labels", example), ("ids", ids)):
        render(MODEL, tmp_path / name, False, "constrained", instructions)
    labels = read_tikz_geometry(tmp_path / "labels/figure.tikz")
    assert labels == read_tikz_geometry(tmp_path / "ids/figure.tikz")
    assert labels.boxes["t3"].center[1] > labels.boxes["t4"].center[1]
    report = json.loads((tmp_path / "labels/result.json").read_text())
    assert report["constraints"] == [dict(line=1, text=example.read_text().strip(),
                                          relation=dict(type="Above", nodes=["t3", "t4"]), satisfied=True)]


def test_duplicate_label_reports_ids_and_preserves_export(tmp_path):
    model = tmp_path / "duplicate.dot"
    model.write_text('digraph { p [shape=circle]; q [shape=circle]; r [shape=circle]; '
                     'z [shape=square,label="run"]; a [shape=square,label="run"]; p -> z -> q -> a -> r; }')
    source = tmp_path / "input.txt"
    out = tmp_path / "out"
    source.write_text("p jest na lewo od z.")
    render(model, out, False, "constrained", source)
    previous = {p.name: p.read_bytes() for p in out.iterdir()}
    source.write_text('\np jest na lewo od akcji "run".')
    with pytest.raises(ValueError, match="line 2: ambiguous action label 'run'.*'a', 'z'"):
        render(model, out, False, "constrained", source)
    assert {p.name: p.read_bytes() for p in out.iterdir()} == previous


def test_keyword_inside_duplicate_label_cannot_split_into_two_known_ids():
    ids = ['Akcja "x', 'y" jest nad p', 'p']
    nodes = [Node(n, "place", n) for n in ids]
    nodes.extend(Node(n, "transition", "x jest nad y") for n in ("t1", "t2"))
    with pytest.raises(ValueError, match="ambiguous action label.*'t1', 't2'"):
        parse_workflow_instructions('Akcja "x jest nad y" jest nad p.', Network(nodes, []))
