# WF-net to TikZ exporter

Run from the project root. The exporter uses Python 3.9+ and Graphviz `dot` with the `dot_json` and `json` output formats. PDF output also requires `pdflatex`, the `standalone` document class and TikZ with `arrows.meta`. Tests use pytest.

## Unified constrained layout

Use `constrained` for new layout work on cyclic and acyclic WF-nets. Omitting `--mode` still selects the baseline control. The original `rules`, `cycle` and `inspect-cycles` examples below remain available.

```bash
python3 -m wfnet render modele_dot/model02.dot --mode constrained --constraints examples/t3_above.txt --out build/demo02 --pdf
python3 -m wfnet render modele_dot/model05.dot --mode constrained --return-side below --constraints examples/cycle_constraints.txt --out build/demo05 --pdf
python3 -m wfnet render modele_dot/model51.dot --mode constrained --out build/demo51
```

The Python entry point is `wfnet.constrained.constrained_layout(net, instructions=(), return_side="above")`. It returns a layout and a structured report. Instructions from the Polish parser retain their source lines. Vertical order uses 36 bp of shape-boundary clearance and alignment uses 0.01 bp tolerance.

The engine merges mandatory row and column groups first. It tries local returns and shared-place loops, sibling columns and forward chains in deterministic order. The unified pipeline covers the eighteen reference templates. Each detected instance has an explicit geometry check and placement decision. It attempts diamond symmetry after placement. Each accepted ring gets a local upper or lower return lane. The side flag supplies the same soft preference to each candidate. Incompatible user geometry causes a recorded template skip. An independent ranking graph allows vertical and backward original arcs. Final fixed-position routing and export always use the input network.

Each successful constrained render writes `figure.tikz`, `figure.tex` and `result.json`, with optional `figure.pdf`. The report lists source instructions, each proposal in priority order, relaxed ranking arcs, validation and retry diagnostics. The production validator checks topology, node bounds, route endpoints and sampled spline clearance. Schema version 2 records crossing pairs and events, routed length, node and drawing area, arc directions, mandatory satisfaction, template compliance and the alternative candidates. External label collisions and global optimality remain open. On the first PDF compiler failure the sources are retained for diagnosis. A failed replacement preserves the previous successful artifacts.

The solver compares three validated candidates. They use the previous precedence order, baseline-informed precedence, or fixed baseline columns with constrained vertical placement. Selection first maximizes fully satisfied cycle motifs, then minimizes crossing pairs, maximizes total fully satisfied templates, and minimizes backward arcs, length and drawing area. Exact ties retain the first candidate. The JSON separates accepted preferences from geometrically full or partial matches. Use `--metrics` with baseline to measure the independent control.

For the comparison, run from the project root. Add `--pdf` to compile every configuration, and keep the output directory separate from the archived pre-change reference. PDFs live in a dedicated subdirectory to preserve previously compiled demonstrations across measurement runs.

```bash
export TEXINPUTS=":$HOME/.miktex/texmfs/install/tex//"
PYTHONPATH=. python3 tests/evaluate_corpus.py --reference build/quality/pre --out build/quality/reproduction --below --pdf
python3 -m wfnet render examples/four-node-side-loop.dot --mode constrained --return-side below --out build/loop16 --pdf
```

See the [template contract](Template_Geometry.md), [quality report](Template_Completion_and_Layout_Quality_Report.md), and [earlier consolidation report](Architecture_Consolidation_Report.md).


## Render model02

```bash
python3 -m wfnet render modele_dot/model02.dot --mode baseline --out build/baseline
```

Add `--pdf` to compile the standalone document. On this machine, pdfLaTeX can read the available TikZ and standalone packages from the local MiKTeX tree with this command.

```bash
TEXINPUTS=":$HOME/.miktex/texmfs/install/tex//" \
  python3 -m wfnet render modele_dot/model02.dot --mode baseline --out build/baseline --pdf
```

Open `build/baseline/figure.pdf` to inspect the drawing. The standalone wrapper `figure.tex` loads `figure.tikz`, which contains only drawing commands. To embed the fragment elsewhere, copy the styles and picture options from the wrapper. To compile a previously exported fragment and wrapper directly, run the following from the project root.

```bash
(cd build/baseline && TEXINPUTS=":$HOME/.miktex/texmfs/install/tex//" pdflatex -no-shell-escape -halt-on-error -interaction=nonstopmode figure.tex)
```

