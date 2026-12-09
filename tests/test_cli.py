import os
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

from drawing_checks import check_clearance_and_routing, read_tikz_geometry
from wfnet.layout import ALIGN_TOLERANCE, ROW_GAP
from wfnet.network import parse_dot

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "modele_dot" / "model02.dot"


def render(output, *options, model=MODEL, env=None, mode="baseline"):
    return subprocess.run(
        [sys.executable, "-m", "wfnet", "render", model, "--mode", mode, "--out", output, *options],
        cwd=ROOT, capture_output=True, text=True, env=env,
    )


def test_cli_repeatability_and_invalid_input(tmp_path):
    out = tmp_path / "output with spaces"
    first = render(out)
    assert first.returncode == 0, first.stderr
    tikz = (out / "figure.tikz").read_bytes()
    assert b"tikzpicture" not in tikz
    wrapper = (out / "figure.tex").read_text()
    assert wrapper.index(r"\begin{tikzpicture}") < wrapper.index(r"\input{figure.tikz}") < wrapper.index(r"\end{tikzpicture}")
    assert not (out / "figure.pdf").exists()
    assert render(out).returncode == 0
    assert (out / "figure.tikz").read_bytes() == tikz
    invalid = tmp_path / "invalid.dot"
    invalid.write_text("digraph { node [shape=circle]; a -> b }")
    result = render(out, model=invalid)
    assert result.returncode != 0
    assert "connect a place and a transition" in result.stderr
    assert (out / "figure.tikz").read_bytes() == tikz


def test_missing_compiler_preserves_text_and_clears_stale_pdf(tmp_path):
    binaries = tmp_path / "bin"
    binaries.mkdir()
    (binaries / "dot").symlink_to(shutil.which("dot"))
    out = tmp_path / "out"
    out.mkdir()
    (out / "figure.pdf").write_bytes(b"old PDF")
    result = render(out, "--pdf", env={**os.environ, "PATH": str(binaries)})
    assert result.returncode != 0
    assert "PDF compilation failed" in result.stderr and "pdflatex" in result.stderr
    assert (out / "figure.tikz").stat().st_size > 0
    assert (out / "figure.tex").stat().st_size > 0
    assert not (out / "figure.pdf").exists()


def require_tex():
    if not shutil.which("pdflatex"):
        pytest.skip("pdflatex unavailable")
    if shutil.which("kpsewhich"):
        for dependency in ["standalone.cls", "tikz.sty"]:
            if subprocess.run(["kpsewhich", dependency], capture_output=True).returncode:
                pytest.skip(f"{dependency} unavailable")


@pytest.mark.parametrize("mode", ["baseline", "rules"])
def test_pdf_compilation(tmp_path, mode):
    require_tex()
    result = render(tmp_path, "--pdf", mode=mode)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "figure.pdf").read_bytes().startswith(b"%PDF-")


def test_rules_export_repeatability_and_cycle_diagnostic(tmp_path):
    out = tmp_path / "rules"
    result = render(out, mode="rules")
    assert result.returncode == 0, result.stderr
    report = 'applied template 4 at "p4": SameColumn("t5", "t6")'
    assert report in result.stdout
    drawing = (out / "figure.tikz").read_bytes()
    assert f"% {report}".encode() in drawing
    assert render(out, mode="rules").returncode == 0
    assert (out / "figure.tikz").read_bytes() == drawing
    cycle = render(out, mode="rules", model=MODEL.with_name("model43.dot"))
    assert cycle.returncode != 0
    assert "acyclic" in cycle.stderr and "--mode baseline" in cycle.stderr
    assert (out / "figure.tikz").read_bytes() == drawing


