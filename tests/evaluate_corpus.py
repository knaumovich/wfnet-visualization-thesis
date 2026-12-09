"""Reproduce the quality corpus from the repository root (see README)."""

import argparse
import json
import platform
import shutil
import subprocess
from collections import Counter
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from time import perf_counter

from corpus_scenarios import SCENARIOS
from drawing_checks import check_clearance_and_routing, read_tikz_geometry
from wfnet.__main__ import read_workflow, render
from wfnet.constrained import bind_instructions, observed_templates
from wfnet.constraints import parse_workflow_instructions
from wfnet.layout import relation_holds
from wfnet.metrics import FLATNESS, measure
from wfnet.validation import validate_drawing


def evaluate(path, net, mode, directory, instruction=None, pdf=False, side=None):
    start = perf_counter()
    render(path, directory, False, mode, instruction, side, metrics=True)
    elapsed = perf_counter() - start
    drawing = read_tikz_geometry(directory / "figure.tikz")
    assert set(drawing.boxes) == {n.id for n in net.nodes}
    assert Counter((r.tail, r.head) for r in drawing.routes) == Counter(net.arcs)
    report = json.loads((directory / "result.json").read_text())
    result = dict(status="ok", topology=True, seconds=elapsed, metrics=report["metrics"])
    try:
        validate_drawing(net, drawing)
    except ValueError as exc:
        if mode == "constrained":
            raise
        result.update(geometry=False, warning=str(exc))
    else:
        result["geometry"] = True
    if mode == "constrained":
        check_clearance_and_routing(net, drawing)
        if instruction:
            inputs = parse_workflow_instructions(instruction.read_text(), net)
            _, groups = bind_instructions(net, inputs, side or "above")
            assert all(relation_holds(drawing, i.relation) for group in groups for i in group)
        result["selected"] = report.get("selected")
    if pdf:
        # Keep compiled demonstrations separate from timing/readback artifacts.
        render(path, directory / "pdf", True, mode, instruction, side, metrics=True)
    return result


def settings(pdf, below):
    tex = None
    if pdf and shutil.which("pdflatex"):
        tex = subprocess.run(
            ["pdflatex", "--version"], capture_output=True, text=True, check=True
        ).stdout.splitlines()[0]
    return dict(
        pdflatex=tex,
        pdf=pdf,
        lower_side_runs=below,
        candidates=["original", "baseline_order", "baseline_columns"],
        score=[
            "-fully_satisfied_cycles",
            "crossing_pairs",
            "-fully_satisfied_templates",
            "backward",
            "length",
            "drawing_area",
        ],
        timing="seconds for parsing, layout, metrics, and text export; excludes readback and PDF",
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("build/quality/post"))
    parser.add_argument("--pdf", action="store_true")
    parser.add_argument("--below", action="store_true", help="also evaluate cyclic models with lower returns")
    parser.add_argument("--reference", type=Path, help="frozen pre-optimization corpus directory")
    args = parser.parse_args()
    if args.reference and args.reference.resolve() == args.out.resolve():
        parser.error("choose separate reference and output directories")
    archive = {}
    if args.reference:
        reference = json.loads((args.reference / "corpus.json").read_text())
        archive = {r["model"]: r["default"] for r in reference["models"]}
    rows = []
    failures = []
    for path in sorted(Path("modele_dot").glob("*.dot")):
        net, _ = read_workflow(path)
        sorter = TopologicalSorter()
        for a, b in net.arcs:
            sorter.add(b, a)
        try:
            sorter.prepare()
            cyclic = False
        except CycleError:
            cyclic = True
        directory = args.out / path.stem
        directory.mkdir(parents=True, exist_ok=True)
        phrase = SCENARIOS[path.stem[-2:]]
        instruction = directory / "instruction.txt"
        instruction.write_text(phrase + "\n", encoding="utf-8")
        places = sum(n.kind == "place" for n in net.nodes)
        row = dict(
            model=path.stem,
            cyclic=cyclic,
            places=places,
            transitions=len(net.nodes) - places,
            arcs=len(net.arcs),
            instruction=phrase,
        )
        if args.reference:
            old_dir = args.reference / path.stem / "default"
            old = read_tikz_geometry(old_dir / "figure.tikz")
            validate_drawing(net, old)
            observations = observed_templates(net, old)
            old_report = json.loads((old_dir / "result.json").read_text())
            row["previous"] = dict(
                archive[path.stem],
                metrics=measure(old, templates=observations, relaxed=old_report["relaxed_arcs"]),
                templates=observations,
            )
            row["previous"]["metrics"]["skipped"] = sum(
                t["status"] == "skipped" for t in old_report["templates"]
            )
        variants = ["baseline", "default", "instructed"]
        if args.below and cyclic:
            variants.append("below")
        for variant in variants:
            try:
                row[variant] = evaluate(
                    path,
                    net,
                    "baseline" if variant == "baseline" else "constrained",
                    directory / variant,
                    instruction if variant == "instructed" else None,
                    args.pdf,
                    "below" if variant == "below" else None,
                )
            except (ValueError, AssertionError, OSError) as exc:
                row[variant] = {"status": "failed", "error": repr(exc)}
                failures.append((path.stem, variant))
        rows.append(row)
    variants = ("baseline", "previous", "default", "instructed", "below")
    totals = {}
    for variant in variants:
        good = [r[variant] for r in rows if r.get(variant, {}).get("status") == "ok"]
        if good:
            totals[variant] = {
                k: sum(r["metrics"][k] for r in good)
                for k in (
                    "crossing_pairs",
                    "crossing_events",
                    "length",
                    "node_area",
                    "drawing_area",
                    "backward",
                    "vertical",
                    "requested",
                    "satisfied",
                    "detected",
                    "full",
                    "partial",
                    "unmet",
                    "skipped",
                )
            }
            totals[variant].update(success=len(good), seconds=sum(r["seconds"] for r in good))
    summary = dict(
        python=platform.python_version(),
        graphviz=subprocess.run(["dot", "-V"], capture_output=True, text=True, check=True).stderr.strip(),
        flatness_bp=FLATNESS,
        settings=settings(args.pdf, args.below),
        totals=totals,
        models=rows,
    )
    (args.out / "corpus.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    if failures:
        raise SystemExit(f"see corpus.json for failures: {failures}")


if __name__ == "__main__":
    main()
