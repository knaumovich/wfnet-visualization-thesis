import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from .constraints import parse_workflow_instructions
from .constrained import Result, constrained_layout, observed_templates, proposals
from .metrics import measure
from .cycle_layout import cycle_layout
from .layout import baseline_layout, rules_layout_with_report
from .network import parse_dot, validate
from .templates import detect_return_cycles
from .tikz import WRAPPER, fragment


def compile_pdf(directory):
    result = subprocess.run(
        ["pdflatex", "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error", "figure.tex"],
        cwd=directory, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, errors="replace", check=False,
    )
    if result.returncode:
        error = next((s for s in result.stdout.splitlines() if s.startswith("!")), "pdflatex failed")
        raise ValueError(error)


def publish(stage, output, names):
    """Install a completed render, restoring the previous files on a write failure."""
    backup = stage / "previous"
    backup.mkdir()
    saved = []
    installed = []
    try:
        for name in ("figure.tikz", "figure.tex", "figure.pdf", "figure.log", "result.json"):
            destination = output / name
            if destination.is_dir():
                raise IsADirectoryError(f"expected output file at {destination}")
            if destination.exists() or destination.is_symlink():
                destination.replace(backup / name)
                saved.append(name)
        for name in names:
            (stage / name).replace(output / name)
            installed.append(name)
    except OSError:
        for name in installed:
            (output / name).unlink()
        for name in saved:
            (backup / name).replace(output / name)
        raise


def read_workflow(dot_file):
    net = parse_dot(dot_file.read_text(encoding="utf-8"))
    source, _ = validate(net)
    return net, source


def inspect_cycles(dot_file, size=4):
    net, _ = read_workflow(dot_file)
    rings = detect_return_cycles(net, size)
    label = {2: "templates 13/14, two-node", 4: "templates 9/10, four-node",
             6: "templates 11/12, six-node"}[size]
    print(f"{dot_file.name}: {label} cycle candidates: {len(rings)}")
    for ring in rings:
        print("  " + " -> ".join(json.dumps(n, ensure_ascii=False) for n in (*ring, ring[0])))


