# WF-net architecture consolidation

All 20 supplied models passed the default constrained run and a separately specified Polish instruction. Ten contain cycles. The final regression suite passed 168 tests. The configured workspace started empty. Implementation used the complete working tree at `/home/katrin/inżynierka`, including its uncommitted changes. The audit's 125 tests had grown to 132. In particular, reciprocal-loop support already existed in the legacy renderer.

## Architecture and decisions

Previously, rules mode solved mandatory geometry and templates 1–8 on DAGs. It required every arc to advance horizontally after column merging. Cycle mode oriented a single ring against an acyclic backbone and reflected the drawing to switch sides. Baseline remains the independent Graphviz control.

The new API validates the original workflow and instruction operands. It merges mandatory equalities, checks vertical group cycles and rejects two distinct nodes forced into the same row and column. Unknown IDs, malformed operands and unsupported relation classes have explicit errors. Contradictions include original instruction lines and text. CLI invocation, parsing, placement, routing and compilation retain distinct diagnostics.

The solver first tries bounded four- and six-node ring proposals. For each induced ring it rotates possible entry points, checks the candidate return transition's incident edges, and verifies that removing that transition preserves the workflow terminals and reachability. Other cycles may remain. Exactly one viable rotation yields an oriented proposal. Row order, shared column and vertical side are accepted together. Then it tries sibling columns before chains, with existing detector ordering within each phase. A default upper return can be changed to lower. Mandatory geometry can override either preference. Optional lane clearance reserves space near accepted loops when compatible.

Ranking runs on column groups. Chain precedence goes in first. Original arcs follow in lexicographic endpoint order. Before inserting each precedence the engine tests whether its target can already reach its source. This detects cycles introduced by column merges as well as cycles in the original network. It omits same-column arcs, cycle-closing precedences and the two edges incident to an accepted return from ranking, recording each original occurrence. It never generalizes an arbitrary feedback edge into a semantic return. Soft proposals that increase the relaxation count beyond their own return edges are skipped. A stable topological order breaks incidental ties between members of an aligned row. Longest-path levels determine the horizontal coordinates. This polynomial greedy policy is simple to audit and can miss better feedback sets. Ring search only visits candidate paths of fixed lengths.

Graphviz supplies initial sizes and preferred vertical positions. Existing row packing enforces gap and alignment in bp. Fixed-position Neato routes every original arc, including duplicates. Spacing retries retain all accepted relations. Diamond centering runs last and is committed only if the resulting geometry, previous proposals and mandatory instructions still pass. The validator compares the complete directed arc multiset and node IDs, checks finite boxes and cubic routes, disjoint bounding boxes, endpoints within 1 bp of the intended boundary, and samples each cubic at 101 parameter values for unrelated shape intrusion. Node kinds and labels come directly from the original network in the exporter. Shape-boundary clearance for Above is 36 bp, with alignment tolerance 0.01 bp.

## Changed files

| Files | Purpose |
|---|---|
| `wfnet/constrained.py` (new) | Proposal construction and acceptance, coordinate placement, routing, verification and result assembly |
| `wfnet/ranking.py` (new) | Column precedence, cycle detection after merges, deterministic levels and relaxed-arc diagnostics |
| `wfnet/validation.py` (new) | Production topology, finite geometry, endpoint and sampled-clearance checks |
| `wfnet/constraints.py`, `wfnet/resolution.py`, `wfnet/layout.py` | Explicit relation contract, reusable group planning with selectable forward policy and shared relation checks |
| `wfnet/cycle_layout.py` | Extracted orientation enumeration, retaining the legacy acyclic-backbone check in its caller |
| `wfnet/__main__.py` | Added constrained CLI, human diagnostics and transactional JSON publication, including stale-report removal |
| `examples/cycle_constraints.txt` (new) | Orders the two model05 places approaching the final join |
| `tests/test_consolidation.py`, `tests/corpus_scenarios.py`, `tests/evaluate_corpus.py` (new) | Regression cases, fixed scenario manifest, CLI corpus driver and independent TikZ readback |
| `README.md`, this report | Usage, policy, results and remaining work |

## Reproduction and tests

The test interpreter was Python 3.12.11, with Python 3.12.3 for system CLI runs, Graphviz 2.43.0 and pdfTeX 1.40.25 (TeX Live 2023/Debian). Run from the project root.

