from collections import Counter
from pathlib import Path

import pytest

from wfnet.network import parse_dot, validate

DATA = Path(__file__).resolve().parents[1] / "modele_dot"


@pytest.fixture
def model02_arcs():
    # Each pair is (tail, head), transcribed from modele_dot/model02.dot.
    return [
        ("p0", "t1"), ("p0", "t2"),
        ("p1", "t3"), ("p1", "t4"),
        ("p2", "t5"), ("p3", "t6"),
        ("t1", "p1"), ("t2", "p2"),
        ("t3", "p3"), ("t4", "p3"),
        ("t5", "p4"), ("t6", "p4"),
    ]


def test_model02_matches_source(model02_arcs):
    net = parse_dot((DATA / "model02.dot").read_text(encoding="utf-8"))
    assert {n.id: n.label for n in net.nodes if n.kind == "place"} == {
        "p0": "p0", "p1": "p1", "p2": "p2", "p3": "p3", "p4": "p4",
    }
    assert {n.id: n.label for n in net.nodes if n.kind == "transition"} == {
        "t1": "a", "t2": "b", "t3": "c", "t4": "d", "t5": "e", "t6": "f",
    }
    assert len(net.nodes) == 11
    assert Counter(net.arcs) == Counter(model02_arcs)
    assert validate(net) == ("p0", "p4")
