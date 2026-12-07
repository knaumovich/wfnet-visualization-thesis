"""Geometry readback and checks for the exported corpus drawings."""

import json
import re
from itertools import combinations
from math import hypot

from wfnet.layout import Box, Layout, Route


def read_tikz_geometry(path):
    """Read the emitted node and Bézier commands, using the adjacent DOT ID comments."""
    boxes, routes = {}, []
    lines = path.read_text(encoding="utf-8").splitlines()
    coord = re.compile(r"\(([-.\d]+)bp,([-.\d]+)bp\)")
    for marker, command in zip(lines, lines[1:]):
        if marker.startswith("% node "):
            name = json.loads(marker.removeprefix("% node "))
            assert name not in boxes and command.startswith(r"\node[")
            size = re.search(r"minimum width=([.\d]+)bp,minimum height=([.\d]+)bp", command)
            assert size is not None
            (x, y), = coord.findall(command)
            boxes[name] = Box((float(x), float(y)), *map(float, size.groups()))
        elif marker.startswith("% arc "):
            assert command.startswith(r"\draw[arc] ")
            tail, head = marker.removeprefix("% arc ").split(" -> ")
            points = tuple((float(x), float(y)) for x, y in coord.findall(command))
            assert len(points) >= 4 and (len(points) - 1) % 3 == 0
            routes.append(Route(json.loads(tail), json.loads(head), points))
    return Layout(boxes, routes)


def distance_to_border(node, box, point):
    dx = abs(point[0] - box.center[0])
    dy = abs(point[1] - box.center[1])
    if node.kind == "place":
        return hypot(dx, dy) - box.width / 2
    return max(dx - box.width / 2, dy - box.height / 2)


def sample_curve(points):
    for i in range(0, len(points) - 1, 3):
        segment = points[i:i + 4]
        for step in range(101):
            t = step / 100
            weights = ((1-t)**3, 3*(1-t)**2*t, 3*(1-t)*t*t, t**3)
            yield tuple(sum(p[a]*w for p, w in zip(segment, weights)) for a in (0, 1))


def check_clearance_and_routing(net, layout):
    nodes = {n.id: n for n in net.nodes}
    for a, b in combinations(layout.boxes.values(), 2):
        assert (abs(a.center[0] - b.center[0]) > (a.width + b.width) / 2
                or abs(a.center[1] - b.center[1]) > (a.height + b.height) / 2)
    for route in layout.routes:
        for name, pt in [(route.tail, route.points[0]), (route.head, route.points[-1])]:
            assert abs(distance_to_border(nodes[name], layout.boxes[name], pt)) < 1
        others = nodes.keys() - {route.tail, route.head}
        for pt in sample_curve(route.points):
            assert all(distance_to_border(nodes[n], layout.boxes[n], pt) > 0 for n in others)
