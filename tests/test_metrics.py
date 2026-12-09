import pytest
from wfnet.metrics import crossing_events, flatten, measure
from wfnet.layout import Box, Layout, Route


@pytest.mark.parametrize(
    "line,expected",
    [
        ([1j, 2 + 1j], 0),
        ([1 - 1j, 1 + 1j], 1),
        ([0j, 1j], 0),
        ([0.2 - 1j, 0.5 + 1j, 1 - 1j, 1.5 + 1j], 3),
        ([0 + 1j, 1 + 0j, 2 + 1j], 0),
        ([0.2 + 0j, 1.8 + 0j], 0),
        ([1 - 1j, 1 + 0j, 1 + 1j], 1),
    ],
)
def test_intersections(line, expected):
    assert crossing_events([0j, 2 + 0j], line) == expected


def test_measure():
    boxes = {n: Box(p, 2, 2) for n, p in zip("abc", [(3, 0), (0, 0), (0, 4)])}
    layout = Layout(
        boxes,
        [
            Route("a", "b", ((3, 0), (2, 0), (1, 0), (0, 0))),
            Route("b", "c", ((0, 0), (0, 1), (0, 2), (0, 4))),
        ],
    )
    m = measure(layout)
    assert (m["length"], m["backward"], m["vertical"], m["crossing_pairs"]) == (7, 1, 1, 0)
    assert m["drawing_bounds"] == (-1, -1, 4, 5) and m["node_area"] == 30
    assert m["satisfaction_rate"] is None
    assert flatten([(1, 2)] * 4) == [1 + 2j]


@pytest.mark.parametrize(
    "number,template,center", [("43", 3, "p1"), ("43", 4, "p3"), ("50", 4, "p4"), ("50", 4, "p8")]
)
def test_reported_fan_direction(number, template, center):
    from pathlib import Path
    from wfnet.__main__ import read_workflow
    from wfnet.constrained import constrained_layout
    from wfnet.compliance import Proposal
    from wfnet.constraints import SameColumn

    root = Path(__file__).resolve().parents[1]
    result = constrained_layout(read_workflow(root / f"modele_dot/model{number}.dot")[0])
    (item,) = [
        t for t in result.report["templates"] if t["template"] == template and t["members"][0] == center
    ]
    members = tuple(item["members"])
    p = Proposal(template, members, (SameColumn(members[1:]),))
    # Relevant x coordinates from the frozen consolidation drawings.
    center_x, siblings_x = {
        ("43", "p1"): (416, 208),
        ("43", "p3"): (0, 208),
        ("50", "p4"): (0, 1144),
        ("50", "p8"): (0, 104),
    }[number, center]
    old = Layout(
        {n: Box((center_x if n == center else siblings_x, i * 100), 32, 32) for i, n in enumerate(members)},
        [],
    )
    assert not all(p.checks(old).values())
    assert (item["compliance"] == "full") == all(p.checks(result.layout).values())


def test_multiple_bezier_crossings_and_full_area():
    # The arch crosses the horizontal route twice and reaches y=3 at t=1/2.
    boxes = {n: Box(p, 0.2, 0.2) for n, p in zip("abcd", [(0, 0), (4, 0), (0, 1), (4, 1)])}
    routes = [
        Route("a", "b", ((0, 0), (0, 4), (4, 4), (4, 0))),
        Route("c", "d", ((0, 1), (1, 1), (3, 1), (4, 1))),
    ]
    m = measure(Layout(boxes, routes))
    assert m["crossing_pairs"] == 1 and m["crossing_events"] == 2
    assert m["drawing_bounds"][3] == pytest.approx(3)
    assert m["drawing_area"] > m["node_area"]