def test_conflict_preserves_previous_demo_and_pdf(tmp_path):
    require_tex()
    out = tmp_path / "out"
    file = tmp_path / "instructions.txt"
    file.write_text("Umieść t3 nad t4.\n", encoding="utf-8")
    options = ("--constraints", file, "--pdf")
    first = render(out, *options, mode="rules")
    assert first.returncode == 0, first.stderr
    previous = {p.name: p.read_bytes() for p in out.iterdir()}
    assert previous.keys() == {"figure.pdf", "figure.tikz", "figure.tex"}
    assert render(out, *options, mode="rules").returncode == 0
    assert (out / "figure.tikz").read_bytes() == previous["figure.tikz"]
    previous = {p.name: p.read_bytes() for p in out.iterdir()}
    file.write_text("Umieść t3 nad t4.\n\nUmieść t4 nad t3.\n", encoding="utf-8")
    result = render(out, *options, mode="rules")
    assert result.returncode != 0
    assert 'line 1 Above("t3", "t4")' in result.stderr
    assert 'line 3 Above("t4", "t3")' in result.stderr
    assert {p.name: p.read_bytes() for p in out.iterdir()} == previous

    # A later compiler failure must also preserve the entire last drawing.
    file.write_text("Umieść t4 nad t3.", encoding="utf-8")
    binaries = tmp_path / "bin"
    binaries.mkdir()
    (binaries / "dot").symlink_to(shutil.which("dot"))
    result = render(out, *options, mode="rules", env={**os.environ, "PATH": str(binaries)})
    assert result.returncode != 0 and "PDF compilation failed" in result.stderr
    assert {p.name: p.read_bytes() for p in out.iterdir()} == previous


@pytest.mark.parametrize("mode,model,phrase,message", [
    ("baseline", "model02", "", "--constraints requires --mode rules"),
    ("rules", "model43", "", "use --mode baseline for cycles"),
    ("rules", "model02", "Umieść p0 obok t1.", "example: Umieść A nad B."),
    ("rules", "model02", "Umieść P0 nad t1.", "line 2: unknown node ID 'P0'"),
    ("rules", "model02", "Umieść p0 i p1 w jednej kolumnie.", 'layout limitation: line 2 SameColumn("p0", "p1")'),
])
def test_constraint_cli_errors(tmp_path, mode, model, phrase, message):
    path = tmp_path / "instructions.txt"
    path.write_text("\n" + phrase, encoding="utf-8")
    out = tmp_path / "out"
    result = render(out, "--constraints", path, model=MODEL.with_name(model + ".dot"), mode=mode)
    assert result.returncode != 0 and message in result.stderr
    assert not out.exists()


def test_cli_reports_overridden_template(tmp_path):
    path = tmp_path / "instructions.txt"
    path.write_text("\nUmieść t2 nad t5.", encoding="utf-8")
    out = tmp_path / "out"
    result = render(out, "--constraints", path, mode="rules")
    assert result.returncode == 0, result.stderr
    report = next(line for line in result.stdout.splitlines() if line.startswith("skipped template 2"))
    assert 'SameRow("t2", "p2", "t5")' in report and 'line 2 Above("t2", "t5")' in report
    assert "% " + report in (out / "figure.tikz").read_text()


def test_blank_constraints_file_matches_omitted(tmp_path):
    file = tmp_path / "empty.txt"
    file.write_text("\t\n \n")
    out = tmp_path / "out"
    assert render(out, mode="rules").returncode == 0
    previous = (out / "figure.tikz").read_bytes()
    assert render(out, "--constraints", file, mode="rules").returncode == 0
    assert (out / "figure.tikz").read_bytes() == previous


def render_model02_geometry(out, constraints=None):
    options = ("--constraints", constraints) if constraints else ()
    result = render(out, *options, mode="rules")
    assert result.returncode == 0, result.stderr
    drawing = read_tikz_geometry(out / "figure.tikz")
    net = parse_dot(MODEL.read_text(encoding="utf-8"))
    assert set(drawing.boxes) == {n.id for n in net.nodes}
    assert Counter((r.tail, r.head) for r in drawing.routes) == Counter(net.arcs)
    check_clearance_and_routing(net, drawing)
    for tail, head in net.arcs:
        assert drawing.boxes[tail].center[0] < drawing.boxes[head].center[0]
    return drawing.boxes