def render(dot_file, output, pdf, mode="baseline", constraints=None, return_side=None, metrics=False):
    if return_side is not None and mode not in ("cycle", "constrained"):
        raise ValueError("--return-side requires --mode cycle or constrained")
    if constraints is not None and mode not in ("rules", "constrained"):
        raise ValueError("--constraints requires --mode rules or constrained")
    net, source = read_workflow(dot_file)
    reports = []
    result = None
    if mode in ("rules", "constrained"):
        instructions = []
        if constraints is not None:
            instructions = parse_workflow_instructions(constraints.read_text(encoding="utf-8"), net)
    if mode == "constrained":
        result = constrained_layout(net, instructions, return_side or "above", dot_file.name)
        layout = result.layout
        reports.extend(f"applied {i.describe()}: {i.text.strip()}" for i in instructions)
        for item in result.report["templates"]:
            reason = item["reason"] or ""
            reports.append(f'{item["status"]} template {item["template"]} {item["members"]} {reason}'.rstrip())
    elif mode == "rules":
        layout, decisions, diamonds = rules_layout_with_report(net, instructions)
        for diamond, reason in diamonds:
            branches = ", ".join(json.dumps(n) for n in diamond.branches)
            motif = (f"template {diamond.template}: split={json.dumps(diamond.split)}, "
                     f"branches=({branches}), join={json.dumps(diamond.join)}")
            print(f"detected {motif}")
            reports.append(f"skipped centering {motif} ({reason})" if reason else f"centered {motif}")
        for instruction in instructions:
            print(f"applied {instruction.describe()}: {instruction.text}")
        for decision in decisions:
            match = decision.match
            center = f" at {json.dumps(match.center)}" if match.center is not None else ""
            status = "skipped" if decision.reason else "applied"
            reason = f" ({decision.reason})" if decision.reason else ""
            relation = type(match.relation).__name__
            members = ", ".join(json.dumps(n) for n in match.relation.nodes)
            reports.append(f"{status} template {match.template}{center}: {relation}({members}){reason}")
    elif mode == "cycle":
        side = return_side or "above"
        layout, path = cycle_layout(net, side)
        reported_path = (*path, path[0]) if len(path) == 2 else path[:-1]
        forward = " -> ".join(json.dumps(n) for n in reported_path)
        upper, lower = {2: (14, 13), 4: (9, 10), 6: (11, 12)}[len(path)]
        number = upper if side == "above" else lower
        reports.append(f"applied template {number}: {forward}, return {json.dumps(path[-1])} {side}")
    else:
        layout = baseline_layout(net)
        if metrics:
            observations = observed_templates(net, layout)
            result = Result(layout, dict(schema_version=2, mode="baseline", source_model=dot_file.name,
                                         templates=observations, metrics=measure(layout, templates=observations)))
    for report in reports:
        print(report)
    drawing = "".join(f"% {report}\n" for report in reports) + fragment(net, source, layout)
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as directory:
        stage = Path(directory)
        (stage / "figure.tikz").write_text(drawing, encoding="utf-8")
        (stage / "figure.tex").write_text(WRAPPER, encoding="utf-8")
        error = None
        if pdf:
            try:
                compile_pdf(stage)
            except (ValueError, OSError) as exc:
                error = exc
        if error is not None and all((output / n).is_file() for n in ("figure.tex", "figure.tikz")):
            raise ValueError(f"PDF compilation failed; preserved previous output in {output}: {error}") from error
        names = ["figure.tikz", "figure.tex"]
        if result is not None and error is None:
            (stage / "result.json").write_text(json.dumps(result.report, indent=2, ensure_ascii=False) + "\n",
                                               encoding="utf-8")
            names.append("result.json")
        if pdf and error is None:
            names.append("figure.pdf")
        if error is not None and (stage / "figure.log").exists():
            names.append("figure.log")
        publish(stage, output, names)
        if error is not None:
            raise ValueError(f"exported TeX sources to {output}; PDF compilation failed: {error}") from error
    print(f"{dot_file.name}: {len(net.nodes)} nodes, {len(net.arcs)} arcs -> {output}")


def main():
    parser = argparse.ArgumentParser(prog="python3 -m wfnet")
    subcommands = parser.add_subparsers(dest="command", required=True)
    renderer = subcommands.add_parser("render", help="export a workflow net to TikZ")
    renderer.add_argument("dot_file", type=Path)
    renderer.add_argument("--out", type=Path, required=True)
    renderer.add_argument("--mode", choices=["baseline", "rules", "cycle", "constrained"], default="baseline")
    renderer.add_argument("--constraints", type=Path, metavar="PATH", help="UTF-8 Polish layout instructions for rules or constrained mode")
    renderer.add_argument("--return-side", choices=["above", "below"], help="cycle or constrained mode: draw the return above (default) or below")
    renderer.add_argument("--metrics", action="store_true", help="write baseline quality metrics to result.json")
    renderer.add_argument("--pdf", action="store_true", help="also compile figure.tex with pdflatex")
    inspector = subcommands.add_parser("inspect-cycles", help="list directed cycle candidates for templates 9–14")
    inspector.add_argument("dot_file", type=Path)
    inspector.add_argument("--nodes", type=int, choices=[2, 4, 6], default=4, help="ring size (default: 4)")
    loops = subcommands.add_parser("inspect-loops", help="list stable IDs for individual loop instructions")
    loops.add_argument("dot_file", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "inspect-loops":
            net, _ = read_workflow(args.dot_file)
            items = [dict(loop_id=p.loop_id, members=p.members, selectable=not p.reason, reason=p.reason or None)
                     for p in proposals(net, validate(net), "above") if p.loop_id]
            print(json.dumps(items, ensure_ascii=False, indent=2))
        elif args.command == "inspect-cycles":
            inspect_cycles(args.dot_file, args.nodes)
        else:
            render(args.dot_file, args.out, args.pdf, args.mode, args.constraints, args.return_side, args.metrics)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"wfnet: {exc}\n")


if __name__ == "__main__":
    main()
