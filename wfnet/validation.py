"""Geometric checks in bp. Sampled clearance is not an exact intersection test."""

from collections import Counter
from itertools import combinations
from math import hypot, isfinite


def distance(node, box, point):
    dx, dy = (abs(a - b) for a, b in zip(point, box.center))
    if node.kind == "place":
        return hypot(dx, dy) - box.width / 2
    return max(dx - box.width / 2, dy - box.height / 2)


def samples(points):
    for i in range(0, len(points) - 1, 3):
        segment = points[i:i + 4]
        for step in range(101):
            t = step / 100
            u = 1 - t
            weights = (u**3, 3*u*u*t, 3*u*t*t, t**3)
            yield tuple(sum(p[k]*w for p, w in zip(segment, weights)) for k in (0, 1))


def validate_drawing(net, layout):
    nodes = {n.id: n for n in net.nodes}
    boxes = layout.boxes
    if boxes.keys() != nodes.keys() or Counter(net.arcs) != Counter((r.tail, r.head) for r in layout.routes):
        raise ValueError("drawing topology differs from input")
    for n, b in boxes.items():
        if len(b.center) != 2 or not all(map(isfinite, (*b.center, b.width, b.height))) or min(b.width, b.height) <= 0:
            raise ValueError(f"invalid node geometry at {n!r}")
    for a, b in combinations(boxes.values(), 2):
        if (abs(a.center[0]-b.center[0]) <= (a.width+b.width)/2
                and abs(a.center[1]-b.center[1]) <= (a.height+b.height)/2):
            raise ValueError("overlapping node bounds")
    for r in layout.routes:
        if (len(r.points) < 4 or (len(r.points) - 1) % 3
                or any(len(p) != 2 or not all(map(isfinite, p)) for p in r.points)):
            raise ValueError(f"invalid cubic route {r.tail} -> {r.head}")
        for n, p in ((r.tail, r.points[0]), (r.head, r.points[-1])):
            if abs(distance(nodes[n], boxes[n], p)) >= 1:
                raise ValueError(f"endpoint off boundary at {n!r} on {r.tail} -> {r.head}")
        # A Bezier curve lies inside the bounding box of its control points.
        xs, ys = zip(*r.points)
        others = [n for n, b in boxes.items() if n not in (r.tail, r.head)
                  and min(xs)-b.width/2 <= b.center[0] <= max(xs)+b.width/2
                  and min(ys)-b.height/2 <= b.center[1] <= max(ys)+b.height/2]
        if others:
            for p in samples(r.points):
                for n in others:
                    if distance(nodes[n], boxes[n], p) <= 0:
                        raise ValueError(f"route {r.tail} -> {r.head} intersects {n!r}")
