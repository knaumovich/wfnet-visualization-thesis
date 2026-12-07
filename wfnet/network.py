import json
import subprocess
from dataclasses import dataclass


@dataclass(frozen=True)
class Node:
    id: str
    kind: str
    label: str


@dataclass
class Network:
    nodes: list[Node]
    arcs: list[tuple[str, str]]
    directed: bool = True


def graphviz(source, output_format, *options):
    result = subprocess.run(
        ["dot", *options, "-T" + output_format], input=source, capture_output=True,
        encoding="utf-8", check=False,
    )
    if result.returncode:
        raise ValueError(result.stderr.strip() or "Graphviz failed")
    return json.loads(result.stdout)


def parse_dot(source: str) -> Network:
    data = graphviz(source, "dot_json")
    names = {}
    nodes = []
    shapes = {"circle": "place", "square": "transition"}
    # Graphviz numbers subgraphs before the actual nodes.
    for obj in data.get("objects", [])[data.get("_subgraph_cnt", 0):]:
        name = obj["name"]
        shape = obj.get("shape")
        if shape not in shapes:
            raise ValueError(f"node {name!r} has unsupported shape {shape!r}")
        label = obj.get("label", r"\N")
        nodes.append(Node(name, shapes[shape], name if label == r"\N" else label))
        names[obj["_gvid"]] = name
    arcs = [(names[e["tail"]], names[e["head"]]) for e in data.get("edges", [])]
    return Network(nodes, arcs, data["directed"])


def reachable(start, adjacent):
    seen = {start}
    pending = [start]
    while pending:
        for node in adjacent[pending.pop()]:
            if node not in seen:
                seen.add(node)
                pending.append(node)
    return seen


def validate(net: Network) -> tuple[str, str]:
    if not net.directed:
        raise ValueError("expected a directed graph")
    kinds = {node.id: node.kind for node in net.nodes}
    outgoing = {name: [] for name in kinds}
    incoming = {name: [] for name in kinds}
    for tail, head in net.arcs:
        if tail not in kinds or head not in kinds:
            raise ValueError(f"arc {tail!r} -> {head!r} has an unknown endpoint")
        if kinds[tail] == kinds[head]:
            raise ValueError(f"arc {tail!r} -> {head!r} must connect a place and a transition")
        outgoing[tail].append(head)
        incoming[head].append(tail)

    def terminal(adjacent, role):
        candidates = [node for node, neighbors in adjacent.items() if not neighbors]
        if len(candidates) != 1 or kinds[candidates[0]] != "place":
            raise ValueError(f"expected exactly one {role}, a place; found {candidates!r}")
        return candidates[0]

    source = terminal(incoming, "source")
    sink = terminal(outgoing, "sink")
    for start, adjacent, message in [
        (source, outgoing, "unreachable from source"),
        (sink, incoming, "cannot reach sink"),
    ]:
        missing = kinds.keys() - reachable(start, adjacent)
        if missing:
            raise ValueError(f"{message}: {', '.join(sorted(missing))}")
    return source, sink
