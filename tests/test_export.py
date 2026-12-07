from collections import Counter
from pathlib import Path

import pytest

from wfnet.layout import Box, Layout, Route, baseline_layout
from wfnet.network import Network, Node, parse_dot, validate
from wfnet.tikz import fragment

DATA = Path(__file__).resolve().parents[1] / "modele_dot"


@pytest.mark.parametrize("path", sorted(DATA.glob("*.dot")), ids=lambda path: path.stem)
def test_corpus_routes_and_nodes(path):
    net = parse_dot(path.read_text(encoding="utf-8"))
    source, _ = validate(net)
    layout = baseline_layout(net)
    assert set(layout.boxes) == {node.id for node in net.nodes}
    assert Counter((r.tail, r.head) for r in layout.routes) == Counter(net.arcs)
    text = fragment(net, source, layout)
    assert text.count(r"\draw[arc]") == len(net.arcs)
    assert text.count(r"\node[token]") == 1


def test_model43_opposite_arcs_follow_separate_directed_curves():
    net = parse_dot((DATA / "model43.dot").read_text(encoding="utf-8"))
    layout = baseline_layout(net)
    routes = {(r.tail, r.head): r.points for r in layout.routes}
    for place, transition in [("p1", "t1"), ("p2", "t2")]:
        forward, back = routes[place, transition], routes[transition, place]
        for tail, head, points in [(place, transition, forward), (transition, place, back)]:
            # Graphviz clips routes to node boundaries (coordinates rounded to ~1 bp).
            for name, (x, y) in [(tail, points[0]), (head, points[-1])]:
                box = layout.boxes[name]
                dx, dy = abs(x - box.center[0]), abs(y - box.center[1])
                if name == place:
                    assert abs((dx**2 + dy**2)**0.5 - box.width / 2) < 1
                else:
                    assert max(dx - box.width / 2, dy - box.height / 2) == pytest.approx(0, abs=1)
        # Distinct arrival/departure points on the same transition, in bp.
        assert abs(forward[-1][1] - back[0][1]) > 5


def test_fixed_geometry_and_tex_escaping():
    net = Network([Node("start", "place", "x%"), Node("t_1", "transition", "A&#_${}~^\\")],
                  [("start", "t_1")])
    boxes = {"start": Box((20, 20), 40, 40), "t_1": Box((96, 20), 32, 32)}
    route = Route("start", "t_1", ((40, 20), (52, 20), (68, 20), (80, 20)))
    text = fragment(net, "start", Layout(boxes, [route]))
    assert r"\draw[arc] (40.000bp,20.000bp) .. controls (52.000bp,20.000bp) and (68.000bp,20.000bp) .. (80.000bp,20.000bp);" in text
    assert r"\node[token] at (n0.center)" in text
    assert r"x\%" in text
    assert r"A\&\#\_\$\{\}\textasciitilde{}\textasciicircum{}\textbackslash{}" in text
    assert r"{t\_1}" in text


def test_labels_clear_both_ends_of_an_overhead_return_arc():
    # Reduced geometry from model50's t20 -> p4 return arc.
    net = Network([Node("p4", "place", "p4"), Node("t20", "transition", "w")],
                  [("t20", "p4")])
    boxes = {"p4": Box((20, 20), 40, 40), "t20": Box((100, 25), 32, 32)}
    arc = Route("t20", "p4", ((98, 41), (95, 140), (23, 140), (21, 40)))
    text = fragment(net, "p4", Layout(boxes, [arc]))
    assert text.count("label={below:") == 2
