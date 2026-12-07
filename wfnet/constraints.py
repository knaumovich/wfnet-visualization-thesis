"""Shared geometric relations and the four supported Polish instruction forms."""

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


Relation = Union[SameRow, SameColumn, Above]


def describe(relation):
    members = ", ".join(json.dumps(n, ensure_ascii=False) for n in relation.nodes)
    return f"{type(relation).__name__}({members})"


@dataclass(frozen=True)
class Instruction:
    line: int
    text: str
    relation: Relation

    def describe(self):
        return f"line {self.line} {describe(self.relation)}"


def parse_instructions(text, known_ids):
    known_ids = set(known_ids)
    # Prefer exact operands, including IDs containing spaces, punctuation or
    # grammar words. Fall back to free text so an unknown ID gets its own error.
    names = sorted(known_ids, key=lambda n: (-len(n), n))
    operand = "(" + "|".join([re.escape(n) for n in names] + [".+?"]) + ")"
    forms = [
        (re.compile(rf"Umieść\s+{operand}\s+(nad|pod)\s+{operand}"), Above),
        (re.compile(rf"Umieść\s+{operand}\s+i\s+{operand}\s+w jednej kolumnie"), SameColumn),
        (re.compile(rf"Umieść\s+{operand}\s+i\s+{operand}\s+w jednym wierszu"), SameRow),
    ]
    return [Instruction(line, original, parse_sentence(original, line, forms, known_ids))
            for line, original in enumerate(text.splitlines(), 1) if original.strip()]


def parse_sentence(original, line, forms, known_ids):
    sentence = original.strip()
    # A period can belong to the ID itself. Try the literal sentence before
    # treating its last period as punctuation.
    candidates = dict.fromkeys((sentence, sentence.removesuffix(".").rstrip()))
    unknown = None
    for pattern, kind in forms:
        for candidate in candidates:
            match = pattern.fullmatch(candidate)
            if not match:
                continue
            if kind is Above:
                a, direction, b = match.groups()
                pair = (a, b) if direction == "nad" else (b, a)
            else:
                a, b = match.groups()
                pair = tuple(sorted((a, b)))
            unknown = next((n for n in (a, b) if n not in known_ids), None)
            if unknown is None:
                return kind(pair)
    if unknown is not None:
        raise ValueError(f"line {line}: unknown node ID {unknown!r}")
    raise ValueError(f"line {line}: unsupported wording {original!r}; example: Umieść A nad B.")
