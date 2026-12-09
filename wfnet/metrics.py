"""Drawing measurements in bp, independent of routing and export."""

from cmath import phase
from itertools import combinations

from .layout import ALIGN_TOLERANCE, relation_holds

FLATNESS = 0.1  # Maximum inner-control distance to the finite chord, bp.
EPS = 1e-8


def dot(a, b):
    return (a.conjugate() * b).real


def cross(a, b):
    return (a.conjugate() * b).imag


def chord_distance(point, start, end):
    d = end - start
    t = min(1, max(0, dot(point - start, d) / abs(d) ** 2)) if d else 0
    return abs(point - start - t * d)


def flatten(points):
    """de Casteljau subdivision, retaining cubic junctions and collinear reversals."""
    points = [complex(*p) for p in points]
    line = [points[0]]

    def split(a, b, c, d, depth):
        excess = abs(a - b) + abs(b - c) + abs(c - d) - abs(d - a)
        if depth == 18 or (excess <= FLATNESS and max(chord_distance(p, a, d) for p in (b, c)) <= FLATNESS):
            if d != line[-1]:
                line.append(d)
            return
        ab, bc, cd = (a + b) / 2, (b + c) / 2, (c + d) / 2
        left, right = (ab + bc) / 2, (bc + cd) / 2
        mid = (left + right) / 2
        split(a, ab, left, mid, depth + 1)
        split(mid, right, cd, d, depth + 1)

    for i in range(0, len(points) - 1, 3):
        split(*points[i : i + 4], 0)
    return line


def bounds(points):
    xs = [p.real for p in points]
    ys = [p.imag for p in points]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else (0, 0, 0, 0)


def disjoint(a, b):
    return a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1]


def rays(line, index, t, point):
    left = index - (t <= EPS)
    right = index + 1 + (t >= 1 - EPS)
    if left >= 0 and right < len(line):
        return [line[left] - point, line[right] - point]
    return []


def crossing_events(first, second):
    if disjoint(bounds(first), bounds(second)):
        return 0
    hits = []
    for i, (a, b) in enumerate(zip(first, first[1:])):
        for j, (c, d) in enumerate(zip(second, second[1:])):
            u, v = b - a, d - c
            den = cross(u, v)
            if abs(den) <= EPS * abs(u) * abs(v):
                continue
            t, s = cross(c - a, v) / den, cross(c - a, u) / den
            if not (-EPS <= t <= 1 + EPS and -EPS <= s <= 1 + EPS):
                continue
            point = a + t * u
            ra, rb = rays(first, i, t, point), rays(second, j, s, point)
            if not ra or not rb or any(abs(cross(x, y)) <= EPS * abs(x) * abs(y) for x in ra for y in rb):
                continue
            labels = [tag for _, tag in sorted([(phase(x), 0) for x in ra] + [(phase(y), 1) for y in rb])]
            if labels[0] == labels[2] and all(abs(point - h) > 1e-6 for h in hits):
                hits.append(point)
    return len(hits)


def measure(layout, instructions=(), templates=(), relaxed=()):
    routes = layout.routes
    lines = [flatten(r.points) for r in routes]
    pairs = events = 0
    for i, j in combinations(range(len(routes)), 2):
        a, b = routes[i], routes[j]
        if {a.tail, a.head}.isdisjoint((b.tail, b.head)):
            count = crossing_events(lines[i], lines[j])
            pairs += bool(count)
            events += count
    lengths = [sum(abs(b - a) for a, b in zip(line, line[1:])) for line in lines]
    corners = [
        complex(b.center[0] + s * b.width / 2, b.center[1] + s * b.height / 2)
        for b in layout.boxes.values()
        for s in (-1, 1)
    ]
    node = bounds(corners)
    full = bounds(corners + [p for line in lines for p in line])
    dx = [layout.boxes[r.head].center[0] - layout.boxes[r.tail].center[0] for r in routes]
    satisfied = sum(relation_holds(layout, i.relation) for i in instructions)
    full_count = sum(t.get("compliance", t["status"]) in ("full", "applied") for t in templates)
    partial = sum(t.get("compliance") == "partial" for t in templates)
    return dict(
        crossing_pairs=pairs,
        crossing_events=events,
        length=sum(lengths),
        node_bounds=node,
        node_area=(node[2] - node[0]) * (node[3] - node[1]),
        drawing_bounds=full,
        drawing_area=(full[2] - full[0]) * (full[3] - full[1]),
        forward=sum(x > ALIGN_TOLERANCE for x in dx),
        backward=sum(x < -ALIGN_TOLERANCE for x in dx),
        vertical=sum(abs(x) <= ALIGN_TOLERANCE for x in dx),
        relaxed=len(relaxed),
        requested=len(instructions),
        satisfied=satisfied,
        violated=len(instructions) - satisfied,
        satisfaction_rate=satisfied / len(instructions) if instructions else None,
        detected=len(templates),
        full=full_count,
        partial=partial,
        unmet=len(templates) - full_count - partial,
        skipped=sum(t["status"] == "skipped" for t in templates),
        compliance_rate=full_count / len(templates) if templates else None,
    )
