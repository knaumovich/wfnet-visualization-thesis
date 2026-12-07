"""Detect layout preferences and exact diamonds in the validated topology."""

from dataclasses import dataclass
from typing import Optional, Union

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
