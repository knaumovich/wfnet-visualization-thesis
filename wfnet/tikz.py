import json
import re

from .layout import Layout
from .network import Network


WRAPPER = r"""\documentclass[border=4pt]{standalone}
\usepackage[utf8]{inputenc}
\usepackage{tikz}
\usetikzlibrary{arrows.meta}
\tikzset{
  place/.style={circle,draw,fill=white,line width=1.75pt,inner sep=0pt,minimum size=40pt},
  trans/.style={rectangle,draw,fill=white,line width=1.75pt,inner sep=0pt,minimum size=32pt},
  arc/.style={line width=1.75pt,-{Latex[round,length=7pt,width=5.5pt]}},
  token/.style={circle,fill=black,inner sep=0pt,minimum size=5pt}
}
\begin{document}
\begin{tikzpicture}[font=\large,label distance=1pt]
\input{figure.tikz}
\end{tikzpicture}
\end{document}
"""

ESCAPES = str.maketrans({
    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$",
    "&": r"\&", "#": r"\#", "%": r"\%", "_": r"\_",
    "^": r"\textasciicircum{}", "~": r"\textasciitilde{}",
})


def identifier(text):
    match = re.fullmatch(r"([pt])([0-9]+)", text)
    if match:
        return f"${match[1]}_{{{match[2]}}}$"
    return text.translate(ESCAPES)


def coord(point):
    return f"({point[0]:.3f}bp,{point[1]:.3f}bp)"


def labels_below(layout):
    """Keep the default upper label unless an incident arc crowds that side."""
    above, below = set(), set()
    for route in layout.routes:
        for name, (x, y) in [(route.tail, route.points[0]), (route.head, route.points[-1])]:
            box = layout.boxes[name]
            cx, cy = box.center
            # Inspect attachments in the central half of the top/bottom border.
            if abs(x - cx) < box.width / 4 and abs(y - cy) > box.height / 3:
                occupied = above if y > cy else below
                occupied.add(name)
    return above - below


def fragment(net: Network, source: str, layout: Layout) -> str:
    lines = []
    # Draw edges first so the node strokes cover their clipped ends.
    for route in layout.routes:
        lines.append(f"% arc {json.dumps(route.tail)} -> {json.dumps(route.head)}")
        points = route.points
        path = [r"\draw[arc] " + coord(points[0])]
        for i in range(1, len(points), 3):
            a, b, end = (coord(p) for p in points[i:i + 3])
            path.append(f".. controls {a} and {b} .. {end}")
        lines.append(" ".join(path) + ";")

    below = labels_below(layout)
    for i, node in enumerate(net.nodes):
        box = layout.boxes[node.id]
        if node.kind == "place":
            style, label, inside = "place", identifier(node.label), ""
        else:
            style = "trans"
            label = r"\bfseries " + node.label.translate(ESCAPES)
            inside = identifier(node.id)
        side = layout.label_sides.get(node.id, "below" if node.id in below else "above")
        size = f"minimum width={box.width:.3f}bp,minimum height={box.height:.3f}bp"
        lines.append(f"% node {json.dumps(node.id)}")
        lines.append(
            rf"\node[{style},{size},label={{{side}:{{{label}}}}}] (n{i}) "
            rf"at {coord(box.center)} {{{inside}}};"
        )
        if node.id == source:
            lines.append(rf"\node[token] at (n{i}.center) {{}};")
    return "\n".join(lines) + "\n"
