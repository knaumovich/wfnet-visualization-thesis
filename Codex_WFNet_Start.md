# WF-net to TikZ — MVP implementation brief

## Project goal

Build a local Python tool for my engineering thesis at AGH University of Krakow.

Thesis title: *Generowanie wizualizacji modeli workflow net z ograniczeniami opisanymi w języku naturalnym.*

The tool accepts a workflow net in DOT format and optional layout instructions written in Polish. Its main output is a text fragment containing the commands that belong inside a LaTeX `tikzpicture`. A standalone LaTeX wrapper makes it possible to compile the drawing into a vector PDF.

Develop the project in independently testable stages. Each completed stage must leave a working version that I can run on my own computer. The first checkpoint is a reliable DOT-to-TikZ exporter. The first thesis MVP adds structural layout templates and a small Polish instruction parser.

## 1. Workspace and source materials

Work directly in the existing `inżynierka` directory. If it is already the current working directory, use it as the project root.

Before making changes:

1. Read any applicable `AGENTS.md` files and inspect the existing project tree. If the directory is under Git, check the working tree and preserve existing changes.
2. Locate the template PDF and the extracted `modele_dot` directory. Use their actual paths, including any spaces or non-ASCII characters.
3. Look for `model2.tex`, including filenames with a prefix. If present, use it as the visual reference and try compiling it into a separate build directory. If absent, continue with the rendering conventions in section 4.
4. Inspect the diagrams in the template PDF visually. Most of the relevant information is in the diagrams themselves.
5. Inspect `model02.dot`, `model08.dot`, and at least one cyclic network such as `model43.dot`.

Treat the supervisor’s materials as read-only inputs. DOT is the source of truth for topology, node IDs, types, labels, and arc directions. The PNG files are hand-drawn visual references. They predate the template definitions, so reproducing their exact coordinates is not an acceptance criterion.

Keep generated results under `build/` and use temporary directories for test output. Use English identifiers in the code. The natural-language examples processed by the program are in Polish.

## 2. Target demonstration

Use `model02.dot` for the first supervisor demonstration. It contains five places, six transitions, and twelve directed arcs.

Produce two drawings from this same input:

- In both drawings, `t5` and `t6` must share a column because they both enter `p4`. This demonstrates template 4.
- With `Umieść t3 nad t4.`, transition `t3` must appear above `t4`.
- With `Umieść t4 nad t3.`, their vertical order must reverse.
- If both instructions appear in one file, the CLI must report the conflict and identify both line numbers.

The two successful runs must preserve the same node IDs, labels, and directed arcs. Only the instruction file changes. Keep model-specific IDs in examples and tests. The implementation must derive these results from the graph and constraints.

## 3. Stage A — Read and validate the network

Use Python, Graphviz `dot`, and `pytest`. Start with a small `wfnet` package. Use a DOT parser such as Graphviz through `dot -Tdot_json`.

Represent each node with its original ID, node type, and display label. Represent arcs by their directed endpoints. In the supplied dataset, `shape=circle` denotes a place and `shape=square` denotes a transition. Action labels can repeat, so resolve references by node ID.

Validate the structural properties needed by this project:

- The graph is directed.
- Every arc connects a place and a transition.
- There is exactly one source node and one sink node, both places.
- Every node is reachable from the source and can reach the sink.
- Internal cycles are valid.

**Acceptance:** Run the parser over the complete extracted dataset. The expected corpus contains 20 models, including 10 with cycles. Report the actual result if the local inputs differ. For `model02`, write a fixture with the exact directed endpoint pairs taken from the source file. Checking only the number of arcs would miss a reversed connection.

## 4. Stage B — Build the baseline exporter

Implement the first end-to-end pipeline:

`DOT → validated network → Graphviz layout → TikZ fragment → LaTeX wrapper → optional PDF`

Use a left-to-right Graphviz layout. Retain edge routes and arrow directions, including opposite arcs between the same pair of nodes in cyclic models. Convert coordinates into the TikZ coordinate system in one place.

For each successful render, produce:

- `figure.tikz` containing the drawing commands to insert inside `tikzpicture`.
- `figure.tex` containing the standalone document, style definitions, and `\input{figure.tikz}` inside `tikzpicture`.
- `figure.pdf` when the user requests compilation and a working TeX installation is available.

Follow `model2.tex` when available. Draw places as circles with external labels. Draw transitions as rectangles with their IDs inside and action labels outside. Use visible arrowheads for directed arcs. The reference uses minimum sizes of 40 pt for places and 32 pt for transitions. Show a token in the source place as a rendering convention. Escape user-visible labels for LaTeX.

**Acceptance:** First produce a readable drawing for `model02`. Then run the baseline on all supplied networks. Inspect `model43` to verify that its opposite arcs can be distinguished. Report separate counts for graphs parsed, TikZ fragments exported, and PDFs compiled. Baseline mode must remain available after later stages are added.

## 5. Stage C — Implement structural templates 1–6

Write detectors that operate on an in-memory graph. A match should identify the template number, the participating node IDs, and the proposed layout constraint. Coordinate assignment belongs in the layout module.

