"""Executable geometric requirements for one oriented template instance."""

from dataclasses import dataclass

from .layout import ALIGN_TOLERANCE, relation_holds


@dataclass(frozen=True)
class Proposal:
    template: int
    members: tuple
    relations: tuple
    chain: tuple = ()
    reason: str = ""
    loop: tuple = ()  # Anchor followed by loop interiors in directed order.

    loop_id: str = ""
    side: str = ""

    @property
    def orders(self):
        if self.template in (3, 5):
            return [(self.members[0], n) for n in self.members[1:]]
        if self.template in (4, 6):
            return [(n, self.members[0]) for n in self.members[1:]]
        if self.template in (7, 8):
            start, a, b, end = self.members
            return [(start, a, end), (start, b, end)]
        if self.template >= 15 and self.loop:
            return [self.chain, self.loop[:0:-1]]
        return [self.chain] if self.chain else []

    def checks(self, layout):
        boxes = layout.boxes
        checks = {f"{type(r).__name__} {r.nodes!r}": relation_holds(layout, r) for r in self.relations}
        for order in self.orders:
            checks[f"left to right {order!r}"] = all(
                boxes[b].center[0] - boxes[a].center[0] > ALIGN_TOLERANCE for a, b in zip(order, order[1:])
            )
        if self.template in (7, 8):
            start, a, b, end = self.members
            mid = (boxes[a].center[1] + boxes[b].center[1]) / 2
            checks["centered split and join"] = all(
                abs(boxes[n].center[1] - mid) <= ALIGN_TOLERANCE for n in (start, end)
            )
        if self.template in (13, 14) and self.loop:
            anchor, back = self.loop
            for tail, head, sign in ((anchor, back, 1), (back, anchor, -1)):
                routes = [r for r in layout.routes if (r.tail, r.head) == (tail, head)]
                checks[f"distinct port side {tail!r} to {head!r}"] = bool(routes) and all(
                    sign * (pt[0] - boxes[n].center[0]) > ALIGN_TOLERANCE
                    for r in routes
                    for n, pt in ((tail, r.points[0]), (head, r.points[-1]))
                )
        return checks


def outcome(proposal, layout, accepted=False, reason=None):
    checks = proposal.checks(layout)
    full = bool(checks) and all(checks.values())
    if accepted and not full:
        raise ValueError(f"template verification failed: {proposal.members} {checks}")
    return dict(
        **({"loop_id": proposal.loop_id, "side": proposal.side} if proposal.loop_id else {}),
        template=proposal.template,
        members=list(proposal.members),
        relations=[dict(type=type(r).__name__, nodes=list(r.nodes)) for r in proposal.relations],
        forward_chain=list(proposal.chain),
        proposed=not bool(proposal.reason),
        accepted=accepted,
        status="applied" if accepted else "skipped",
        reason=reason or proposal.reason or None,
        compliance="full" if full else "partial" if any(checks.values()) else "unmet",
        checks=checks,
    )
