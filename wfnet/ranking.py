"""Acyclic column precedence for placement only. Original arcs are never mutated."""

from dataclasses import dataclass
from graphlib import TopologicalSorter
from typing import Optional

from .network import reachable
from .resolution import membership


@dataclass
class Ranking:
    levels: dict
    relaxed: list
    spaced_x: Optional[dict[str, float]] = None


def rank(net, plan, returns=(), chains=(), arc_order=None):
    names = sorted(n.id for n in net.nodes)
    group = membership(names, plan.columns)
    successors = {g: set() for g in sorted(set(group.values()))}
    relaxed = []

    def insert(a, b):
        left, right = group[a], group[b]
        if left in reachable(right, successors):
            return False
        successors[left].add(right)
        return True

    # An applied forward chain has strict internal order, unlike a user's SameRow.
    for chain in [*plan.left_of, *chains]:
        for a, b in zip(chain, chain[1:]):
            if not insert(a, b):
                raise ValueError(f"forward chain order conflicts at {a!r} -> {b!r}")
    for a, b in (sorted(net.arcs) if arc_order is None else arc_order):
        if (a, b) in returns:
            reason = "incident to locally oriented return"
        elif insert(a, b):
            continue
        else:
            reason = "merged column" if group[a] == group[b] else "column precedence cycle"
        relaxed.append(dict(tail=a, head=b, reason=reason))

    predecessors = {g: set() for g in successors}
    for left, targets in successors.items():
        for right in sorted(targets):
            predecessors[right].add(left)
    # A stable topological order also breaks incidental ties between nodes
    # sharing a row. These extra edges never reach the spline router.
    order = TopologicalSorter({g: sorted(p) for g, p in predecessors.items()}).static_order()
    index = {g: i for i, g in enumerate(order)}
    for row in plan.rows:
        groups = sorted({group[n] for n in row}, key=index.get)
        for a, b in zip(groups, groups[1:]):
            predecessors[b].add(a)
    levels = {}
    for g in index:
        levels[g] = max((levels[p] + 1 for p in predecessors[g]), default=0)
    return Ranking({n: levels[group[n]] for n in names}, relaxed)
