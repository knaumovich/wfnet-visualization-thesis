"""Shared geometric relations and controlled Polish layout instructions."""

import csv
import json
import re
from dataclasses import dataclass
from typing import Union


@dataclass(frozen=True)
class SameRow:
    nodes: tuple[str, ...]


@dataclass(frozen=True)
class SameColumn:
    nodes: tuple[str, ...]


@dataclass(frozen=True)
class Above:
    nodes: tuple[str, str]  # Upper, lower.


@dataclass(frozen=True)
class LeftOf:
    nodes: tuple[str, str]  # Left, right.


@dataclass(frozen=True)
class HorizontalOrder:
    nodes: tuple[str, ...]


@dataclass(frozen=True)
class VerticalOrder:
    nodes: tuple[str, ...]  # Top to bottom.


@dataclass(frozen=True)
class EqualHorizontalSpacing:
    nodes: tuple[str, ...]  # Left to right, equal center-to-center distances.


@dataclass(frozen=True)
class LoopSide:
    loop_id: str
    side: str


Relation = Union[SameRow, SameColumn, Above, LeftOf, HorizontalOrder, VerticalOrder, EqualHorizontalSpacing]


def validate_relation(relation, known_ids):
    if type(relation) not in (Above, LeftOf, HorizontalOrder, VerticalOrder, EqualHorizontalSpacing, SameColumn, SameRow):
        raise ValueError(f"unsupported relation type: {type(relation).__name__}")
    nodes = relation.nodes
    if not isinstance(nodes, tuple) or len(nodes) < 2 or (isinstance(relation, (Above, LeftOf)) and len(nodes) != 2):
        raise ValueError(f"malformed {type(relation).__name__} operands: {nodes!r}")
    if isinstance(relation, EqualHorizontalSpacing) and len(nodes) < 3:
        raise ValueError("equal horizontal spacing requires at least three node IDs")
    for node in nodes:
        if not isinstance(node, str) or node not in known_ids:
            raise ValueError(f"unknown node ID {node!r}")


def describe(relation):
    if isinstance(relation, LoopSide):
        return f"LoopSide({relation.loop_id!r}, {relation.side!r})"
    members = ", ".join(json.dumps(n, ensure_ascii=False) for n in relation.nodes)
    return f"{type(relation).__name__}({members})"


@dataclass(frozen=True)
class Instruction:
    line: int
    text: str
    relation: Union[Relation, LoopSide]

    def describe(self):
        return f"line {self.line} {describe(self.relation)}"


ACTION_REFERENCE = re.compile(r'(?<!\S)[Aa]kcj[aęąi]\s+("(?:[^"\\]|\\.)*")')


def transition_labels(nodes):
    labels = {}
    for node in nodes:
        if node.kind == "transition":
            labels.setdefault(node.label, []).append(node.id)
    return labels


def resolve_action_operand(operand, labels):
    """Translate a quoted action reference; a bare operand retains its DOT ID."""
    reference = ACTION_REFERENCE.fullmatch(operand)
    if not reference:
        return operand
    try:
        label = json.loads(reference[1])
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid quoted action label: {reference[1]}") from exc
    matches = labels.get(label, ())
    if not matches:
        raise ValueError(f"unknown action label {label!r}")
    if len(matches) > 1:
        choices = ", ".join(repr(node) for node in sorted(matches))
        raise ValueError(f"ambiguous action label {label!r}; use a transition ID: {choices}")
    return matches[0]


def parse_workflow_instructions(text, net):
    return parse_instructions(text, (n.id for n in net.nodes), action_labels=transition_labels(net.nodes))