```bash
export TEXINPUTS=":$HOME/.miktex/texmfs/install/tex//"
~/miniforge3/envs/reco-pipeline/bin/python -m pytest -q -p no:cacheprovider
PYTHONPATH=. python3 tests/evaluate_corpus.py
```

Before edits, the suite returned **132 passed, 0 failed, 0 skipped** in 14.57 s. After implementation it returned **168 passed, 0 failed, 0 skipped** in 22.99 s. Without the documented TeX search path, a preliminary run returned 129 passes and three dependency skips, and a direct compiler invocation could not find `standalone.cls`. The system Python also lacked pytest. Using the documented environment resolved both issues.

Before implementation all 20 baseline TikZ renders ran, both model02 order demonstrations compiled, and models 05, 06 and 44 compiled on both legacy return sides. Model02 reported template 4 at p4 and template 7 at p1. The legacy forward paths were p1–t1–p3, p3–t3–p5, and p1–t1–p4–t4–p7 respectively. The unchanged legacy tests independently check geometry, inspection commands and export behavior. New tests include direct p0/t1 column alignment, independent user order during side switching, two separate cycles, overlapping candidates, reciprocal skips, shared diamonds, contradiction and geometry failures, deterministic reports and transactional replacement.

## Corpus results

The baseline column records successful export and exact topology readback. Both constrained columns record successful export, topology and geometry verification, followed by applied/skipped template instance counts. Each instruction expects Above(first ID, second ID), including the shape-boundary gap. Scenarios were fixed from the DOT structures before the evaluation. The [machine-readable corpus](build/consolidation/corpus.json) lists template numbers for every run. Each model's default and instructed result.json identifies the members and reason for every skip.

| Model | Cyclic | Nodes/arcs | Baseline | Default A/S | Instruction | Instructed A/S |
|---|---|---|---|---|---|---|
| [model01](build/consolidation/model01/instructed/result.json) | no | 35/40 | pass | pass 14/0 | Umieść t3 nad t0. | pass 14/0 |
| [model02](build/consolidation/model02/instructed/result.json) | no | 11/12 | pass | pass 6/0 | Umieść t4 nad t3. | pass 6/0 |
| [model03](build/consolidation/model03/instructed/result.json) | no | 10/10 | pass | pass 5/0 | Umieść t3 nad t1. | pass 5/0 |
| [model05](build/consolidation/model05/instructed/result.json) | yes | 13/14 | pass | pass 4/2 | Umieść p4 nad p5. | pass 4/2 |
| [model06](build/consolidation/model06/instructed/result.json) | yes | 13/14 | pass | pass 6/2 | Umieść p2 nad p4. | pass 5/3 |
| [model08](build/consolidation/model08/instructed/result.json) | no | 15/16 | pass | pass 5/0 | Umieść p3 nad p1. | pass 5/0 |
| [model09](build/consolidation/model09/instructed/result.json) | no | 17/18 | pass | pass 8/0 | Umieść p6 nad p5. | pass 8/0 |
| [model24](build/consolidation/model24/instructed/result.json) | yes | 10/10 | pass | pass 2/2 | Umieść t1 nad t4. | pass 2/2 |
| [model30](build/consolidation/model30/instructed/result.json) | yes | 13/14 | pass | pass 2/4 | Umieść t6 nad t4. | pass 2/4 |
| [model41](build/consolidation/model41/instructed/result.json) | no | 22/24 | pass | pass 10/1 | Umieść t6 nad t5. | pass 10/1 |
| [model42](build/consolidation/model42/instructed/result.json) | no | 19/25 | pass | pass 13/0 | Umieść t2 nad t1. | pass 13/0 |
| [model43](build/consolidation/model43/instructed/result.json) | yes | 24/31 | pass | pass 13/6 | Umieść t4 nad t3. | pass 13/6 |
| [model44](build/consolidation/model44/instructed/result.json) | yes | 18/20 | pass | pass 7/2 | Umieść p2 nad p3. | pass 7/2 |
| [model45](build/consolidation/model45/instructed/result.json) | no | 27/29 | pass | pass 10/1 | Umieść p5 nad p4. | pass 10/1 |
| [model46](build/consolidation/model46/instructed/result.json) | yes | 24/26 | pass | pass 10/2 | Umieść t4 nad t3. | pass 10/2 |
| [model47](build/consolidation/model47/instructed/result.json) | no | 31/39 | pass | pass 14/4 | Umieść p16 nad p15. | pass 14/4 |
| [model48](build/consolidation/model48/instructed/result.json) | no | 30/34 | pass | pass 14/0 | Umieść t7 nad t5. | pass 14/0 |
| [model49](build/consolidation/model49/instructed/result.json) | yes | 22/26 | pass | pass 7/6 | Umieść t6 nad t5. | pass 7/6 |
| [model50](build/consolidation/model50/instructed/result.json) | yes | 50/58 | pass | pass 23/3 | Umieść t13 nad t12. | pass 23/3 |
| [model51](build/consolidation/model51/instructed/result.json) | yes | 18/22 | pass | pass 5/7 | Umieść t9 nad t7. | pass 5/7 |

