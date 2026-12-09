"""Place a single return loop using templates 9–14."""

from graphlib import CycleError

from .constraints import Above, SameColumn, SameRow
from .layout import align_rows, graphviz_layout, relation_holds
from .network import Network, validate
from .resolution import check_order, resolve
from .templates import detect_return_cycles, detect_templates


def without_transition(net, back):
    return Network([n for n in net.nodes if n.id != back],
                   [(a, b) for a, b in net.arcs if back not in (a, b)])


def orient_cycle(net, sizes=(2, 4, 6)):
    """Choose the return whose removal leaves the original source-to-sink workflow."""
    rings = [ring for size in sizes for ring in detect_return_cycles(net, size)]
    if len(rings) != 1:
        raise ValueError(f"cycle layout requires exactly one supported return ring; found {len(rings)}; use --mode baseline")
    terminals = validate(net)
    ring, = rings
    choices = orientations(net, ring, terminals, require_dag=True)
    if not choices:
        raise ValueError("no isolated return transition leaves a valid acyclic workflow; use --mode baseline")
    if len(choices) > 1:
        raise ValueError("ambiguous return transition: multiple orientations fit the workflow; use --mode baseline")
    return choices[0]


def orientations(net, ring, terminals, require_dag=False):
    choices = []
    for offset in range(0, len(ring), 2):
        path = ring[offset:] + ring[:offset]
        entry, exit_place, back = path[0], path[-2], path[-1]
        incident = {(a, b) for a, b in net.arcs if back in (a, b)}
        if incident != {(exit_place, back), (back, entry)}:
            continue
        backbone = without_transition(net, back)
        try:
            if validate(backbone) != terminals:
                continue
            if require_dag:
                check_order(backbone.arcs, {n.id: n.id for n in backbone.nodes})
        except (ValueError, CycleError):
            continue
        choices.append(path)
    return choices


def orient_short_cycle(net):
    return orient_cycle(net, sizes=(4,))


def reciprocal_ports(place, back, side):
    at_place, at_return = ("n", "s") if side == "above" else ("s", "n")
    return {(place, back): (at_place + "e", at_return + "e"),
            (back, place): (at_return + "w", at_place + "w")}


def cycle_layout(net, side):
    if side not in ("above", "below"):
        raise ValueError("cycle return side must be above or below")
    path = orient_cycle(net)
    back = path[-1]
    if len(path) == 2:
        place = path[0]
        before = {a for a, b in net.arcs if b == place and a != back}
        after = {b for a, b in net.arcs if a == place and b != back}
        if len(before) != 1 or len(after) != 1:
            raise ValueError(f"reciprocal place {place!r} requires one incoming and one outgoing "
                             "through transition; use --mode baseline")
        incoming, = before
        outgoing, = after
        row = (incoming, place, outgoing)
        rank_arcs = [(a, b) for a, b in net.arcs if back not in (a, b)]
        rank_arcs.extend([(incoming, back), (back, outgoing)])
    else:
        row = path[:-1]
        rank_arcs = [(b, a) if back in (a, b) else (a, b) for a, b in net.arcs]
    entry, exit_place = row[0], row[-1]
    middle = row[len(row) // 2]
    vertical = (back, middle) if side == "above" else (middle, back)
    # The temporary forward branches assign ranks. Reroute the original arcs below.
    rank_net = Network(net.nodes, rank_arcs)
    columns = [(middle, back)]
    rows = [row]
    if len(path) == 6:
        # Keep the surrounding branches aligned on their approach to a join.
        # Resolve their ordinary templates on the acyclic forward workflow.
        backbone = without_transition(net, back)
        plan, _ = resolve(backbone, detect_templates(backbone), ())
        columns.extend(plan.columns)
        rows.extend(chain for chain in plan.rows if set(path).isdisjoint(chain))
    ranked = graphviz_layout(rank_net, columns=columns)
    # Reserve the lower side of the forward row for the return. Keep other
    # nodes in the same horizontal span on the far side of the loop.
    left, right = (ranked.boxes[n].center[0] for n in (entry, exit_place))
    above = [(middle, back)]
    for name, box in ranked.boxes.items():
        if name not in row and name != back and left <= box.center[0] <= right:
            above.append((name, middle))
    positions = align_rows(ranked.boxes, rows, above)
    if side == "above":
        axis = positions[middle][1]
        positions = {n: (x, 2 * axis - y) for n, (x, y) in positions.items()}
    ports = {}
    if len(path) == 2:
        # Keep place -> transition on the right, and the return on the left,
        # independent of DOT declaration order and the chosen vertical side.
        ports = reciprocal_ports(middle, back, side)
    layout = graphviz_layout(net, positions=positions, ports=ports)
    if len(path) == 2:
        upper, lower = vertical
        layout.label_sides.update({upper: "above", lower: "below"})
    xs = [layout.boxes[n].center[0] for n in row]
    relations = [SameRow(row), SameColumn((middle, back)), Above(vertical)]
    if not (all(a < b for a, b in zip(xs, xs[1:])) and all(relation_holds(layout, r) for r in relations)):
        raise ValueError("final geometry could not realize the requested return loop; use --mode baseline")
    return layout, path
