import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from .constraints import parse_instructions
from .layout import baseline_layout, rules_layout_with_report
from .network import parse_dot, validate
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
        for name in ("figure.tikz", "figure.tex", "figure.pdf", "figure.log"):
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


def render(dot_file, output, pdf, mode="baseline", constraints=None):
    if constraints is not None and mode != "rules":
        raise ValueError("--constraints requires --mode rules")
    net = parse_dot(dot_file.read_text(encoding="utf-8"))
    source, _ = validate(net)
    reports = []
    if mode == "rules":
        instructions = []
        if constraints is not None:
            instructions = parse_instructions(constraints.read_text(encoding="utf-8"), {n.id for n in net.nodes})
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
    else:
        layout = baseline_layout(net)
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
    renderer.add_argument("--mode", choices=["baseline", "rules"], default="baseline")
    renderer.add_argument("--constraints", type=Path, metavar="PATH", help="UTF-8 Polish layout instructions for rules mode")
    renderer.add_argument("--pdf", action="store_true", help="also compile figure.tex with pdflatex")
    args = parser.parse_args()
    try:
        render(args.dot_file, args.out, args.pdf, args.mode, args.constraints)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"wfnet: {exc}\n")


if __name__ == "__main__":
    main()