## Drawings and visual inspection

Each directory under `build/consolidation/modelNN/{baseline,default,instructed}/` contains standalone TeX and a TikZ fragment. All 20 baseline drawings also compiled to PDF. Both constrained variants contain versioned JSON. The corpus driver reads back the exported coordinates and routes and uses the independent test geometry checks. All 40 constrained readbacks passed. Nine representative PDFs were rasterized and visually inspected. Their PNG previews sit beside the PDFs.

| Drawings | Observation |
|---|---|
| [Model02, t4 above](build/consolidation/model02/instructed/figure.pdf) and [t3 above](build/consolidation/model02/t3_above/figure.pdf) | The transition IDs and their external action labels swap together. Diamond endpoints stay centered and t5/t6 remain in a shared column. |
| [Model05, return above](build/consolidation/model05/instructed/figure.pdf) and [below](build/consolidation/model05/below/figure.pdf) | The return occupies the selected side of the three-node row. The instruction keeps p4 above p5 in both cases. In the upper variant two outgoing branch paths cross before the join. |
| [Model06, return above](build/consolidation/model06/instructed/figure.pdf) and [below](build/consolidation/model06/below/figure.pdf) | The forward path stays horizontal. The p2–t2–p4 branch bends to satisfy p2 above p4, and its horizontal-chain preference is explicitly skipped. |
| [Model44, return above](build/consolidation/model44/instructed/figure.pdf) and [below](build/consolidation/model44/below/figure.pdf) | The return stays centered on the five-node row. Both other approaches remain horizontal, with p2 above p3 in both variants. |
| [Model51, overlapping cycles](build/consolidation/model51/instructed/figure.pdf) | Several long diagonal and backward arcs crowd the central branches near p3. Node outlines remain separated, but crossings and nearby external labels make this the least legible of the inspected examples. |

## Acceptance and remaining work

| Specification group | Assessment |
|---|---|
| A. Existing functionality | Met. All 132 prior tests pass, all 20 baseline topologies survive export, legacy demonstrations and inspection run, and failed replacements preserve successful artifacts. |
| B. Unified functionality | Met for the specified corpus and fixtures. All 20 default and all 20 instructed renders passed, including ten cyclic networks in each run. Both model02 orders, compatible template 4, local sides for models 05/06/44, a connected column merge, mixed and overlapping motifs, contradictions, unknown relations and repeated runs have regression coverage. Every published success runs validation and every skipped proposal has a reason. |
| C. Evidence | Met. The table, paired JSON reports, representative TeX/TikZ/PDFs and inspected previews are available. README documents both new and legacy entry points. |

Route-interior checks use discrete sampling. They do not prove continuous clearance or measure the ink footprint of thick strokes, arrowheads or TeX labels. Return orientation relies on bounded structural tests. Generic routing covers larger or ambiguous cycles, and template optimality, crossings, drawing area and global label placement remain unresolved. Determinism is evaluated within the installed Graphviz environment. The 20 fixed scenarios and synthetic regressions establish coverage of the requested cases, not completeness for every possible conjunction of constraints.

The next stage should migrate the existing legacy reciprocal geometry into atomic proposals for 13–14, then add detectors and geometric tests for 15–18 from the supervisor's diagrams. Extend the relation contract and interpreters only alongside independent positive, contradictory and final-geometry tests.