| Templates | Detection and expected geometry |
|---|---|
| 1–2 | A linear chain lies on one horizontal row and progresses from left to right. Support chains longer than three nodes and chains starting with either node type. Stop at branch boundaries so separate branches retain independent rows. |
| 3–4 | For a place, align its immediate outgoing transitions in one column. Apply the corresponding rule separately to its incoming transitions. |
| 5–6 | For a transition, align its immediate outgoing places in one column. Apply the corresponding rule separately to its incoming places. |

Support groups of three or more nodes. A shared column requires equal X coordinates. Vertical gaps may differ according to the surrounding graph.

For the first MVP, support constrained layout on acyclic networks. Cyclic networks remain supported in baseline mode. If a user requests constrained processing for a case the tool does not support, return an explicit diagnostic.

**Acceptance:** Test each template on a small in-memory graph and include boundary cases. Verify the combined behavior on `model02`, `model03`, and `model08`. On `model02`, confirm that `t5` and `t6` have the same final X coordinate.

## 6. Stage D — Interpret Polish layout instructions

Accept one instruction per line in a UTF-8 text file. Start with four forms:

| Input | Normalized constraint |
|---|---|
| `Umieść t4 nad t3.` | `Above(t4, t3)` |
| `Umieść t3 pod t4.` | `Above(t4, t3)` |
| `Umieść t5 i t6 w jednej kolumnie.` | `SameColumn(t5, t6)` |
| `Umieść p1 i p3 w jednym wierszu.` | `SameRow(p1, p3)` |

Use one constraint representation for the language parser and the structural detectors. Record the origin of each constraint: the line number and original text for a user instruction, or the template number and matched IDs for an automatic rule.

Preserve graph topology in every successful rendering. Compatible user instructions take priority over automatic preferences. If an automatic preference is skipped, report the affected rule, nodes, and reason. Distinguish unknown IDs, unsupported phrases, contradictory instructions, and limitations of the layout algorithm.

**Acceptance:** Test the parser without Graphviz or LaTeX. Test conflict detection independently using normalized constraints. Finally, verify successful instructions against the rendered coordinates. In particular, both versions of the `t3`/`t4` demonstration must pass.

## 7. Architecture and layout

Keep the following responsibilities independently testable:

| Responsibility | Independent test |
|---|---|
| DOT input | Parse a small DOT string and compare IDs, types, labels, and arcs. |
| Network validation | Construct a graph in memory and check a structural property. |
| Template detection | Match a graph fragment without computing coordinates. |
| Language parsing | Map a Polish sentence and known IDs to a normalized constraint. |
| Constraint resolution | Detect conflicts and apply priorities without rendering. |
| Layout | Check final coordinates and routes against accepted constraints. |
| TikZ rendering | Supply fixed coordinates and routes, then verify the generated commands. |
| CLI | Run the complete program in a temporary output directory. |

Ordinary functions and small data classes are sufficient. Introduce abstractions when a concrete test or caller needs them.

For shared columns, `rank=same` with `rankdir=LR` is a useful starting point. For shared rows and vertical ordering, group nodes that require the same Y coordinate and resolve “above” relationships between groups. Use deterministic tie-breaking and account for node dimensions.

After moving a node, update its incident routes. Check that arrowheads still reach the intended endpoints and that edges avoid unrelated nodes. Use a documented coordinate tolerance for geometric assertions.

## 8. Final MVP acceptance criteria

1. The baseline processes the entire available corpus and preserves node identities, labels, and directed arcs.
2. Templates 1–6 pass positive and boundary tests. Include a chain beginning with a transition, a group of three siblings, and branches that must remain separate.
3. The two `model02` demonstration runs reverse the requested vertical order while preserving template 4 and the original topology.
4. The conflict example exits with a nonzero status, identifies both lines, and preserves the previous successful output.
5. Repeated runs with the same inputs in the same environment produce identical TikZ text.
6. For `model02`, `model03`, and `model08`, check node overlap and edges passing through unrelated nodes. Inspect the rendered drawings for readable labels and arrowheads.
7. A short README documents dependencies, the supported Polish instructions, actual coverage, and copyable commands using the discovered dataset paths.
8. If TeX is unavailable, finish the exporter and all independent tests. Record the compiler error, distinguish skipped checks from passing checks, and give the exact command for compiling a generated figure locally.

## 9. Expected CLI

Adapt the input paths below to the actual repository layout. Run the commands from the project root.

```bash
python -m wfnet render modele_dot/model02.dot --mode baseline --out build/baseline --pdf
python -m wfnet render modele_dot/model02.dot --mode rules --constraints examples/t3_above.txt --out build/t3_above --pdf
python -m wfnet render modele_dot/model02.dot --mode rules --constraints examples/t4_above.txt --out build/t4_above --pdf
python -m wfnet render modele_dot/model02.dot --mode rules --constraints examples/conflict.txt --out build/conflict
python -m pytest -q
```

Templates 7–18, specialized cycle layout, broader natural-language support, and comparison with an LLM are subsequent thesis milestones. Begin those after the first MVP has been tested and reviewed.