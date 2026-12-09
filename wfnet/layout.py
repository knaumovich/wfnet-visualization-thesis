import json
from dataclasses import dataclass, field
from itertools import combinations
from statistics import median

from .constraints import Above, EqualHorizontalSpacing, HorizontalOrder, LeftOf, SameColumn, SameRow, VerticalOrder, validate_relation
from .network import Network, graphviz
from .resolution import resolve
from .templates import detect_diamonds, detect_templates

Point = tuple[float, float]

# TikZ coordinates are written to three decimal places in PostScript points.
ALIGN_TOLERANCE = 0.01
ROW_GAP = 36.0  # Shape-to-shape clearance for external labels, in bp.


@dataclass(frozen=True)
class Box:
    center: Point
    width: float
    height: float


@dataclass(frozen=True)
class Route:
    tail: str
    head: str
    points: tuple[Point, ...]  # Start, then three points per cubic Bézier segment.


@dataclass
class Layout:
    boxes: dict[str, Box]
    routes: list[Route]
    label_sides: dict[str, str] = field(default_factory=dict)


def point(pair: str) -> Point:
    x, y = pair.split(",")
    return float(x), float(y)


def baseline_layout(net: Network) -> Layout:
    return graphviz_layout(net)


def graphviz_layout(net: Network, columns=(), positions=None, ordering=(), ports=None) -> Layout:
    # Graphviz and TikZ both use upward Y. Keep all geometry in PostScript points
    # (bp, 72/inch), converting Graphviz's node sizes from inches here.
    lines = [
        "digraph {", "rankdir=LR; ranksep=0.85; nodesep=0.65; splines=spline;",
        'node [fontname="Times-Roman", fontsize=12, margin="0.05,0.03"];',
        # Request boundary-to-boundary curves. TikZ supplies the arrow tips.
        "edge [arrowhead=none];",
    ]
    aliases = {node.id: f"n{i}" for i, node in enumerate(net.nodes)}
    for node in net.nodes:
        if node.kind == "place":
            attrs = 'shape=circle, width=0.556, height=0.556, label=""'
        else:
            label = json.dumps(node.id, ensure_ascii=False)
            attrs = f"shape=box, width=0.445, height=0.445, label={label}"
        if positions is not None:
            x, y = positions[node.id]
            attrs += f', pos="{x},{y}"'
        lines.append(f'{aliases[node.id]} [{attrs}];')
    for group in columns:
        members = " ".join(aliases[name] for name in group)
        lines.append(f"{{rank=same; {members};}}")
    for tail, head in net.arcs:
        attributes = ""
        if ports and (tail, head) in ports:
            start, end = ports[tail, head]
            attributes = f" [tailport={start}, headport={end}]"
        lines.append(f"{aliases[tail]} -> {aliases[head]}{attributes};")
    for left, right in ordering:
        lines.append(f"{aliases[left]} -> {aliases[right]} [style=invis];")
    # neato's no-layout mode accepts final centers in bp and routes all splines
    # against the actual shapes. Keep the dot coordinate origin.
    options = () if positions is None else ("-Kneato", "-n2", "-Gnotranslate=true")
    data = graphviz("\n".join(lines + ["}"]), "json", *options)
    original = {alias: name for name, alias in aliases.items()}
    names = {}
    boxes = {}
    for obj in data["objects"][data.get("_subgraph_cnt", 0):]:
        name = original[obj["name"]]
        names[obj["_gvid"]] = name
        boxes[name] = Box(point(obj["pos"]), 72 * float(obj["width"]), 72 * float(obj["height"]))
    routes = []
    for edge in data.get("edges", []):
        if edge.get("style") == "invis":
            continue
        points = tuple(point(pair) for pair in edge["pos"].split())
        if len(points) < 4 or (len(points) - 1) % 3:
            raise ValueError("Graphviz returned an incomplete cubic route")
        routes.append(Route(names[edge["tail"]], names[edge["head"]], points))
    return Layout(boxes, routes)