Each output directory holds one drawing. A failed invocation returns a nonzero status and preserves the previous successful output, including its PDF. On a first export, a compilation failure leaves both generated source files and the compiler log when available. A successful text-only export clears any previous PDF in the same directory.

## Render with structural templates

Rules mode accepts an acyclic WF-net. Run this alongside the baseline example above to compare the two drawings.

```bash
TEXINPUTS=":$HOME/.miktex/texmfs/install/tex//" \
  python3 -m wfnet render modele_dot/model02.dot --mode rules --out build/rules/model02 --pdf
```

Open `build/baseline/figure.pdf` and `build/rules/model02/figure.pdf`. Template 4 aligns the centers of `t5` and `t6` because both enter `p4`. The CLI prints each applied or skipped match, and the same report appears in comments at the top of the rules-mode TikZ fragment.

| Template | Detected structure | Geometry |
| --- | --- | --- |
| 1, 2 | A maximal chain of at least three nodes starting at a place (1) or transition (2) | One row, strictly increasing X |
| 3, 4 | Two or more distinct successors (3) or predecessors (4) of a place | All sibling transitions share X |
| 5, 6 | Two or more distinct successors (5) or predecessors (6) of a transition | All sibling places share X |

Rules mode also prints `detected template 7` for a place that splits into exactly two transitions and rejoins at one place. Template 8 is the transition–place dual. Each branch has only the split as its predecessor and only the join as its successor. The join has exactly those two predecessors. Incoming arcs at the split and outgoing arcs at the join are allowed. The CLI lists the split, both branch IDs, and the join. After applying the Polish instructions and templates 1–6, it centers the split and join vertically halfway between the two branches. It preserves X coordinates and moves each endpoint together with any nodes required to share its row. Diamonds are processed by template number and then split ID. A separate `centered` or `skipped centering` report records the outcome. If the branches occupy different columns, a move conflicts with earlier geometry, or node clearance would be lost, the exporter keeps the preceding drawing and gives the reason.

**Chain boundaries.** A chain follows an arc only when its tail has one distinct successor and its head has one distinct predecessor. An upstream chain can end at a split, and a downstream chain can start at a join. The branch interiors therefore keep separate rows.

**Placement and priority.** Forward arc order takes precedence. Column preferences are processed in template order 3, 4, 5, 6, with ties sorted by center ID. The exporter merges overlapping groups if the resulting graph of columns stays acyclic. It skips the entire match and reports the reason if the merge would force a level or backward arc. Graphviz `dot` then ranks the accepted columns. For each chain, the exporter takes the median initial Y and reserves enough vertical space across its span for nodes and labels. Ties in vertical order use the chain's IDs. When a center moves, Graphviz reroutes the splines with the final positions fixed (`dot -Kneato -n2`). Final coordinates must agree within **0.01 bp** for each shared row or column. One bp is 1/72 inch.

