from pathlib import Path

import pytest

from wfnet.constraints import EqualHorizontalSpacing, VerticalOrder, parse_instructions
from wfnet.layout import Box, Layout, relation_holds


ROOT = Path(__file__).resolve().parents[1]
SPACING = "Rozmieść w równych odstępach od lewej do prawej: "


def test_polish_group_forms():
    text = 'Ułóż od góry do dołu: "góra, lewa", dół.\n' + SPACING + 'a, "góra, lewa", dół.'
    inputs = parse_instructions(text, {"a", "góra, lewa", "dół"})
    assert [i.relation for i in inputs] == [
        VerticalOrder(("góra, lewa", "dół")),
        EqualHorizontalSpacing(("a", "góra, lewa", "dół")),
    ]
    assert [i.line for i in inputs] == [1, 2]
    with pytest.raises(ValueError, match="line 1.*three"):
        parse_instructions(SPACING + "a, b.", {"a", "b"})


@pytest.mark.parametrize(
    "xs,valid",
    [
        ((0, 100, 200), True),
        ((0, 100, 200.009), True),
        ((0, 100, 200.011), False),
        ((0, 50, 100), False),
        ((200, 100, 0), False),
    ],
)
def test_center_spacing_geometry(xs, valid):
    boxes = {n: Box((x, i * 80), width, 40) for i, (n, x, width) in enumerate(zip("abc", xs, (40, 60, 30)))}
    assert relation_holds(Layout(boxes, []), EqualHorizontalSpacing(tuple("abc"))) is valid


def test_overlapping_spacing_groups_move_columns_together():
    from wfnet.spacing import equalize_columns

    x = {"a": 0, "b": 80, "other": 80, "c": 260, "d": 300, "e": 420}
    y = equalize_columns(x, [("a", "b", "c"), ("b", "c", "d"), ("a", "c", "e")])
    assert y["other"] == y["b"]
    assert y["b"] - y["a"] == pytest.approx(y["c"] - y["b"])
    assert y["c"] - y["b"] == pytest.approx(y["d"] - y["c"])
    assert y["c"] - y["a"] == pytest.approx(y["e"] - y["c"])
    for a, b in zip("abcd", "bcde"):
        assert y[b] - y[a] >= x[b] - x[a] - 1e-8


def test_impossible_fixed_order_is_a_layout_limitation():
    from wfnet.resolution import LayoutLimitation
    from wfnet.spacing import equalize_columns

    with pytest.raises(LayoutLimitation, match="column order"):
        equalize_columns(dict(zip("abcd", (0, 100, 200, 300))), [("a", "b", "c"), ("a", "b", "d")])


def render_text(number, text):
    from wfnet.__main__ import read_workflow
    from wfnet.constrained import constrained_layout

    net, _ = read_workflow(ROOT / f"modele_dot/model{number}.dot")
    return constrained_layout(net, parse_instructions(text, {n.id for n in net.nodes}))


def test_exported_vertical_order_and_equal_spacing_with_loop_selection(tmp_path):
    import json
    from drawing_checks import read_tikz_geometry
    from wfnet.__main__ import render

    render(
        ROOT / "modele_dot/model30.dot",
        tmp_path,
        False,
        "constrained",
        ROOT / "examples/model30_group_spacing.txt",
    )
    drawing = read_tikz_geometry(tmp_path / "figure.tikz")
    report = json.loads((tmp_path / "result.json").read_text())
    boxes = drawing.boxes
    assert {t["template"] for t in report["templates"] if t.get("loop_id") and t["accepted"]} == {15, 18}
    assert boxes["p1"].center[0] - boxes["t0"].center[0] == pytest.approx(
        boxes["p5"].center[0] - boxes["p1"].center[0], abs=0.01
    )
    for high, low in (("p4", "p1"), ("p1", "p2")):
        gap = boxes[high].center[1] - boxes[low].center[1] - (boxes[high].height + boxes[low].height) / 2
        assert gap >= 35.99
    assert report["metrics"]["requested"] == report["metrics"]["satisfied"] == 4
    assert [r["relation"]["type"] for r in report["constraints"][:2]] == [
        "EqualHorizontalSpacing",
        "VerticalOrder",
    ]


def test_overlapping_groups_reach_the_router():
    result = render_text("02", SPACING + "p0, t1, p1.\n" + SPACING + "t1, p1, p4.")
    xs = [result.layout.boxes[n].center[0] for n in ("p0", "t1", "p1", "p4")]
    gaps = [b - a for a, b in zip(xs, xs[1:])]
    assert min(gaps) > 36 and max(gaps) - min(gaps) <= 0.01


@pytest.mark.parametrize(
    "text",
    [
        "Ułóż od góry do dołu: p0, t1, p1.\nUmieść p1 i p0 w jednym wierszu.",
        SPACING + "p0, t1, p1.\nUmieść p1 po lewej stronie p0.",
        SPACING + "p0, t1, p1.\nUmieść p0 i t1 w jednej kolumnie.",
    ],
)
def test_group_conflict_reports_input_lines(text):
    with pytest.raises(ValueError, match="contradictory") as exc:
        render_text("02", text)
    assert all(line in str(exc.value) for line in text.splitlines())
