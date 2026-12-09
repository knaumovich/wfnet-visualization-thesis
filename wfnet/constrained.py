"""Common constrained placement for validated acyclic and cyclic workflow nets."""

from dataclasses import dataclass, replace

from .constraints import Above, EqualHorizontalSpacing, LoopSide, SameColumn, SameRow, validate_relation
from .cycle_layout import orientations, reciprocal_ports
from .layout import Layout, align_rows, graphviz_layout, is_centered, relation_holds, try_center
from .compliance import Proposal, outcome
from .metrics import measure
from .network import validate
from .ranking import Ranking, rank
from .resolution import Contradiction, placement
from .templates import _neighbors, detect_diamonds, detect_return_cycles, detect_templates, loop_identifier, shared_place_loop
from .validation import validate_drawing
from .spacing import equalize_columns


def through_row(anchor, incoming, outgoing, excluded):
    # All choices are real directed arcs. Pick one deterministic through path
    # when the larger workflow branches at the shared place.
    for left in sorted(incoming[anchor] - excluded):
        for right in sorted(outgoing[anchor] - excluded):
            if left != right:
                return (left, anchor, right)
    return ()


def ring_proposal(net, terminals, ring, loop, side, incoming, outgoing, interiors):
    size = len(ring)
    if loop or size == 2:
        number = {2:14, 4:15, 6:17}[size]
        if side == "below":
            number += -1 if size == 2 else 1
        anchor = loop[0] if loop else ring[0]
        row = through_row(anchor, incoming, outgoing, interiors.get(anchor, set()))
        if not row or not loop:
            return Proposal(number, ring, (), reason="no isolated loop and distinct through path")
        upper_row = loop[:0:-1]  # Left to right, against the directed loop sequence.
        middle = len(upper_row) // 2
        vertical = (upper_row[middle], anchor) if side == "above" else (anchor, upper_row[middle])
        relations = [SameRow(row), Above(vertical), SameColumn((anchor, upper_row[middle]))]
        if size > 2:
            relations += [SameRow(upper_row), SameColumn((row[0], upper_row[middle-1])),
                          SameColumn((row[-1], upper_row[middle+1]))]
        return Proposal(number, row + loop[1:], tuple(relations), row, loop=loop)
    number = (9 if size == 4 else 11) + (side == "below")
    choices = orientations(net, ring, terminals)
    if len(choices) != 1:
        return Proposal(number, ring, (), reason=f"{len(choices)} viable return orientations")
    path, = choices
    row, back = path[:-1], path[-1]
    middle = row[len(row) // 2]
    vertical = (back, middle) if side == "above" else (middle, back)
    relations = (SameRow(row), SameColumn((middle, back)), Above(vertical))
    return Proposal(number, path, relations, row)


def proposals(net, terminals, side, loop_sides=None):
    proposals = []
    incoming, outgoing = _neighbors(net)
    rings = [ring for size in (2, 4, 6) for ring in detect_return_cycles(net, size)]
    loops = {ring: shared_place_loop(ring, incoming, outgoing) for ring in rings}
    interiors = {}
    for loop in loops.values():
        if loop:
            interiors.setdefault(loop[0], set()).update(loop[1:])
    for ring in rings:
        key = loop_identifier(ring)
        local_side = loop_sides.get(key, side) if loop_sides else side
        p = ring_proposal(net, terminals, ring, loops[ring], local_side, incoming, outgoing, interiors)
        proposals.append(replace(p, loop_id=key, side=local_side))
    matches = sorted(detect_templates(net), key=lambda m: isinstance(m.relation, SameRow))
    for m in matches:
        chain = m.relation.nodes if isinstance(m.relation, SameRow) else ()
        members = ((m.center,) if m.center is not None else ()) + m.relation.nodes
        proposals.append(Proposal(m.template, members, (m.relation,), chain))
    return proposals


def diamond_proposal(d):
    return Proposal(d.template, (d.split, *d.branches, d.join), (SameColumn(d.branches),))


def observed_templates(net, layout, side="above"):
    """Assess reference geometry on an existing drawing without applying preferences."""
    candidates = proposals(net, validate(net), side)
    candidates.extend(diamond_proposal(d) for d in detect_diamonds(net))
    observations = []
    for p in candidates:
        item = outcome(p, layout)
        item.update(status="observed", proposed=False)
        observations.append(item)
    return observations


def relation_data(r):
    if isinstance(r, LoopSide):
        return {"type": "LoopSide", "loop_id": r.loop_id, "side": r.side}
    return {"type": type(r).__name__, "nodes": list(r.nodes)}


def verify(layout, instructions, applied, diamonds):
    for i in instructions:
        if not relation_holds(layout, i.relation):
            raise ValueError(f"mandatory geometry failed: {i.describe()} {i.text!r}")
    for p in applied:
        if not all(p.checks(layout).values()):
            raise ValueError(f"geometry failed for template {p.template} {p.members}")
    for d in diamonds:
        x = layout.boxes[d.branches[0]].center[0]
        if not layout.boxes[d.split].center[0] < x < layout.boxes[d.join].center[0]:
            raise ValueError(f"diamond cannot progress forward at {d.split!r}")
        if not is_centered(layout.boxes, d) or not relation_holds(layout, SameColumn(d.branches)):
            raise ValueError(f"diamond geometry failed at {d.split!r}")


@dataclass
class Result:
    layout: Layout
    report: dict


def seed_ranking(net, seed, plan, orders):
    x = {name: box.center[0] for name, box in seed.boxes.items()}
    for column in plan.columns:
        if len({x[n] for n in column}) != 1:
            raise ValueError(f"baseline columns separate {column}")
    for row in plan.rows:
        if len({x[n] for n in row}) != len(row):
            raise ValueError(f"baseline column tie in row {row}")
    for order in [*plan.left_of, *orders]:
        if any(x[a] >= x[b] for a,b in zip(order, order[1:])):
            raise ValueError(f"baseline columns reverse or tie {order}")
    relaxed = [dict(tail=a, head=b, reason="retained baseline columns") for a,b in sorted(net.arcs) if x[a] >= x[b]]
    columns = {v:k for k,v in enumerate(sorted(set(x.values())))}
    return Ranking({n:columns[v] for n,v in x.items()}, relaxed)


def resolve_proposals(net, candidates, instructions, context, rank_plan):
    relations = [i.relation for i in instructions]
    returns = set()
    try:
        plan = placement(net, relations, strict_forward=False)
    except Contradiction as exc:
        raise Contradiction(f"contradictory user requirements: {context}: {exc}") from exc
    ranking = rank_plan(plan, returns, [])
    applied, decisions, chains = [], [], []
    for p in candidates:
        reason = p.reason
        if not reason:
            trial_relations = relations + list(p.relations)
            trial_chains = chains + p.orders
            try:
                trial = placement(net, trial_relations, strict_forward=False)
                trial_returns = returns
                if 9 <= p.template <= 12:
                    back = p.members[-1]
                    trial_returns = returns | {(p.chain[-1], back), (back, p.chain[0])}
                elif p.loop:
                    trial_returns = returns | set(zip(p.loop, (*p.loop[1:], p.loop[0])))
                trial_rank = rank_plan(trial, trial_returns, trial_chains)
                if len(trial_rank.relaxed) > len(ranking.relaxed) + len(trial_returns - returns):
                    raise ValueError("would relax additional forward arc preferences")
            except ValueError as exc:
                reason = str(exc) + (f"; with {context}" if instructions else "")
            else:
                plan, ranking, chains, relations = trial, trial_rank, trial_chains, trial_relations
                returns = trial_returns
                applied.append(p)
        decisions.append((p, not reason, reason))

    return plan, ranking, relations, applied, decisions


def route_plan(net, plan, ranking, relations, applied, instructions, context, seed, fixed_x):
    stride = max(b.width for b in seed.boxes.values()) + 64
    warnings = []
    # Reserve the open side of a local motif where compatible with the
    # already accepted relations. This is optional branch clearance.
    for p in applied:
        if not 9 <= p.template <= 12:
            continue
        middle = p.chain[len(p.chain) // 2]
        low, high = (ranking.levels[n] for n in (p.chain[0], p.chain[-1]))
        for n in sorted(seed.boxes.keys() - set(p.members)):
            if not low <= ranking.levels[n] <= high:
                continue
            pair = (middle, n) if p.side == "above" else (n, middle)
            trial = relations + [Above(pair)]
            try:
                plan = placement(net, trial, strict_forward=False)
            except Contradiction as exc:
                warnings.append(f"skipped optional lane clearance {pair}: {exc}")
            else:
                relations = trial
    ports = {}
    label_sides = {}
    for p in applied:
        if p.template in (13, 14):
            anchor, back = p.loop
            ports.update(reciprocal_ports(anchor, back, p.side))
            label_sides.update({back:p.side, anchor:"below" if p.side == "above" else "above"})
    x = ranking.spaced_x or {n: b.center[0] if fixed_x else ranking.levels[n]*stride for n,b in seed.boxes.items()}
    for scale in (1, 1.25, 1.6, 2):
        boxes = {n: replace(b, center=(x[n]*scale, b.center[1]*scale))
                 for n, b in seed.boxes.items()}
        centers = align_rows(boxes, plan.rows, plan.above)
        try:
            layout = graphviz_layout(net, positions=centers, ports=ports)
            layout.label_sides.update(label_sides)
            verify(layout, instructions, applied, ())
            validate_drawing(net, layout)
        except ValueError as exc:
            warnings.append(f"routing/validation at spacing {scale}: {exc}")
        else:
            break
    else:
        raise ValueError(f"routing/validation failure: {warnings}; {context}")

    return layout, warnings


def bind_instructions(net, instructions, return_side):
    terminals = validate(net)
    names = {node.id for node in net.nodes}
    sides = {}
    for i in instructions:
        r = i.relation
        try:
            if isinstance(r, LoopSide):
                if not isinstance(r.loop_id, str) or r.side not in ("above", "below"):
                    raise ValueError(f"invalid loop selection {r!r}")
                previous = sides.get(r.loop_id)
                if previous and previous.relation.side != r.side:
                    raise Contradiction(f"contradictory loop sides: {previous.describe()} {previous.text!r} and {i.describe()} {i.text!r}")
                sides[r.loop_id] = i
            else:
                validate_relation(r, names)
        except Contradiction:
            raise
        except ValueError as exc:
            raise ValueError(f"line {i.line}: {i.text!r}: {exc}") from exc
    candidates = proposals(net, terminals, return_side, {k:i.relation.side for k,i in sides.items()})
    by_id = {p.loop_id:p for p in candidates if p.loop_id}
    groups = []
    for i in instructions:
        if not isinstance(i.relation, LoopSide):
            groups.append((i,))
            continue
        p = by_id.get(i.relation.loop_id)
        if p is None or p.reason:
            reason = "unknown loop ID" if p is None else p.reason
            raise ValueError(f"{i.describe()} {i.text!r}: {reason}")
        # A local side is mandatory even when other template preferences lose.
        # Compare every return node with every forward-row node.
        returning = p.loop[1:] if p.loop else (p.members[-1],)
        groups.append(tuple(replace(i, relation=Above((back, forward) if p.side == "above" else (forward, back)))
                            for back in returning for forward in p.chain))
    return candidates, groups


def constrained_layout(net, instructions=(), return_side="above", source_model=None):
    if return_side not in ("above", "below"):
        raise ValueError("return_side must be above or below")
    instructions = tuple(instructions)
    candidates, groups = bind_instructions(net, instructions, return_side)
    geometry = tuple(i for group in groups for i in group)
    context = ", ".join(f"{i.describe()} {i.text!r}" for i in instructions)
    seed = graphviz_layout(net)
    preferred = sorted(net.arcs, key=lambda arc: (
        seed.boxes[arc[0]].center[0] >= seed.boxes[arc[1]].center[0],
        abs(seed.boxes[arc[0]].center[0]-seed.boxes[arc[1]].center[0]), arc))
    spacing = [i.relation for i in geometry if isinstance(i.relation, EqualHorizontalSpacing)]
    stride = max(b.width for b in seed.boxes.values()) + 64
    alternatives = {}
    valid = []
    for strategy in ("original", "baseline_order", "baseline_columns"):
        def rank_plan(plan, returns, chains):
            if strategy == "baseline_columns":
                if any(not relation_holds(seed, r) for r in spacing):
                    raise ValueError("fixed baseline columns do not meet the mandatory spacing")
                return seed_ranking(net, seed, plan, chains)
            ranking = rank(net, plan, returns, chains, preferred if strategy == "baseline_order" else None)
            if spacing:
                x = {n:level*stride for n, level in ranking.levels.items()}
                ranking.spaced_x = equalize_columns(x, [r.nodes for r in spacing])
            return ranking

        try:
            result = candidate_layout(net, geometry, source_model, candidates, context,
                                      seed, rank_plan, strategy == "baseline_columns")
        except Contradiction:
            raise
        except ValueError as exc:
            alternatives[strategy] = {"error": str(exc)}
            continue
        # Final validation has checked every expanded relation. Account for
        # multi-node return geometry as one original instruction.
        reports = []
        for instruction, group in zip(instructions, groups):
            item = dict(line=instruction.line, text=instruction.text, relation=relation_data(instruction.relation),
                        satisfied=all(relation_holds(result.layout, g.relation) for g in group))
            if isinstance(instruction.relation, LoopSide):
                item["resolved"] = [relation_data(g.relation) for g in group]
            reports.append(item)
        result.report["constraints"] = reports
        satisfied = sum(item["satisfied"] for item in reports)
        result.report["metrics"].update(requested=len(reports), satisfied=satisfied, violated=len(reports)-satisfied,
                                        satisfaction_rate=satisfied/len(reports) if reports else None)
        metrics = result.report["metrics"]
        cycles = sum(t["template"] >= 9 and t["compliance"] == "full" for t in result.report["templates"])
        score = (-cycles, metrics["crossing_pairs"], -metrics["full"], metrics["backward"],
                 metrics["length"], metrics["drawing_area"])
        alternatives[strategy] = dict(metrics=metrics, score=list(score))
        valid.append((score, strategy, result))
    if not valid:
        raise ValueError(f"layout limitation: no validated candidate: {alternatives}; {context}")
    _, selected, result = min(valid, key=lambda entry: entry[0])
    result.report.update(selected=selected, alternatives=alternatives)
    return result


def candidate_layout(net, instructions, source_model, candidates, context, seed, rank_plan, fixed_x):
    plan, ranking, relations, applied, decisions = resolve_proposals(net, candidates, instructions, context, rank_plan)
    layout, warnings = route_plan(net, plan, ranking, relations, applied, instructions, context, seed, fixed_x)
    centered = []
    for d in detect_diamonds(net):
        trial, reason = try_center(net, layout, d, plan, (), instructions, centered)
        if reason is None:
            try:
                verify(trial, instructions, applied, centered + [d])
                validate_drawing(net, trial)
            except ValueError as exc:
                reason = str(exc)
            else:
                layout = trial
                centered.append(d)
        decisions.append((diamond_proposal(d), reason is None, reason))
    decisions = [outcome(p, layout, ok, reason) for p, ok, reason in decisions]
    for priority, decision in enumerate(decisions):
        decision["priority"] = priority
    report = dict(schema_version=2, mode="constrained", source_model=source_model,
                  node_count=len(net.nodes), arc_count=len(net.arcs),
                  templates=decisions, relaxed_arcs=ranking.relaxed,
                  validation=dict(topology=True, geometry=True, sampled_clearance=True,
                                  mandatory_relations=True, applied_templates=True), warnings=warnings)
    report["metrics"] = measure(layout, instructions, decisions, ranking.relaxed)
    return Result(layout, report)
