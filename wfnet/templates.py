"""Detect structural motifs in validated workflow nets."""

from dataclasses import dataclass
from typing import Optional, Union
from urllib.parse import quote

from .constraints import SameColumn, SameRow
from .network import Network


@dataclass(frozen=True)
class Match:
    template: int
    center: Optional[str]  # The split/join for a column; chains have no center.
    relation: Union[SameColumn, SameRow]


@dataclass(frozen=True)
class Diamond:
    template: int
    split: str
    branches: tuple[str, str]
    join: str


def _neighbors(net: Network):
    incoming = {n.id: set() for n in net.nodes}
    outgoing = {n.id: set() for n in net.nodes}
    for tail, head in net.arcs:
        incoming[head].add(tail)
        outgoing[tail].add(head)

    return incoming, outgoing


def detect_diamonds(net: Network) -> list[Diamond]:
    """Find templates 7 and 8 using only the split, branch and join topology."""
    incoming, outgoing = _neighbors(net)
    diamonds = []
    for split in net.nodes:
        branches = outgoing[split.id]
        if len(branches) != 2:
            continue
        left, right = sorted(branches)
        if incoming[left] != {split.id} or incoming[right] != {split.id}:
            continue
        targets = outgoing[left]
        if len(targets) != 1 or targets != outgoing[right]:
            continue
        join, = targets
        if join != split.id and incoming[join] == branches:
            number = 7 if split.kind == "place" else 8
            diamonds.append(Diamond(number, split.id, (left, right), join))
    return sorted(diamonds, key=lambda diamond: (diamond.template, diamond.split))


def loop_identifier(ring):
    """Model-local ID for a directed ring, independent of its starting vertex."""
    ring = tuple(ring)
    canonical = min(ring[i:] + ring[:i] for i in range(len(ring)))
    return "loop/" + "/".join(quote(node, safe="") for node in canonical)


def detect_return_cycles(net: Network, size: int) -> list[tuple[str, ...]]:
    """Find induced two-, four- or six-node directed rings in a validated bipartite net."""
    if size not in (2, 4, 6):
        raise ValueError("supported return rings have two, four or six nodes")
    incoming, outgoing = _neighbors(net)
    if size == 2:
        return sorted((n.id, back) for n in net.nodes if n.kind == "place"
                      for back in incoming[n.id] & outgoing[n.id])
    rings = []

    def extend(path):
        start, tail = path[0], path[-1]
        choices = outgoing[tail] - incoming[tail]  # No reciprocal edge within the ring.
        last = len(path) == size - 1
        if last:
            choices &= incoming[start] - outgoing[start]
        for node in choices:
            if node in path or (len(path) % 2 == 0 and node < start):
                continue
            # Only the closing vertex may touch the start again. Every other
            # edge to an earlier, nonconsecutive vertex would be a chord.
            interior = path[1:-1] if last else path[:-1]
            if any(n in incoming[node] or n in outgoing[node] for n in interior):
                continue
            if last:
                rings.append((*path, node))
            else:
                extend((*path, node))

    for node in net.nodes:
        if node.kind == "place":
            extend((node.id,))
    return sorted(rings)


def detect_short_cycles(net: Network) -> list[tuple[str, ...]]:
    return detect_return_cycles(net, 4)


def detect_templates(net: Network) -> list[Match]:
    """Return the templates that propose a layout relation (1–6)."""
    incoming, outgoing = _neighbors(net)
    matches = []
    for node in net.nodes:
        split, join = (3, 4) if node.kind == "place" else (5, 6)
        for number, neighbors in [(split, outgoing[node.id]), (join, incoming[node.id])]:
            if len(neighbors) >= 2:
                matches.append(Match(number, node.id, SameColumn(tuple(sorted(neighbors)))))

    # Cut outgoing split edges and incoming join edges. The remaining components
    # are disjoint paths in a DAG. No two branch interiors share a chain endpoint.
    successor = {a: b for a, b in net.arcs if len(outgoing[a]) == len(incoming[b]) == 1}
    has_previous = set(successor.values())
    for node in net.nodes:
        if node.id in has_previous:
            continue
        chain = [node.id]
        while chain[-1] in successor:
            chain.append(successor[chain[-1]])
        if len(chain) >= 3:
            number = 1 if node.kind == "place" else 2
            matches.append(Match(number, None, SameRow(tuple(chain))))
    return sorted(matches, key=lambda m: (m.template, m.center or "", m.relation.nodes))


def shared_place_loop(ring, incoming, outgoing):
    """Rotate a bounded ring to the unique place where outside flow enters and exits."""
    for offset in range(0, len(ring), 2):
        path = ring[offset:] + ring[:offset]
        anchor = path[0]
        if not (incoming[anchor] - set(path) and outgoing[anchor] - set(path)):
            continue
        if all(incoming[n] == {path[i-1]} and outgoing[n] == {path[(i+1) % len(path)]}
               for i,n in enumerate(path) if i):
            return path
    return ()
