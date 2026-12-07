# WF-net to TikZ exporter

Run from the project root. The exporter uses Python 3.9+ and Graphviz `dot` with the `dot_json` and `json` output formats. PDF output also requires `pdflatex`, the `standalone` document class and TikZ with `arrows.meta`. Tests use pytest.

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

Use `--mode baseline` for cyclic networks. Rules mode reports a cycle before writing output. The supplied corpus has 10 acyclic models. All 10 compile in rules mode. Six column preferences are skipped across model41, model45 and model47 to preserve forward arc order.

## Polish layout instructions

Pass `--constraints PATH` with `--mode rules` to specify mandatory geometry for an acyclic network. Use one instruction per line in a UTF-8 file. Node IDs are case-sensitive and refer to the IDs in the DOT file. Blank lines, surrounding whitespace and the final period are optional. Diagnostics count physical lines starting at 1. An empty file gives the same drawing as omitting the option.

| Instruction | Required geometry |
| --- | --- |
| `Umieść t4 nad t3.` | Place `t4` above `t3` with a visible gap. |
| `Umieść t3 pod t4.` | Place `t3` below `t4`. This is equivalent to the first instruction. |
| `Umieść t5 i t6 w jednej kolumnie.` | Give the nodes equal X coordinates. |
| `Umieść p1 i p3 w jednym wierszu.` | Give the nodes equal Y coordinates. Either may be farther left. |

The CLI reports each instruction's original text, line and normalized relation. User requirements take priority over automatic templates. If a template would create a conflict, its skip report includes the affected IDs, reason and relevant instruction lines. Contradictory instructions fail before export. A layout limitation can also prevent export, for example when a shared column would require a directed path to stop progressing to the right. All accepted relations are checked after routing. Above uses the page's upward Y axis and reserves at least 36 bp between the two shape boundaries.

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

The baseline uses the circle and rectangle sizes, source token and label conventions from `model2.tex` with standard LaTeX fonts. Its original Caladea font package is unavailable here. Graphviz determines the node positions, so branch lengths vary and cyclic models can contain crossings. Specialized cycle layouts and broader natural-language support are future stages.
