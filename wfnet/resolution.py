"""Resolve mandatory geometry first, then Stage C's ordered preferences."""

from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter
from typing import Optional

from .constraints import Above, EqualHorizontalSpacing, VerticalOrder, HorizontalOrder, LeftOf, LoopSide, SameColumn, SameRow, validate_relation
from .templates import Match


@dataclass(frozen=True)
class Decision:
    match: Match
    reason: Optional[str] = None


@dataclass
class Placement:
    columns: list[tuple[str, ...]]
    rows: list[tuple[str, ...]]
    above: list[tuple[str, str]]
    left_of: list[tuple[str, str]]


class Contradiction(ValueError):
    pass


class LayoutLimitation(ValueError):
    pass


def membership(names, equalities):
    group = {name: name for name in names}
    for nodes in equalities:
        merging = {group[n] for n in nodes}
        representative = min(merging)
        group = {n: representative if r in merging else r for n, r in group.items()}
    return group


def groups_in_order(names, membership):
    groups = {}
    for n in dict.fromkeys(names):
        groups.setdefault(membership[n], []).append(n)
    return [tuple(g) for g in groups.values() if len(g) > 1]


def check_order(arcs, group):
    order = TopologicalSorter()
    for a, b in arcs:
        order.add(group[b], group[a])
    order.prepare()


def placement(net, relations, *, strict_forward=True):
    names = [n.id for n in net.nodes]
    for relation in relations:
        validate_relation(relation, names)
    row_sets = [r.nodes for r in relations if isinstance(r, SameRow)]
    rows = membership(names, row_sets)
    cols = membership(names, [r.nodes for r in relations if isinstance(r, SameColumn)])
    above = [pair for r in relations if isinstance(r, (Above, VerticalOrder))
             for pair in zip(r.nodes, r.nodes[1:])]
    try:
        check_order(above, rows)
    except CycleError:
        raise Contradiction("strict vertical order forms a cycle") from None

    left_of = [pair for r in relations if isinstance(r, (LeftOf, HorizontalOrder, EqualHorizontalSpacing))
               for pair in zip(r.nodes, r.nodes[1:])]
    try:
        check_order(left_of, cols)
    except CycleError:
        raise Contradiction("strict horizontal order forms a cycle after column grouping") from None

    locations = {}
    for n in names:
        cell = (rows[n], cols[n])
        if cell in locations:
            raise Contradiction(f"{locations[cell]!r} and {n!r} would occupy the same position")
        locations[cell] = n
    try:
        if strict_forward:
            check_order(net.arcs, cols)
    except CycleError:
        raise LayoutLimitation("merging these columns would prevent left-to-right arc order") from None

    # Preserve directed chain order for Stage C's median-Y tie breaker.
    row_order = [n for group in row_sets for n in group]
    return Placement(groups_in_order(names, cols), groups_in_order(row_order, rows), above, left_of)


def relevant_lines(net, instructions, preferences, failure):
    """Remove irrelevant instructions while keeping a witness of this failure."""
    witness = list(instructions)
    for instruction in reversed(instructions):
        trial = [i for i in witness if i != instruction]
        try:
            placement(net, [i.relation for i in trial] + preferences)
        except (Contradiction, LayoutLimitation) as error:
            if type(error) is type(failure) and str(error) == str(failure):
                witness = trial
    return ", ".join(i.describe() for i in witness)


def resolve(net, matches, instructions):
    try:
        check_order(net.arcs, {n.id: n.id for n in net.nodes})
    except CycleError:
        raise ValueError("rules mode requires an acyclic network; use --mode baseline for cycles") from None
    for i in instructions:
        if isinstance(i.relation, (LeftOf, HorizontalOrder, VerticalOrder, EqualHorizontalSpacing, LoopSide)):
            raise ValueError(f"{i.describe()}: use --mode constrained for this instruction")
    mandatory = [i.relation for i in instructions]
    try:
        plan = placement(net, mandatory)
    except (Contradiction, LayoutLimitation) as error:
        lines = relevant_lines(net, instructions, [], error)
        category = "contradictory user requirements" if isinstance(error, Contradiction) else "layout limitation"
        raise ValueError(f"{category}: {lines}: {error}") from None

    accepted = []
    decisions = []
    # detect_templates sorts by template number and center ID within each phase.
    for match in sorted(matches, key=lambda m: isinstance(m.relation, SameRow)):
        preferences = accepted + [match.relation]
        try:
            plan = placement(net, mandatory + preferences)
        except (Contradiction, LayoutLimitation) as error:
            lines = relevant_lines(net, instructions, preferences, error)
            reason = str(error) + (f"; required by {lines}" if lines else "")
            decisions.append(Decision(match, reason))
        else:
            accepted = preferences
            decisions.append(Decision(match))
    return plan, decisions