def parse_instructions(text, known_ids, *, action_labels=None):
    known_ids = set(known_ids)
    # Prefer exact operands, including IDs containing spaces, punctuation or
    # grammar words. Fall back to free text so an unknown ID gets its own error.
    names = sorted(known_ids, key=lambda n: (-len(n), n))
    operand = "(" + "|".join([re.escape(n) for n in names] + [".+?"]) + ")"
    # Match the two halves independently so every split at a grammar word
    # can be considered, even when that same word occurs inside a node ID.
    forms = []
    for prefix, connector, suffix, kind, reverse in (
        (r"Umieść\s+", "nad", "", Above, False),
        (r"Umieść\s+", "pod", "", Above, True),
        (r"Umieść\s+", "po lewej stronie", "", LeftOf, False),
        (r"Umieść\s+", "po prawej stronie", "", LeftOf, True),
        (r"Umieść\s+", "i", r"\s+w jednej kolumnie", SameColumn, False),
        (r"Umieść\s+", "i", r"\s+w jednym wierszu", SameRow, False),
        ("", "jest nad", "", Above, False),
        ("", "jest pod", "", Above, True),
        ("", "jest na lewo od", "", LeftOf, False),
        ("", "jest na prawo od", "", LeftOf, True),
    ):
        forms.append((re.compile(prefix + operand + r"\s+"),
                      re.compile(r"(?<=\s)" + connector + r"(?=\s)"),
                      re.compile(r"\s+" + operand + suffix), kind, reverse))
    return [Instruction(line, original, parse_sentence(original, line, forms, known_ids, action_labels))
            for line, original in enumerate(text.splitlines(), 1) if original.strip()]


def parse_sentence(original, line, forms, known_ids, action_labels):
    sentence = original.strip()
    # A period can belong to the ID itself. Try the literal sentence before
    # treating its last period as punctuation.
    candidates = dict.fromkeys((sentence, sentence.removesuffix(".").rstrip()))
    group_forms = {
        "W jednym wierszu": SameRow,
        "W jednej kolumnie": SameColumn,
        "Ułóż od lewej do prawej": HorizontalOrder,
        "Ułóż od góry do dołu": VerticalOrder,
        "Rozmieść w równych odstępach od lewej do prawej": EqualHorizontalSpacing,
    }
    prefix, separator, _ = sentence.partition(":")
    if separator and prefix in group_forms:
        error = "expected at least two comma-separated node IDs"
        for candidate in candidates:
            operands = candidate.partition(":")[2].strip()
            try:
                nodes = next(csv.reader([operands], skipinitialspace=True, strict=True))
                kind = group_forms[prefix]
                if kind in (SameRow, SameColumn):
                    nodes.sort()
                order = kind(tuple(nodes))
                validate_relation(order, known_ids)
            except (csv.Error, ValueError) as exc:
                error = str(exc)
            else:
                return order
        raise ValueError(f"line {line}: {original!r}: {error}")
    loop = re.fullmatch(r"Umieść powrót pętli (loop/\S+) (nad|pod) ścieżką\.?", sentence)
    if loop:
        return LoopSide(loop[1], "above" if loop[2] == "nad" else "below")
    unknown = None
    label_error = None
    for candidate in candidates:
        meanings = set()
        # A directional keyword inside a quoted label is part of the operand.
        quoted = [m.span() for m in ACTION_REFERENCE.finditer(candidate)] if action_labels is not None else []
        for left, connector, right, kind, reverse in forms:
            for split in connector.finditer(candidate):
                if kind in (Above, LeftOf) and any(a < split.start() < b for a, b in quoted):
                    continue
                first = left.fullmatch(candidate, 0, split.start())
                second = right.fullmatch(candidate, split.end())
                if not first or not second:
                    continue
                a, b = first[1], second[1]
                if action_labels is not None and kind in (Above, LeftOf):
                    try:
                        a = resolve_action_operand(a, action_labels)
                        b = resolve_action_operand(b, action_labels)
                    except ValueError as exc:
                        label_error = str(exc)
                        continue
                if a not in known_ids or b not in known_ids:
                    unknown = a if a not in known_ids else b
                    continue
                pair = (b, a) if reverse else (a, b)
                if kind in (SameRow, SameColumn):
                    pair = tuple(sorted(pair))
                meanings.add(kind(pair))
        if len(meanings) > 1:
            choices = " or ".join(sorted(describe(r) for r in meanings))
            raise ValueError(f"line {line}: ambiguous instruction {original!r}: {choices}; "
                             "rewrite with a colon and comma-separated IDs")
        if meanings:
            return meanings.pop()
    if label_error:
        raise ValueError(f"line {line}: {label_error}: {original!r}")
    if unknown is not None:
        raise ValueError(f"line {line}: unknown node ID {unknown!r}: {original!r}")
    raise ValueError(f"line {line}: unsupported wording {original!r}; example: Umieść A nad B.")
