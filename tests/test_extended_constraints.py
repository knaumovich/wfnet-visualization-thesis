import json
import subprocess
import sys
from pathlib import Path

import pytest

from wfnet.__main__ import read_workflow, render
from wfnet.constrained import constrained_layout
from wfnet.constraints import Above, HorizontalOrder, LeftOf, parse_instructions
from wfnet.layout import relation_holds
from wfnet.templates import loop_identifier

ROOT = Path(__file__).resolve().parents[1]


def draw(number, text, **kwargs):
    net, _ = read_workflow(ROOT / f"modele_dot/model{number}.dot")
    instructions = parse_instructions(text, {n.id for n in net.nodes})
    return constrained_layout(net, instructions, **kwargs)


def test_horizontal_forms_and_csv():
    ids = {"A", "B", "x, y"}
    text = 'Umieść A po lewej stronie B.\nUmieść B po prawej stronie A.\nUłóż od lewej do prawej: B, "x, y", A.'
    assert [i.relation for i in parse_instructions(text, ids)] == [
        LeftOf(("A", "B")), LeftOf(("A", "B")), HorizontalOrder(("B", "x, y", "A"))]


def test_reversed_arc_and_ordered_chain():
    result = draw("02", "Ułóż od lewej do prawej: t3, t1, p0.")
    boxes = result.layout.boxes
    for a, b in [("t3", "t1"), ("t1", "p0")]:
        assert boxes[b].center[0]-boxes[a].center[0] >= (boxes[b].width+boxes[a].width)/2+35.99
    assert result.report["metrics"]["requested"] == result.report["metrics"]["satisfied"] == 1
    assert "error" in result.report["alternatives"]["baseline_columns"]


@pytest.mark.parametrize("text", [
    "Ułóż od lewej do prawej: t1, p1, t1.",
    "Umieść t1 po lewej stronie p1.\nUmieść p1 i t1 w jednej kolumnie.",
])
def test_horizontal_contradictions(text):
    with pytest.raises(ValueError, match="contradictory") as exc:
        draw("02", text)
    assert all(line in str(exc.value) for line in text.splitlines())


def test_loop_id_encodes_direction_and_escaping():
    ring = ("a/b", "b%", "c ż", "d")
    identifier = loop_identifier(ring)
    assert identifier == loop_identifier(ring[2:]+ring[:2])
    assert identifier != loop_identifier(ring[::-1])
    assert "%2F" in identifier and "%25" in identifier and " " not in identifier


def test_discovery_and_mixed_loop_sides():
    listing = json.loads(subprocess.check_output([sys.executable, "-m", "wfnet", "inspect-loops",
                                                  "modele_dot/model30.dot"], cwd=ROOT, text=True))
    text = (ROOT / "examples/model30_loop_order.txt").read_text()
    result = draw("30", text)
    selected = {t["loop_id"]: t for t in result.report["templates"] if "loop_id" in t}
    assert set(selected) == {p["loop_id"] for p in listing if p["selectable"]}
    assert {t["template"] for t in selected.values() if t["accepted"]} == {15, 18}
    assert result.report["metrics"]["satisfied"] == result.report["metrics"]["requested"] == 3
    for item in result.report["constraints"][1:]:
        assert item["satisfied"] and item["resolved"]
        for relation in item["resolved"]:
            assert relation_holds(result.layout, Above(tuple(relation["nodes"])))
    assert relation_holds(result.layout, Above(("p4", "p1")))
    assert relation_holds(result.layout, Above(("p1", "t2")))


def test_single_loop_override_keeps_other_default():
    result = draw("30", "Umieść powrót pętli loop/p1/t4/p4/t5 nad ścieżką.", return_side="below")
    assert {p["template"] for p in result.report["templates"] if p.get("loop_id") and p["accepted"]} == {15,18}


def test_conflicting_or_unavailable_loop():
    above = "Umieść powrót pętli loop/p1/t4/p4/t5 nad ścieżką."
    with pytest.raises(ValueError, match="contradictory loop sides") as exc:
        draw("30", above + "\n" + above.replace(" nad ", " pod "))
    assert "line 1" in str(exc.value) and "line 2" in str(exc.value)
    with pytest.raises(ValueError, match="contradictory user requirements"):
        draw("30", above + "\nUmieść p1 nad p4.")
    with pytest.raises(ValueError, match="unknown loop ID"):
        draw("02", above)
    with pytest.raises(ValueError, match="no isolated loop"):
        draw("49", "Umieść powrót pętli loop/p5/t7 pod ścieżką.")


def test_failed_selection_preserves_result(tmp_path):
    inputs = tmp_path / "input.txt"
    output = tmp_path / "output"
    model = ROOT / "modele_dot/model30.dot"
    render(model, output, False, "constrained", ROOT / "examples/model30_loop_order.txt")
    old = {f.name:f.read_bytes() for f in output.iterdir()}
    inputs.write_text("Umieść powrót pętli loop/unknown nad ścieżką.")
    with pytest.raises(ValueError, match="unknown loop ID"):
        render(model, output, False, "constrained", inputs)
    assert old == {f.name:f.read_bytes() for f in output.iterdir()}


@pytest.mark.parametrize("number,loop_id,template", [
    ("05", "loop/p1/t1/p3/t2", 10),
    ("43", "loop/p1/t1", 13),
])
def test_local_side_for_other_ring_families(number, loop_id, template):
    text = f"Umieść powrót pętli {loop_id} pod ścieżką."
    result = draw(number, text)
    item, = [p for p in result.report["templates"] if p.get("loop_id") == loop_id]
    assert item["template"] == template and item["side"] == "below"
    assert result.report["constraints"][0]["satisfied"]
    if item["accepted"]:
        assert all(item["checks"].values())


def test_loop_side_survives_skipped_template():
    text = "Umieść powrót pętli loop/p1/t1/p3/t2 pod ścieżką.\nUmieść t1 po lewej stronie t2."
    result = draw("05", text)
    item, = [p for p in result.report["templates"] if p.get("loop_id") == "loop/p1/t1/p3/t2"]
    assert item["status"] == "skipped"
    assert result.report["metrics"]["satisfied"] == 2
    for forward in ("p1","t1","p3"):
        assert relation_holds(result.layout, Above((forward,"t2")))