def align_rows(boxes, rows, above):
    """Reserve each chain's horizontal span, preserving dot's vertical ordering."""
    groups = list(rows)
    grouped = {n for group in groups for n in group}
    groups.extend((n,) for n in boxes if n not in grouped)
    groups.sort(key=lambda g: (median(boxes[n].center[1] for n in g), g))

    preferred_y = [median(boxes[n].center[1] for n in g) for g in groups]
    membership = {n: g for g in groups for n in g}
    lower_groups = {g: set() for g in groups}
    involved = set()
    for upper, lower in above:
        high, low = membership[upper], membership[lower]
        lower_groups[high].add(low)
        involved.update((low, high))
    # Reorder only the occupied slots of groups named in a vertical instruction.
    pending = [g for g in groups if g in involved]
    ordered = []
    while pending:
        ready = next((g for g in pending if lower_groups[g].isdisjoint(pending)), None)
        if ready is None:
            raise ValueError("contradictory vertical requirements")
        ordered.append(ready)
        pending.remove(ready)
    slots = iter(ordered)
    groups = [next(slots) if g in involved else g for g in groups]

    occupied = []
    centers = {}
    for group, y in zip(groups, preferred_y):
        members = [boxes[n] for n in group]
        left = min(b.center[0] - b.width / 2 for b in members)
        right = max(b.center[0] + b.width / 2 for b in members)
        half_height = max(b.height for b in members) / 2
        for other, other_left, other_right, top in occupied:
            if other in lower_groups[group] or (left <= other_right and other_left <= right):
                y = max(y, top + ROW_GAP + half_height)
        occupied.append((group, left, right, y + half_height))
        for n in group:
            centers[n] = (boxes[n].center[0], y)
    return centers


def relation_holds(layout, relation):
    validate_relation(relation, layout.boxes)
    xs, ys = zip(*(layout.boxes[n].center for n in relation.nodes))
    boxes = [layout.boxes[n] for n in relation.nodes]
    if isinstance(relation, (Above, VerticalOrder)):
        return all(high.center[1] - low.center[1] >= (high.height + low.height) / 2 + ROW_GAP - ALIGN_TOLERANCE
                   for high, low in zip(boxes, boxes[1:]))
    if isinstance(relation, (LeftOf, HorizontalOrder, EqualHorizontalSpacing)):
        gaps = [b - a for a, b in zip(xs, xs[1:])]
        if isinstance(relation, EqualHorizontalSpacing) and max(gaps) - min(gaps) > ALIGN_TOLERANCE:
            return False
        return all(gap >= (left.width + right.width) / 2 + ROW_GAP - ALIGN_TOLERANCE
                   for gap, left, right in zip(gaps, boxes, boxes[1:]))
    if isinstance(relation, SameColumn):
        return max(xs) - min(xs) <= ALIGN_TOLERANCE
    return max(ys) - min(ys) <= ALIGN_TOLERANCE


def separate_row_members(net, plan, layout):
    """Break incidental dot rank ties between nodes that must share a row."""
    boxes = layout.boxes
    rank_id = {n: group[0] for group in plan.columns for n in group}
    order = []
    needs_space = False
    for row in plan.rows:
        ordered = sorted(row, key=lambda n: (boxes[n].center[0], rank_id.get(n, n)))
        for a, b in zip(ordered, ordered[1:]):
            order.append((a, b))
            if boxes[b].center[0] - boxes[a].center[0] <= (boxes[a].width + boxes[b].width) / 2:
                needs_space = True
    if needs_space:
        layout = graphviz_layout(net, plan.columns, ordering=order)
    return layout


def diamond_midpoint(boxes, diamond):
    a, b = diamond.branches
    return (boxes[a].center[1] + boxes[b].center[1]) / 2


def is_centered(boxes, diamond):
    mid = diamond_midpoint(boxes, diamond)
    return all(abs(boxes[n].center[1] - mid) <= ALIGN_TOLERANCE for n in (diamond.split, diamond.join))


def clearance_conflict(before, positions):
    """Keep vertical order and label space wherever node widths overlap."""
    for a, b in combinations(before, 2):
        left, right = before[a], before[b]
        if abs(left.center[0] - right.center[0]) >= (left.width + right.width) / 2:
            continue
        old_dy = right.center[1] - left.center[1]
        new_dy = positions[b][1] - positions[a][1]
        needed = min(abs(old_dy), (left.height + right.height) / 2 + ROW_GAP)
        if (new_dy if old_dy >= 0 else -new_dy) < needed - ALIGN_TOLERANCE:
            return f"insufficient vertical clearance between {a!r} and {b!r}"