@pytest.mark.parametrize("upper,lower", [("t3", "t4"), ("t4", "t3")])
def test_cli_nad_and_pod_agree_in_both_directions(tmp_path, upper, lower):
    nad = ROOT / "examples" / f"{upper}_above.txt"
    pod = tmp_path / "pod.txt"
    pod.write_text(f"Umieść {lower} pod {upper}.\n", encoding="utf-8")
    for path in (nad, pod):
        boxes = render_model02_geometry(tmp_path / path.stem, path)
        assert_centered_diamond(boxes, ("t3", "t4"), ("p1", "p3"))
        high, low = boxes[upper], boxes[lower]
        gap = high.center[1] - low.center[1] - (high.height + low.height) / 2
        assert gap >= ROW_GAP - ALIGN_TOLERANCE
        assert abs(boxes["t5"].center[0] - boxes["t6"].center[0]) <= ALIGN_TOLERANCE


@pytest.mark.parametrize("a,b,phrase,axis", [
    ("t3", "t4", "w jednym wierszu", 1),
    ("p1", "p2", "w jednej kolumnie", 0),
])
def test_cli_instruction_aligns_previously_separated_nodes(tmp_path, a, b, phrase, axis):
    before = render_model02_geometry(tmp_path / "unconstrained")
    assert abs(before[a].center[axis] - before[b].center[axis]) > ALIGN_TOLERANCE
    path = tmp_path / "instruction.txt"
    path.write_text(f"Umieść {a} i {b} {phrase}.\n", encoding="utf-8")
    boxes = render_model02_geometry(tmp_path / "constrained", path)
    assert abs(boxes[a].center[axis] - boxes[b].center[axis]) <= ALIGN_TOLERANCE


@pytest.mark.parametrize("model,expected", [
    ("model02.dot", ['detected template 7: split="p1", branches=("t3", "t4"), join="p3"']),
    ("model47.dot", [
        'detected template 7: split="p1", branches=("t1", "t2"), join="p3"',
        'detected template 8: split="t11", branches=("p15", "p16"), join="t12"',
    ]),
])
def test_rules_reports_exact_diamonds_separately(tmp_path, model, expected):
    result = render(tmp_path, mode="rules", model=MODEL.with_name(model))
    assert result.returncode == 0, result.stderr
    # In model47, t6 and t7 also feed p10 and p11, so p4 is absent.
    lines = result.stdout.splitlines()
    assert [line for line in lines if line.startswith("detected template")] == expected
    for report in expected:
        motif = report.removeprefix("detected ")
        assert sum(line.startswith((f"centered {motif}", f"skipped centering {motif}")) for line in lines) == 1


def assert_centered_diamond(boxes, branches, endpoints):
    a, b = (boxes[n].center for n in branches)
    assert abs(a[0] - b[0]) <= ALIGN_TOLERANCE
    mid_y = (a[1] + b[1]) / 2
    for name in endpoints:
        assert abs(boxes[name].center[1] - mid_y) <= ALIGN_TOLERANCE


def test_model02_diamond_centering(tmp_path):
    result = render(tmp_path, mode="rules")
    assert result.returncode == 0, result.stderr
    boxes = read_tikz_geometry(tmp_path / "figure.tikz").boxes
    assert_centered_diamond(boxes, ("t3", "t4"), ("p1", "p3"))


def test_model47_transition_diamond_centering(tmp_path):
    result = render(tmp_path, mode="rules", model=MODEL.with_name("model47.dot"))
    assert result.returncode == 0, result.stderr
    assert 'centered template 8: split="t11", branches=("p15", "p16"), join="t12"' in result.stdout
    drawing = read_tikz_geometry(tmp_path / "figure.tikz")
    assert_centered_diamond(drawing.boxes, ("p15", "p16"), ("t11", "t12"))
    check_clearance_and_routing(parse_dot(MODEL.with_name("model47.dot").read_text()), drawing)