Baseline mode accepts all cyclic networks. Cycle mode supports selected [two-node](#draw-a-reciprocal-loop), [four-node](#draw-a-short-return-loop) and [six-node](#draw-a-six-node-return-loop) loops. Rules mode reports a cycle before writing output. The supplied corpus has 10 acyclic models. All 10 compile in rules mode. Six column preferences are skipped across model41, model45 and model47 to preserve forward arc order.

## Inspect short cycles (templates 9 and 10)

```bash
python3 -m wfnet inspect-cycles modele_dot/model05.dot
```

The command validates the workflow net and prints each candidate in directed order. On `model05` it finds `p1 → t1 → p3 → t2 → p1`. A candidate has two places and two transitions with exactly the four distinct directed endpoint pairs of a ring among them. Arcs connecting those nodes to the rest of the workflow are allowed. Each ring is listed once, starting at its lexicographically smaller place ID.

In the supervisor’s diagram, templates 9 and 10 draw the return transition above or below the forward path. Inspection reports the shared topology. Cycle mode uses the surrounding workflow to identify the return transition. A count of zero means the network has no matching four-node ring; it may still contain other cycles, as `model43` does.

## Draw a short return loop

Run from the project root to reproduce both supervisor diagrams for `model05`.

```bash
export TEXINPUTS=":$HOME/.miktex/texmfs/install/tex//"
for side in above below; do
  python3 -m wfnet render modele_dot/model05.dot --mode cycle --return-side "$side" \
    --out "build/short-cycles/model05/$side" --pdf
done
```

Open [template 9, return above](build/short-cycles/model05/above/figure.pdf) and [template 10, return below](build/short-cycles/model05/below/figure.pdf). In both, `p1 → t1 → p3` runs left to right on one row, and `p3 → t2 → p1` closes the loop. The two transitions share a column. The default return side is `above`.

Cycle mode requires exactly one candidate across the supported ring sizes (2, 4 and 6). A return transition connects only to its ring neighbors. Removing it for the orientation check must leave an acyclic WF-net with the original source and sink. Exactly one orientation must pass. The final drawing routes every original arc. The supplied four-node examples that meet these conditions are `model05` and `model06`. Use baseline mode for multiple loops or ambiguous workflow context. Polish instruction files are supported in acyclic rules mode.

## Draw a six-node return loop

Template 11 draws the return transition above the middle place of a five-node forward row. Template 12 draws it below. On `model44` the row is `p1 → t1 → p4 → t4 → p7`, and the return is `p7 → t6 → p1`. Reproduce the [template 11 PDF](build/return-cycles/model44/above/figure.pdf) and [template 12 PDF](build/return-cycles/model44/below/figure.pdf) from the project root.

```bash
python3 -m wfnet inspect-cycles modele_dot/model44.dot --nodes 6
export TEXINPUTS=":$HOME/.miktex/texmfs/install/tex//"
for side in above below; do
  python3 -m wfnet render modele_dot/model44.dot --mode cycle --return-side "$side" \
    --out "build/return-cycles/model44/$side" --pdf
done
```

Inspection defaults to four nodes. With `--nodes 6` it finds ten rings across six supplied models. Only `model44` qualifies for six-node layout. For example, `model24` enters and leaves its loop at the same place. Removing any one of its three transitions breaks the forward workflow. Baseline mode can draw that network.

## Draw a reciprocal loop

Templates 13 and 14 keep the incoming transition, central place and outgoing transition on one horizontal row. The loop transition sits directly below the place in template 13 and above it in template 14. Separate arrowheads show the place-to-transition arc on the right and the transition-to-place arc on the left.

```bash
python3 -m wfnet inspect-cycles modele_dot/model43.dot --nodes 2
export TEXINPUTS=":$HOME/.miktex/texmfs/install/tex//"
for side in below above; do
  python3 -m wfnet render examples/reciprocal-loop.dot --mode cycle --return-side "$side" \
    --out "build/reciprocal-loop/$side" --pdf
done
```

Open [template 13, loop below](build/reciprocal-loop/below/figure.pdf) and [template 14, loop above](build/reciprocal-loop/above/figure.pdf). Both use the [six-node example](examples/reciprocal-loop.dot). Its through path is `admit → ready → finish`, and `ready → retry → ready` forms the loop. As in other cycle layouts, omitting `--return-side` selects `above`.

Inspection lists each reciprocal pair once. Layout additionally requires a single isolated loop transition, a valid acyclic workflow after its removal, and exactly one remaining predecessor and successor at the central place. The supplied corpus has two reciprocal pairs in `model43` and one in `model49`. Neither model meets the layout conditions. Use baseline mode to draw those complete networks.

## Polish layout instructions

Pass `--constraints PATH` with `--mode constrained` for cyclic or acyclic networks. Legacy rules mode accepts the four original node instructions on acyclic networks. Use one instruction per line in a UTF-8 file. Node IDs are case-sensitive and refer to the IDs in the DOT file. Blank lines, surrounding whitespace and the final period are optional. Diagnostics count physical lines starting at 1. An empty file gives the same drawing as omitting the option.

| Instruction | Required geometry |
| --- | --- |
| `Umieść t4 nad t3.` | Place `t4` above `t3` with a visible gap. |
| `Umieść t3 pod t4.` | Place `t3` below `t4`. This is equivalent to the first instruction. |
| `Umieść t5 i t6 w jednej kolumnie.` | Give the nodes equal X coordinates. |
| `Umieść p1 i p3 w jednym wierszu.` | Give the nodes equal Y coordinates. Either may be farther left. |

### Equivalent Polish wording

In constrained mode, each of these statements becomes one mandatory relation. A declarative sentence and its equivalent command produce the same coordinates for the same model and other inputs. The report retains the wording and physical line number from the input file.

| Statement | Meaning |
|---|---|
| `A jest nad B.` or `B jest pod A.` | A above B |
| `A jest na lewo od B.` or `B jest na prawo od A.` | A left of B |
| `W jednym wierszu: A, B, C.` | All listed centers share a Y coordinate |
| `W jednej kolumnie: A, B, C.` | All listed centers share an X coordinate |

Alignment lists accept two or more IDs in any order. Double-quote a list member containing a comma, using CSV conventions. Keywords use the spelling and capitalization shown. Bare operands are exact DOT IDs, including spaces or punctuation.

In above, below, left and right instructions, either operand can also select a transition by its action label. In model02, `Akcja "c" jest nad akcją "d".` resolves to the same relation as `t3 jest nad t4.`. IDs and labels can be mixed, as in `p0 jest na lewo od akcji "c".` or `Umieść akcję "c" nad t4.`. Labels are case-sensitive and use JSON double quotes and escapes. A bare ID still selects that node when another transition carries the same text as a label. Group and alignment instructions use DOT IDs.

If a label is missing or belongs to several transitions, rendering stops before publishing output. For a duplicate match, the diagnostic gives the source line and matching transition IDs. Substitute the intended ID and rerun. The structured report for a successful render records the original sentence and resolved IDs. Python callers can use `wfnet.constraints.parse_workflow_instructions(text, net)` with the parsed network.

Run the [action-label example](examples/model02_action_labels.txt) with the following command.

```bash
python3 -m wfnet render modele_dot/model02.dot --mode constrained \
  --constraints examples/model02_action_labels.txt --out build/extended/model02-action-labels --pdf
```

If both `x` and `x nad y` are node IDs, a sentence such as `Umieść x nad y nad z.` can have two valid readings when the graph also contains `z` and `y nad z`. The interpreter reports both meanings. Write `Ułóż od góry do dołu: x, y nad z.` to select the first pair or `Ułóż od góry do dołu: x nad y, z.` to select the second. The left-to-right order list and the two alignment lists offer the same disambiguation for their axes.

Reproduce the [model02 example](examples/model02_declarative.txt) with the following command.

```bash
python3 -m wfnet render modele_dot/model02.dot --mode constrained \
  --constraints examples/model02_declarative.txt --out build/extended/model02-declarative --pdf
```

### Vertical ordering and equal spacing

In constrained mode, a group instruction can specify two or more nodes in top-to-bottom order, or three or more nodes in left-to-right order with equal horizontal distances.

| Instruction | What the exported drawing must satisfy |
|---|---|
| `Ułóż od góry do dołu: p4, p1, p2.` | Each listed node sits above the next, with at least 36 bp between their vertical shape boundaries. |
| `Rozmieść w równych odstępach od lewej do prawej: t0, p1, p5.` | Adjacent centers advance by the same horizontal distance, within 0.01 bp across the group. Each pair also keeps at least 36 bp between horizontal shape boundaries. |

These instructions constrain one axis. Combine them with a same-row or same-column instruction to align the other axis. Group lists use the same CSV quoting as horizontal ordering. The solver adjusts column widths jointly for overlapping groups, preserving existing column alignments and rank order. Dense combinations may require a different rank order or exceed the bounded spacing search. In that case the renderer reports a layout limitation with the input lines.

The [model30 example](examples/model30_group_spacing.txt) combines both group instructions with two individually selected loop sides. Each original instruction counts once in the JSON report.

```bash
python3 -m wfnet render modele_dot/model30.dot --mode constrained \
  --constraints examples/model30_group_spacing.txt --out build/extended/model30-group-spacing --pdf
```

### Horizontal ordering and selecting a loop

Constrained mode also accepts the following instructions.

| Instruction | Required geometry |
|---|---|
| `Umieść t1 po lewej stronie p0.` | Place t1 left of p0, even when the original arc points back toward t1. |
| `Umieść p0 po prawej stronie t1.` | Equivalent right-hand wording. |
| `Ułóż od lewej do prawej: t0, p1, t6.` | Follow the listed horizontal order. Nodes may occupy different rows. Quote an ID containing a comma with CSV double quotes. |
| `Umieść powrót pętli loop/p1/t4/p4/t5 nad ścieżką.` | Put the return of this loop above its through path. Use `pod ścieżką` for below. |

Horizontal precedence is mandatory after column merging. Each ordered pair needs at least 36 bp between its horizontal shape boundaries (0.01 bp tolerance). Add a same-row instruction separately when needed. Contradictory order cycles and forced column ties report the instruction lines.

Discover IDs before writing a loop instruction. The example places model30's shorter loop above the path and its longer loop below, with t0, p1 and t6 ordered left to right.

```bash
python3 -m wfnet inspect-loops modele_dot/model30.dot
python3 -m wfnet render modele_dot/model30.dot --mode constrained \
  --constraints examples/model30_loop_order.txt --out build/extended/model30 --pdf
```

Loop IDs are model-local. They encode a canonical rotation of the directed ring's node IDs, using UTF-8 percent encoding for each path component. They survive declaration reordering, layout changes, changes of side and the addition of unrelated loops. Renaming a ring node changes its identifier. Discovery covers the supported two-, four- and six-node ring candidates and reports whether the engine can identify a return and through path.

A local instruction makes the selected side mandatory for every return node relative to every through-path node. Automatic row and column alignments remain preferences. Other loops still use the global `--return-side` preference. The report includes the stable ID, original source line, chosen side and resolved node comparisons. Unknown IDs, unorientable rings and contradictory selections fail before output publication.


The CLI reports each instruction's original text, line and normalized relation. User requirements take priority over automatic templates. If a template would create a conflict, its skip report includes the affected IDs, reason and relevant instruction lines. Contradictory instructions fail before export. A layout limitation can also prevent export, for example in legacy rules mode when a shared column would prevent a directed path from progressing to the right. All accepted relations are checked after routing. Above uses the page's upward Y axis and reserves at least 36 bp between the two shape boundaries.

## Supervisor demo

Run these three blocks in the same Bash shell from the project root.

**1. What does the structural template do?** Open [baseline](build/stage-e/baseline/figure.pdf) and [rules](build/stage-e/rules/figure.pdf) side by side. Follow the two arrows entering `p4`. Template 4 gives their transitions, `t5` and `t6`, the same X coordinate.

```bash
export TEXINPUTS=":$HOME/.miktex/texmfs/install/tex//"
demo=build/stage-e
model=modele_dot/model02.dot
python3 -m wfnet render "$model" --mode baseline --out "$demo/baseline" --pdf
python3 -m wfnet render "$model" --mode rules --out "$demo/rules" --pdf
```

**2. What does the Polish instruction do?** The example files contain `Umieść t3 nad t4.` and `Umieść t4 nad t3.` respectively. Open the [first PDF](build/stage-e/t3_above/figure.pdf) and [second PDF](build/stage-e/t4_above/figure.pdf), or the [labeled comparison](build/stage-d/model02-comparison.png). The first order already occurs in the unconstrained drawing. Reversing the instruction swaps the two transitions and their action labels. Both drawings keep the source token, all twelve directed arcs, and the shared column at the sink.

```bash
for order in t3_above t4_above; do
  python3 -m wfnet render "$model" --mode rules --constraints "examples/$order.txt" --out "$demo/$order" --pdf
done
```

**3. What happens when instructions conflict?** `examples/conflict.txt` contains both sentences on consecutive lines. Expect exit status 1, a diagnostic naming lines 1 and 2, and three `OK` results for the previously successful drawing.

```bash
sha256sum "$demo"/t3_above/figure.{tikz,tex,pdf} > "$demo/before-conflict.sha256"
python3 -m wfnet render "$model" --mode rules --constraints examples/conflict.txt --out "$demo/t3_above" --pdf || echo "Exit status $?"
sha256sum -c "$demo/before-conflict.sha256"
```

## Check the dataset

```bash
export TEXINPUTS=":$HOME/.miktex/texmfs/install/tex//"
for model in modele_dot/*.dot; do
  name=$(basename "$model" .dot)
  out="build/baseline/$name"
  if [ "$name" = model02 ]; then out=build/baseline; fi
  python3 -m wfnet render "$model" --mode baseline --out "$out" --pdf || break
done
python3 -m pytest -q
```

Run pytest with a Python environment containing pytest. The existing `~/miniforge3/envs/reco-pipeline/bin/python` has pytest on this machine. Run the full suite here with the following command. The PDF integration tests skip when the compiler or required TeX packages are unavailable.

```bash
TEXINPUTS=":$HOME/.miktex/texmfs/install/tex//" \
  ~/miniforge3/envs/reco-pipeline/bin/python -m pytest -q
```

The supplied dataset has 20 validated models, including 10 cyclic models. All 20 generated TikZ fragments and compiled to one-page PDFs. The CLI uses left-to-right Graphviz layout and preserves routed curves, including opposite arcs. A comment before each node or arc in the fragment identifies its original DOT ID or endpoints.

The baseline uses the circle and rectangle sizes, source token and label conventions from `model2.tex` with standard LaTeX fonts. Its original Caladea font package is unavailable here. Graphviz determines the node positions, so branch lengths vary and cyclic models can contain crossings. Additional motif families beyond the eighteen reference diagrams and broader natural-language support remain future work.