def try_center(net, layout, diamond, plan, decisions, instructions, centered):
    boxes = layout.boxes
    a, b = diamond.branches
    if abs(boxes[a].center[0] - boxes[b].center[0]) > ALIGN_TOLERANCE:
        reason = "branches occupy different columns"
        for decision in decisions:
            relation = decision.match.relation
            if decision.reason and isinstance(relation, SameColumn) and relation.nodes == diamond.branches:
                reason += f"; template {decision.match.template}: {decision.reason}"
                break
        return layout, reason
    if is_centered(boxes, diamond):
        return layout, None

    mid = diamond_midpoint(boxes, diamond)
    endpoints = {diamond.split, diamond.join}
    moving = endpoints.copy()
    for row in plan.rows:
        if endpoints.intersection(row):
            moving.update(row)
    positions = {n: (box.center[0], mid) if n in moving else box.center for n, box in boxes.items()}
    reason = clearance_conflict(boxes, positions)
    if reason is None and moving.intersection(diamond.branches):
        reason = "a diamond endpoint and branch must share a row"
    if reason:
        # A mandatory row may tie a third node to the moving endpoint.
        rows = [i.describe() for i in instructions
                if isinstance(i.relation, SameRow) and moving.intersection(i.relation.nodes)]
        return layout, reason + ("; preserving " + ", ".join(rows) if rows else "")
    try:
        candidate = graphviz_layout(net, positions=positions)
    except ValueError as exc:
        return layout, f"fixed-position routing failed: {exc}"

    actual = {n: box.center for n, box in candidate.boxes.items()}
    for n, (x, y) in positions.items():
        new_x, new_y = actual[n]
        if new_x != x or abs(new_y - y) > ALIGN_TOLERANCE:
            return layout, f"fixed-position routing changed the requested center of {n!r}"
    if not is_centered(candidate.boxes, diamond):
        return layout, "routed endpoints miss the branch midpoint"
    if actual != positions:
        reason = clearance_conflict(boxes, actual)
        if reason:
            return layout, reason
    for instruction in instructions:
        if not relation_holds(candidate, instruction.relation):
            return layout, f"would violate {instruction.describe()}"
    for decision in decisions:
        if decision.reason is None and not relation_holds(candidate, decision.match.relation):
            return layout, f"would violate template {decision.match.template}: {decision.match.relation}"
    for prior in centered:
        if not is_centered(candidate.boxes, prior):
            return layout, f"would undo centering of template {prior.template} at {prior.split!r}"
    return candidate, None


def rules_layout(net, instructions=()):
    layout, decisions, _ = rules_layout_with_report(net, instructions)
    return layout, decisions


def rules_layout_with_report(net, instructions=()):
    plan, decisions = resolve(net, detect_templates(net), instructions)
    layout = graphviz_layout(net, plan.columns)
    if plan.rows or plan.above:
        layout = separate_row_members(net, plan, layout)
        positions = align_rows(layout.boxes, plan.rows, plan.above)
        if any(positions[n] != box.center for n, box in layout.boxes.items()):
            layout = graphviz_layout(net, positions=positions)

    for decision in decisions:
        if decision.reason is not None:
            continue
        relation = decision.match.relation
        if not relation_holds(layout, relation):
            raise ValueError(f"final geometry failed verification for {decision.match}")
        if isinstance(relation, SameRow):
            xs = [layout.boxes[n].center[0] for n in relation.nodes]
            if any(b - a <= ALIGN_TOLERANCE for a, b in zip(xs, xs[1:])):
                raise ValueError(f"chain runs backwards for {decision.match}")
    for instruction in instructions:
        if not relation_holds(layout, instruction.relation):
            raise ValueError(f"layout limitation: final geometry failed for {instruction.describe()}")
    # Commit each centered layout only after rerouting and verifying its coordinates.
    centered = []
    outcomes = []
    for diamond in detect_diamonds(net):
        layout, reason = try_center(net, layout, diamond, plan, decisions, instructions, centered)
        outcomes.append((diamond, reason))
        if reason is None:
            centered.append(diamond)
    return layout, decisions, outcomes