def test_same_row_skips_diamond_centering(tmp_path):
    constraint = tmp_path / "row.txt"
    constraint.write_text("\nUmieść t3 i t4 w jednym wierszu.\n", encoding="utf-8")
    result = render(tmp_path, "--constraints", constraint, mode="rules")
    assert result.returncode == 0, result.stderr
    motif = 'template 7: split="p1", branches=("t3", "t4"), join="p3"'
    assert f"detected {motif}" in result.stdout
    reason = next(s for s in result.stdout.splitlines() if s.startswith(f"skipped centering {motif}"))
    assert "different columns" in reason and 'line 2 SameRow("t3", "t4")' in reason
    boxes = read_tikz_geometry(tmp_path / "figure.tikz").boxes
    assert abs(boxes["t3"].center[1] - boxes["t4"].center[1]) <= ALIGN_TOLERANCE


def test_shared_endpoint_keeps_first_diamond_centered(tmp_path):
    model = tmp_path / "shared.dot"
    model.write_text("""digraph {
        node [shape=circle]; start; mid; end;
        node [shape=square]; a; b; c; d;
        start -> {a b} -> mid -> {c d} -> end;
    }""")
    constraints = tmp_path / "order.txt"
    constraints.write_text("Umieść c nad a.\nUmieść d nad b.\n", encoding="utf-8")
    result = render(tmp_path, "--constraints", constraints, mode="rules", model=model)
    assert result.returncode == 0, result.stderr
    assert 'centered template 7: split="mid"' in result.stdout
    skip = next(s for s in result.stdout.splitlines() if s.startswith('skipped centering template 7: split="start"'))
    assert "would undo centering" in skip
    boxes = read_tikz_geometry(tmp_path / "figure.tikz").boxes
    assert_centered_diamond(boxes, ("c", "d"), ("mid", "end"))


def test_centering_preserves_mandatory_endpoint_clearance(tmp_path):
    constraint = tmp_path / "above.txt"
    constraint.write_text("Umieść p1 nad t4.", encoding="utf-8")
    result = render(tmp_path, "--constraints", constraint, mode="rules")
    assert result.returncode == 0, result.stderr
    skip = next(line for line in result.stdout.splitlines() if line.startswith("skipped centering template 7"))
    assert 'line 1 Above("p1", "t4")' in skip
    boxes = read_tikz_geometry(tmp_path / "figure.tikz").boxes
    high, low = boxes["p1"], boxes["t4"]
    assert high.center[1] - low.center[1] - (high.height + low.height) / 2 >= ROW_GAP - ALIGN_TOLERANCE


@pytest.mark.parametrize("model,expected", [
    ("model05", ['  "p1" -> "t1" -> "p3" -> "t2" -> "p1"']),
    ("model51", ['  "p1" -> "t6" -> "p3" -> "t9" -> "p1"',
                 '  "p3" -> "t3" -> "p5" -> "t4" -> "p3"']),
    ("model43", []),
    ("model02", []),
])
def test_inspect_cycle_candidates(model, expected):
    dot = MODEL.with_name(model + ".dot")
    result = subprocess.run([sys.executable, "-m", "wfnet", "inspect-cycles", dot],
                            cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        f"{dot.name}: templates 9/10, four-node cycle candidates: {len(expected)}", *expected,
    ]


