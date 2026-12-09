"""Redistribute ranked columns without changing their order or narrowing a lane."""

from itertools import accumulate
from math import sqrt

from .resolution import LayoutLimitation


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def equalize_columns(x, groups):
    """Solve equalities on consecutive column widths for a fixed rank order.

    Each midpoint gives a homogeneous linear equation on widths. Project onto
    their common null space, then find a positive solution by alternating that
    projection with positive lower bounds. A uniform dilation restores all
    original minimum widths without changing the solved ratios.
    """
    columns = sorted(set(x.values()))
    index = {value: i for i, value in enumerate(columns)}
    widths = [b - a for a, b in zip(columns, columns[1:])]
    basis = []
    for group in groups:
        ranks = [index[x[n]] for n in group]
        if any(a >= b for a, b in zip(ranks, ranks[1:])):
            raise LayoutLimitation("equal spacing requires distinct, increasing columns")
        for a, b, c in zip(ranks, ranks[1:], ranks[2:]):
            # Distance(a,b) - distance(b,c) = 0.
            row = [0.0] * len(widths)
            row[a:b] = [1.0] * (b - a)
            row[b:c] = [-1.0] * (c - b)
            for unit in basis:
                weight = dot(row, unit)
                row = [v - weight * u for v, u in zip(row, unit)]
            norm = sqrt(dot(row, row))
            if norm > 1e-10:
                basis.append([v / norm for v in row])

    trial = widths.copy()
    for _ in range(256):
        for unit in basis:
            weight = dot(trial, unit)
            trial = [v - weight * u for v, u in zip(trial, unit)]
        # A positive vector can be scaled to any minimum clearance. Require
        # a margin before scaling to avoid near-singular, enormous drawings.
        if all(v >= w / 4 for v, w in zip(trial, widths)):
            scale = max(1.0, max(w / v for w, v in zip(widths, trial)))
            coordinates = list(accumulate((scale * v for v in trial), initial=columns[0]))
            return {n: coordinates[index[value]] for n, value in x.items()}
        trial = [max(v, w) for v, w in zip(trial, widths)]
    raise LayoutLimitation("could not realize equal horizontal spacing in this column order")