def test_inspect_cycles_validates_before_reporting(tmp_path):
    dot = tmp_path / "invalid.dot"
    dot.write_text("digraph { node [shape=circle]; a -> b; }")
    result = subprocess.run([sys.executable, "-m", "wfnet", "inspect-cycles", dot],
                            cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 1
    assert result.stdout == "" and "connect a place and a transition" in result.stderr


@pytest.mark.parametrize("side,number", [("above", 9), ("below", 10)])
def test_model05_short_cycle_layout(tmp_path, side, number):
    model = MODEL.with_name("model05.dot")
    result = render(tmp_path, "--return-side", side, model=model, mode="cycle")
    assert result.returncode == 0, result.stderr
    assert f'applied template {number}: "p1" -> "t1" -> "p3", return "t2" {side}' in result.stdout
    tikz = (tmp_path / "figure.tikz").read_text()
    assert tikz.count(r"\node[token]") == 1 and r"\node[token] at (n0.center)" in tikz
    drawing = read_tikz_geometry(tmp_path / "figure.tikz")
    net = parse_dot(model.read_text())
    assert set(drawing.boxes) == {n.id for n in net.nodes}
    assert Counter((r.tail, r.head) for r in drawing.routes) == Counter(net.arcs)
    p, f, q, back = (drawing.boxes[n] for n in ("p1", "t1", "p3", "t2"))
    assert p.center[0] < f.center[0] < q.center[0]
    assert max(abs(p.center[1] - f.center[1]), abs(q.center[1] - f.center[1])) <= ALIGN_TOLERANCE
    assert abs(back.center[0] - f.center[0]) <= ALIGN_TOLERANCE
    dy = (back.center[1] - f.center[1]) * (1 if side == "above" else -1)
    assert dy - (back.height + f.height) / 2 >= ROW_GAP - ALIGN_TOLERANCE
    # Keep the outgoing branch to p2 clear of the return path.
    assert (drawing.boxes["p2"].center[1] - f.center[1]) * (back.center[1] - f.center[1]) < 0
    check_clearance_and_routing(net, drawing)


def test_cycle_rejection_keeps_previous_drawing(tmp_path):
    out = tmp_path / "draw"
    assert render(out, model=MODEL.with_name("model05.dot"), mode="cycle").returncode == 0
    original = {p.name: p.read_bytes() for p in out.iterdir()}
    assert b"applied template 9" in original["figure.tikz"]
    for model, message in [("model02", "found 0"), ("model43", "found 5"),
                           ("model51", "found 5"), ("model30", "found 2"),
                           ("model24", "no isolated return")]:
        result = render(out, model=MODEL.with_name(model + ".dot"), mode="cycle")
        assert result.returncode == 1
        assert message in result.stderr and "--mode baseline" in result.stderr
        assert {p.name: p.read_bytes() for p in out.iterdir()} == original


@pytest.mark.parametrize("mode", ["rules", "baseline"])
def test_return_side_requires_cycle_mode(tmp_path, mode):
    result = render(tmp_path, "--return-side", "below", mode=mode)
    assert result.returncode == 1 and "--return-side requires --mode cycle" in result.stderr


@pytest.mark.parametrize("side,number", [("above", 11), ("below", 12)])
def test_model44_six_node_cycle(tmp_path, side, number):
    model = MODEL.with_name("model44.dot")
    result = render(tmp_path, "--return-side", side, mode="cycle", model=model)
    assert result.returncode == 0, result.stderr
    assert f'applied template {number}: "p1" -> "t1" -> "p4" -> "t4" -> "p7", return "t6" {side}' in result.stdout
    drawing = read_tikz_geometry(tmp_path / "figure.tikz")
    net = parse_dot(model.read_text())
    assert set(drawing.boxes) == {n.id for n in net.nodes}
    assert Counter((r.tail, r.head) for r in drawing.routes) == Counter(net.arcs)
    row = [drawing.boxes[n] for n in ("p1", "t1", "p4", "t4", "p7")]
    assert all(a.center[0] < b.center[0] for a, b in zip(row, row[1:]))
    ys = [b.center[1] for b in row]
    assert max(ys) - min(ys) <= ALIGN_TOLERANCE
    middle, back = row[2], drawing.boxes["t6"]
    assert abs(middle.center[0] - back.center[0]) <= ALIGN_TOLERANCE
    dy = (back.center[1] - middle.center[1]) * (1 if side == "above" else -1)
    assert dy - (back.height + middle.height) / 2 >= ROW_GAP - ALIGN_TOLERANCE
    tikz = (tmp_path / "figure.tikz").read_text()
    assert tikz.count(r"\node[token]") == 1 and r"\node[token] at (n0.center)" in tikz
    xs = [drawing.boxes[n].center[0] for n in ("p5", "p6", "p7")]
    assert max(xs) - min(xs) <= ALIGN_TOLERANCE
    # Keep the two independent approaches to t5 on separate horizontal rows.
    for branch in [("p2", "t2", "p5"), ("p3", "t3", "p6")]:
        ys = [drawing.boxes[n].center[1] for n in branch]
        assert max(ys) - min(ys) <= ALIGN_TOLERANCE
    check_clearance_and_routing(net, drawing)


def test_inspect_six_node_candidate_without_assuming_orientation():
    for model, ring in [("model44", ("p1", "t1", "p4", "t4", "p7", "t6", "p1")),
                        ("model24", ("p1", "t1", "p2", "t2", "p3", "t3", "p1"))]:
        dot = MODEL.with_name(model + ".dot")
        result = subprocess.run([sys.executable, "-m", "wfnet", "inspect-cycles", dot, "--nodes", "6"],
                                cwd=ROOT, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        assert result.stdout.splitlines() == [
            f"{dot.name}: templates 11/12, six-node cycle candidates: 1",
            "  " + " -> ".join(f'"{n}"' for n in ring),
        ]


@pytest.mark.parametrize("side,number", [("below", 13), ("above", 14)])
def test_reciprocal_loop_layout(tmp_path, side, number):
    model = ROOT / "examples" / "reciprocal-loop.dot"
    result = render(tmp_path, "--return-side", side, mode="cycle", model=model)
    assert result.returncode == 0, result.stderr
    assert f'applied template {number}: "ready" -> "retry" -> "ready"' in result.stdout
    tikz = (tmp_path / "figure.tikz").read_text()
    assert tikz.count(r"\node[token]") == 1 and r"\node[token] at (n0.center)" in tikz
    for name, label_side in (("ready", "above" if side == "below" else "below"), ("retry", side)):
        command = tikz.split(f'% node "{name}"\n')[1].splitlines()[0]
        assert "label={" + label_side + ":" in command
    drawing = read_tikz_geometry(tmp_path / "figure.tikz")
    net = parse_dot(model.read_text())
    assert set(drawing.boxes) == {n.id for n in net.nodes}
    assert Counter((r.tail, r.head) for r in drawing.routes) == Counter(net.arcs)
    left, place, right, back = (drawing.boxes[n] for n in ("admit", "ready", "finish", "retry"))
    assert left.center[0] < place.center[0] < right.center[0]
    ys = [b.center[1] for b in (left, place, right)]
    assert max(ys) - min(ys) <= ALIGN_TOLERANCE
    assert abs(place.center[0] - back.center[0]) <= ALIGN_TOLERANCE
    dy = (back.center[1] - place.center[1]) * (1 if side == "above" else -1)
    assert dy - (back.height + place.height) / 2 >= ROW_GAP - ALIGN_TOLERANCE
    check_clearance_and_routing(net, drawing)
    arcs = {(r.tail, r.head): r for r in drawing.routes}
    there = arcs["ready", "retry"]
    home = arcs["retry", "ready"]
    # The two arrowheads must attach on opposite sides of the common centerline.
    x = place.center[0]
    assert there.points[-1][0] > x > home.points[-1][0]
    assert abs(there.points[-1][0] - home.points[-1][0]) > min(place.width, back.width) / 4


@pytest.mark.parametrize("model,expected", [
    ("model43", [("p1", "t1"), ("p2", "t2")]),
    ("model49", [("p5", "t7")]),
    ("model05", []),
])
def test_inspect_reciprocal_candidates(model, expected):
    dot = MODEL.with_name(model + ".dot")
    result = subprocess.run([sys.executable, "-m", "wfnet", "inspect-cycles", dot, "--nodes", "2"],
                            cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        f"{dot.name}: templates 13/14, two-node cycle candidates: {len(expected)}",
        *(f'  "{p}" -> "{t}" -> "{p}"' for p, t in expected),
    ]


def test_reciprocal_loop_requires_an_unambiguous_through_path(tmp_path):
    model = tmp_path / "fork.dot"
    model.write_text("""digraph {
        node [shape=circle]; start; ready; done;
        node [shape=square]; open; retry; accept; decline;
        start -> open -> ready; ready -> retry -> ready;
        ready -> {accept decline} -> done;
    }""")
    result = render(tmp_path / "drawing", model=model, mode="cycle")
    assert result.returncode == 1
    assert "one incoming and one outgoing" in result.stderr and "--mode baseline" in result.stderr
    assert not (tmp_path / "drawing").exists()
