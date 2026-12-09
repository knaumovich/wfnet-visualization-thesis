# Template completion and layout quality

## Executive summary

The unified engine now detects, places and verifies the eighteen reference templates. On the 20 default layouts, crossing edge pairs fell from 57 to 28 (51% fewer), routed length fell 10.8%, and total drawing area fell 1.3%. All 20 instructed layouts satisfied their mandatory relation. The independent DOT baseline had 7 crossing pairs. The quality gain involved a trade-off: under the same final contract the previous drawings fully satisfied 174 of 220 instances and the new default drawings satisfy 170. The broader template coverage is most visible on models 24, 30 and 43. Model51 still has seven crossings.

## Implementation and policy

| Changed file | Engineering change |
|---|---|
| `wfnet/metrics.py` | Pure measurements on routed cubic geometry, node boxes, instructions, template observations and relaxed arc decisions |
| `wfnet/compliance.py` | Per-instance direction, row, column, midpoint, side and reciprocal-port checks; separate proposal, acceptance and final compliance fields |
| `wfnet/templates.py` | Rotate induced directed rings to find a single externally connected place with isolated loop interiors |
| `wfnet/constrained.py` | Compose through rows and loop rows, resolve ordered fan geometry, evaluate and select validated alternatives, measure existing drawings independently |
| `wfnet/ranking.py` | Accept a deterministic ordered arc sequence during construction of the precedence graph |
| `wfnet/cycle_layout.py` | Share the existing reciprocal port convention with the unified router |
| `wfnet/__main__.py` | Optional baseline metrics and observational template report; constrained schema 2 uses the existing transactional output |
| `tests/test_metrics.py`, `tests/test_side_loops.py`, `tests/test_consolidation.py` | Metric fixtures, regressions for the four audited fans, both loop sides, overlapping loops, candidate eligibility and updated reciprocal expectation |
| `tests/evaluate_corpus.py` | Configurable corpus output, archived geometry readback, both return sides, timing, validation, versioned per-render reports and aggregate metrics |
| `examples/four-node-side-loop.dot`, `Template_Geometry.md`, `README.md` | Minimal side-loop example, executable-contract interpretation and reproduction commands |

The sole source of exported arcs and labels is the original network. The engine considers induced rings of lengths two, four and six. For a side loop it looks for an anchor place with external incoming and outgoing flow. Every other ring vertex must have exactly the neighboring predecessor and successor from the directed ring. Loop interiors at the same anchor are excluded when choosing a through path. In a branching context, the first distinct incoming/outgoing transition pair in sorted ID order supplies that path. This is a deterministic interpretation of the local context; other through paths may also be meaningful.

A four- or six-ring with this shared-place structure gets one side-loop proposal. Otherwise the earlier workflow-orientation test may propose a single-transition return. A pair of opposite arcs alone is insufficient to guarantee reciprocal geometry. Groups of relations, directed horizontal orders, port checks and final validations carry that distinction through to JSON. Detected candidates without viable orientation remain visible. Explicit user geometry takes precedence over every template.

**Candidate selection.** All three strategies use the same mandatory groups, proposal pipeline, fixed-position routing and production validator. The original strategy inserts precedence in lexical arc order. The baseline-informed strategy prefers baseline-forward edges, then shorter horizontal spans and lexical endpoints. The fixed-column strategy preserves baseline x coordinates, rejects incompatible horizontal preferences and resolves the remaining geometry. The original strategy uses the stricter new contract; archived drawings retain the exact earlier behavior. Invalid candidates have error diagnostics and cannot win. Among validated candidates the lexicographic score first maximizes fully satisfied cycle instances, then minimizes crossing pairs, maximizes total full instances, and minimizes backward arcs, length and drawing area. Exact ties use strategy order. This gives explicit cycle geometry priority over aesthetics, and makes sacrificing ordinary template alignments for fewer crossings visible. JSON includes each candidate's metrics and score. There are at most three strategies with four spacing attempts apiece.

**Metric definition.** Each cubic is recursively bisected with de Casteljau subdivision until both inner controls are within 0.1 bp of the finite chord and control-polygon excess length is at most 0.1 bp, or depth 18 is reached. Length sums chord lengths. Node area uses actual shape bounds. Drawing area includes the flattened route centerlines and node bounds. Stroke width, arrow tips and external label ink are excluded. Crossing tests compare distinct arcs with disjoint endpoint IDs, so crossings away from a shared vertex are excluded too. Segment parameters use a tolerance of 1e-8, near-parallel directions use a relative cross-product tolerance of 1e-8, and local ray alternation distinguishes crossings from touching at polyline vertices. Endpoint touches, tangencies and collinear overlaps contribute zero. Events within 1e-6 bp per pair are merged. A pair with several transverse intersections counts once in the pair metric. Very close or near-tangent curves remain approximation-sensitive. Arc direction uses final center x differences with a 0.01 bp vertical tolerance. Relaxations count layout decisions separately. Empty instruction and template sets have null satisfaction rates.

## Tests and replication

The initial suite passed **168 tests** with zero failures or skips. Phase A passed 176, B passed 180, C passed 183, D passed 189. The final suite passed **193 tests**, zero failures and zero skips. The existing mixed-cycle regression used to require a skipped template 14 solely because unified reciprocal support was absent. Its replacement requires application and passing port/geometry checks in that same fixture. No earlier logical, topological or clearance assertion was removed to accommodate a failed layout. The four fan regressions use the recorded pre-change x coordinates to expose the old false positives. A separate model50 CLI run with a different Python hash seed produced byte-identical TikZ and JSON.

```bash
export TEXINPUTS=":$HOME/.miktex/texmfs/install/tex//"
~/miniforge3/envs/reco-pipeline/bin/python -m pytest -q -p no:cacheprovider
PYTHONPATH=. python3 tests/evaluate_corpus.py --reference build/quality/pre --out build/quality/reproduction --below --pdf
```

[Phase A snapshot](build/quality/pre/corpus.json) contains the original decisions and measurements. [Final corpus JSON](build/quality/post/corpus.json) scores the archived exported geometry against the same final template definitions as the new drawings. It retains the old run times and skip counts. Tiny differences in area between Phase A and the recomputation arise from TikZ rounding to three decimal places. Timing covers Python CLI render logic including DOT parsing, layout, metrics and text publication. It excludes process startup, independent readback and PDF compilation. Python 3.12.3, Graphviz 2.43.0 and pdfTeX 1.40.25 were used for the corpus. Timings are single observations on this machine, not a controlled performance benchmark.

## Template coverage

The [geometry contract](Template_Geometry.md) specifies detection, directions, required geometry, optional spacing and rejection rules. The table counts detected and accepted instances from the default corpus, substituting the lower-side cyclic run for templates 10, 12, 13, 16 and 18. Opposite variants describe the same structural occurrence. Each accepted instance passed its final geometry checks.

| Template | Required placement | Detected / accepted | Models | Focus of test coverage or limitation |
|---:|---|---:|---|---|
| 1 | place-led forward chain | 50 / 50 | 03, 05, 06, 08, 09, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50 | chain-cut fixtures and strict forward order |
| 2 | transition-led forward chain | 18 / 15 | 01, 02, 03, 24, 30, 44, 46, 48, 50, 51 | chain-cut fixtures and strict forward order |
| 3 | place split → right column | 35 / 24 | 01, 02, 03, 05, 06, 24, 30, 41, 42, 43, 44, 46, 47, 48, 49, 50, 51 | split/join fixtures; rejection on direction or column conflicts |
| 4 | place join ← left column | 33 / 15 | 01, 02, 03, 05, 06, 24, 30, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51 | split/join fixtures; rejection on direction or column conflicts |
| 5 | transition split → right column | 31 / 25 | 05, 06, 08, 09, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50 | split/join fixtures; rejection on direction or column conflicts |
| 6 | transition join ← left column | 29 / 24 | 05, 06, 08, 09, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50 | split/join fixtures; rejection on direction or column conflicts |
| 7 | place diamond, centered endpoints | 4 / 4 | 01, 02, 47 | dual diamond fixtures; shared endpoints can block centering |
| 8 | transition diamond, centered endpoints | 1 / 1 | 47 | dual diamond fixtures; shared endpoints can block centering |
| 9 | four-ring, upper return | 5 / 4 | 05, 06, 50, 51 | ring orientation, local side and ambiguous candidates |
| 10 | four-ring, lower return | 5 / 4 | 05, 06, 50, 51 | ring orientation, local side and ambiguous candidates |
| 11 | six-ring, upper return | 8 / 3 | 43, 44, 46, 51 | ring orientation, local side and ambiguous candidates |
| 12 | six-ring, lower return | 8 / 3 | 43, 44, 46, 51 | ring orientation, local side and ambiguous candidates |
| 13 | reciprocal below through row | 3 / 2 | 43, 49 | port separation, overlap and conflict; model49 has external transition incidence |
| 14 | reciprocal above through row | 3 / 2 | 43, 49 | port separation, overlap and conflict; model49 has external transition incidence |
| 15 | three-node upper loop row | 1 / 1 | 30 | isolated and shared-anchor loops, extra context, conflict, negative incidence and topology |
| 16 | three-node lower loop row | 1 / 1 | 30 | isolated and shared-anchor loops, extra context, conflict, negative incidence and topology |
| 17 | five-node upper loop row | 2 / 2 | 24, 30 | isolated and shared-anchor loops, extra context, conflict, negative incidence and topology |
| 18 | five-node lower loop row | 2 / 2 | 24, 30 | isolated and shared-anchor loops, extra context, conflict, negative incidence and topology |

## Experimental results

Each configuration below reports crossing pairs, total edge length in bp, drawing area in thousands of bp², full templates out of detected instances, and elapsed seconds, in that order. The instructed column gives verified crossing pairs and full templates; its other measures, actual Polish instruction, selected strategy and validation status are in the linked JSON. All 70 current configurations passed topology and geometry checks, comprising 20 each for baseline, default and instructed, plus ten lower-side runs. Each instructed run satisfied its request.

| Model | Baseline | Previous constrained | Improved constrained | Instructed crossings / full |
|---|---|---|---|---|
| [model01](build/quality/post/model01/default/result.json) | 0 · 2,843 · 394.1 · 8/14 · 0.060 | 0 · 3,127 · 426.4 · 14/14 · 0.512 | 0 · 2,873 · 399.0 · 14/14 · 1.415 | 5 / 14 |
| [model02](build/quality/post/model02/default/result.json) | 0 · 995 · 125.6 · 3/6 · 0.050 | 0 · 1,085 · 134.1 · 6/6 · 0.113 | 0 · 1,085 · 134.1 · 6/6 · 0.237 | 0 / 6 |
| [model03](build/quality/post/model03/default/result.json) | 0 · 633 · 79.0 · 3/5 · 0.051 | 0 · 703 · 80.3 · 5/5 · 0.080 | 0 · 635 · 75.3 · 5/5 · 0.142 | 0 / 5 |
| [model05](build/quality/post/model05/default/result.json) | 0 · 1,125 · 169.7 · 4/6 · 0.051 | 0 · 1,098 · 181.4 · 4/6 · 0.086 | 0 · 1,098 · 181.4 · 4/6 · 0.156 | 1 / 4 |
| [model06](build/quality/post/model06/default/result.json) | 0 · 1,093 · 135.5 · 6/8 · 0.050 | 0 · 1,037 · 160.4 · 6/8 · 0.094 | 0 · 1,037 · 160.4 · 6/8 · 0.164 | 0 / 5 |
| [model08](build/quality/post/model08/default/result.json) | 0 · 1,504 · 184.6 · 2/5 · 0.050 | 0 · 1,616 · 195.3 · 5/5 · 0.101 | 0 · 1,616 · 195.3 · 5/5 · 0.173 | 0 / 5 |
| [model09](build/quality/post/model09/default/result.json) | 0 · 1,155 · 128.3 · 8/8 · 0.051 | 0 · 1,278 · 137.2 · 8/8 · 0.099 | 0 · 1,156 · 128.3 · 8/8 · 0.185 | 0 / 8 |
| [model24](build/quality/post/model24/default/result.json) | 0 · 1,082 · 141.6 · 1/4 · 0.051 | 2 · 1,182 · 94.0 · 2/4 · 0.089 | 0 · 910 · 52.9 · 1/4 · 0.143 | 0 / 1 |
| [model30](build/quality/post/model30/default/result.json) | 0 · 1,841 · 271.7 · 1/6 · 0.051 | 8 · 1,949 · 195.2 · 2/6 · 0.093 | 2 · 1,426 · 115.8 · 2/6 · 0.160 | 0 / 2 |
| [model41](build/quality/post/model41/default/result.json) | 0 · 1,960 · 302.0 · 10/11 · 0.052 | 0 · 2,147 · 323.1 · 10/11 · 0.110 | 0 · 1,958 · 302.0 · 10/11 · 0.229 | 2 / 10 |
| [model42](build/quality/post/model42/default/result.json) | 5 · 1,944 · 245.6 · 13/13 · 0.052 | 5 · 2,098 · 262.5 · 13/13 · 0.107 | 5 · 1,945 · 245.6 · 13/13 · 0.218 | 6 / 13 |
| [model43](build/quality/post/model43/default/result.json) | 1 · 4,285 · 676.6 · 8/19 · 0.059 | 16 · 5,323 · 550.2 · 11/19 · 0.142 | 9 · 4,590 · 637.6 · 9/19 · 0.327 | 9 / 9 |
| [model44](build/quality/post/model44/default/result.json) | 0 · 2,181 · 300.3 · 5/9 · 0.059 | 0 · 2,117 · 315.4 · 7/9 · 0.103 | 0 · 2,117 · 315.4 · 7/9 · 0.226 | 0 / 7 |
| [model45](build/quality/post/model45/default/result.json) | 0 · 2,081 · 345.6 · 8/11 · 0.054 | 0 · 2,280 · 368.1 · 10/11 · 0.141 | 0 · 2,280 · 368.1 · 10/11 · 0.335 | 0 / 10 |
| [model46](build/quality/post/model46/default/result.json) | 0 · 2,418 · 469.6 · 7/12 · 0.054 | 1 · 3,076 · 502.3 · 10/12 · 0.130 | 1 · 2,441 · 469.6 · 10/12 · 0.303 | 1 / 10 |
| [model47](build/quality/post/model47/default/result.json) | 1 · 4,589 · 669.0 · 9/18 · 0.065 | 5 · 5,239 · 783.8 · 14/18 · 0.495 | 1 · 4,574 · 668.9 · 11/18 · 1.364 | 1 / 11 |
| [model48](build/quality/post/model48/default/result.json) | 0 · 3,586 · 544.1 · 9/14 · 0.057 | 0 · 3,916 · 573.0 · 14/14 · 0.204 | 0 · 3,916 · 573.0 · 14/14 · 0.411 | 4 / 14 |
| [model49](build/quality/post/model49/default/result.json) | 0 · 2,924 · 395.6 · 6/13 · 0.057 | 0 · 3,185 · 423.4 · 7/13 · 0.116 | 0 · 3,381 · 423.4 · 8/13 · 0.250 | 1 / 8 |
| [model50](build/quality/post/model50/default/result.json) | 0 · 6,583 · 1,184.4 · 20/26 · 0.070 | 13 · 8,884 · 954.4 · 21/26 · 0.481 | 3 · 6,293 · 1,121.2 · 22/26 · 1.364 | 3 / 22 |
| [model51](build/quality/post/model51/default/result.json) | 0 · 3,840 · 489.0 · 1/12 · 0.055 | 7 · 4,211 · 551.1 · 5/12 · 0.109 | 7 · 4,211 · 551.1 · 5/12 · 0.212 | 9 / 5 |

| Configuration | Models | Crossing pairs | Length (bp) | Drawing area (bp²) | Backward / vertical arcs | Full / partial / unmet | Time (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline | 20 | 7 | 48,663 | 7,252,028 | 17 / 0 | 132 / 80 / 8 | 1.10 |
| previous | 20 | 57 | 55,550 | 7,211,540 | 28 / 0 | 174 / 35 / 11 | 3.41 |
| default | 20 | 28 | 49,541 | 7,118,245 | 30 / 4 | 170 / 43 / 7 | 8.01 |
| instructed | 20 | 42 | 51,027 | 7,397,965 | 29 / 4 | 169 / 44 / 7 | 7.93 |
| below | 10 | 47 | 30,108 | 4,184,549 | 30 / 4 | 74 / 34 / 7 | 3.24 |

### What changed on the difficult models

| Model | Before → after crossings | Decision and cost |
|---|---:|---|
| 24 | 2 → 0 | A five-node reverse-directed loop row at p1 replaces a single feedback cut. Actual backward arcs increased by three, as expected from the reference. One ordinary template was lost. |
| 30 | 8 → 2 | Both loop rows share the p1 through path. Their connectors must pass through the same horizontal span when both returns are above. The fixed-column alternative had zero crossings and satisfied neither side-loop geometry. |
| 43 | 16 → 9 | Two port-separated reciprocals and one oriented six-ring are fully realized. Fixed baseline columns give three crossings but lose all three cycle instances. Four arcs are vertical and area increased about 87,329 bp². The p1 split is partial and the p3 join unmet. Neither is claimed as applied. |
| 46 | 1 → 1 | Candidate selection retains one crossing. Fixed baseline columns shorten the total route length about 635 bp at equal compliance. The six-ring lacks a reliable single-return orientation. |
| 47 | 5 → 1 | Preserving the baseline columns reduces the long crossing branches, with 11 full templates versus 14 before. This is the clearest ordinary-template trade-off in the corpus. |
| 50 | 13 → 3 | Baseline-informed insertion preserves more forward structure near p4 and p8. The strict-contract lexical candidate had 21 crossings; the winner has three and preserves the oriented four-ring. Both audited joins are partial. Length fell about 2,591 bp while drawing area increased about 166,824 bp². |
| 51 | 7 → 7 | The two accepted overlapping return motifs keep long arcs near p3. Fixed columns reach five crossings but lose both cycle geometries. Additional vertical ordering or a different return-side combination needs investigation. |

No default model increased its crossing count. Model49 gained one fully satisfied template at about 196 bp of additional route length. The precedence change at the p5/t7 reciprocal preserves the incoming sibling column at p5; the reciprocal itself has external incidence and cannot claim template 14. Instructed drawings are a different experiment: forcing a branch order can add crossings, including five in model01. The lower-side subset can be costlier because all motifs receive the same side preference. Current default time increased from 3.41 to 8.01 seconds for 20 runs (about 0.23 s more per model). This includes stricter contracts and extra measurements as well as candidate evaluation.

### Visual evidence

[Before/after sheet 1](build/quality/comparison-1.png) contains models 02, 05, 30 and 43. [Sheet 2](build/quality/comparison-2.png) contains models 44, 47, 50 and 51. The individual PDFs are under `build/quality/pre/modelNN/default/figure.pdf` and `build/quality/post/modelNN/default/pdf/figure.pdf`, beside their standalone TeX and TikZ sources. The sheets were inspected after PDF rasterization. Models 02, 05 and 44 retain their recognizable diamond or return geometry. Model30 visibly separates two rows of returning transitions. Model43's upper lanes still crowd each other and some labels approach nearby arcs. Model47's branches are easier to trace; model50 has fewer long diagonals through its middle. The crowded model51 center looks essentially unchanged.

[Templates 13–18 at both orientations](build/quality/new-templates.png) shows separated attachments on reciprocal arcs and the reverse-directed loop rows. Examples for 13/14 are in `build/quality/templates/reciprocal-loop/{below,above}/`, and 15/16 in `build/quality/templates/four-node-side-loop/{above,below}/`. Examples for 17/18 are in `build/quality/post/model24/{default,below}/pdf/`. The lower model24 drawing also shows why complete local geometry does not guarantee global readability: the external entry and exit paths cross connectors on that side.

## Acceptance assessment

| Criterion | Status | Evidence |
|---|---|---|
| Existing regression behavior | Met | Initial 168 passed; one explicit migration of the outdated mandatory-skip assertion |
| New automated tests | Met | 193 passed overall; metric, fan, side-loop and candidate-selection regressions |
| Baseline supports all supplied models | Met | 20/20 success, exact exported topology and checked geometry |
| Unified mode supports defined scenarios | Met | 20/20 defaults, 20/20 instructed, 10/10 lower-side cyclic runs |
| Cyclic user constraints | Met | All ten cyclic instructed reports pass final verification and readback |
| Vertex and directed arc multiplicity | Met | Independent ID set and directed Counter comparisons in the corpus driver |
| Successful results pass validation | Met | Production geometry checks precede selection; exported geometry checked again |
| Mandatory instructions retained | Met | All 20 satisfied, no violations; synthetic contradiction and override tests |
| All eighteen definitions | Met | Contract and coverage tables |
| Integration of 13–18 | Met | Shared placement and ranking API, six rendered examples |
| Orientation variants | Met | Synthetic upper/lower tests and lower-side corpus |
| Multiple and overlapping instances | Met | Shared-anchor model30, model43 reciprocals, mixed and overlapping synthetic fixtures |
| Complete geometry for full claims | Met | Per-requirement final checks, including horizontal orders, midpoint and attachment tests |
| Rejections and partial geometry | Met | Separate proposed, accepted, status, reason, compliance and checks in schema 2 |
| Four orientation discrepancies | Met | Two model43 and two model50 final-coordinate regressions and explicit outcomes |
| Production metrics | Met | Adaptive flattening, direction, satisfaction, bounds and synthetic intersection fixtures |
| Common comparison metrics | Met | Baseline and both constrained configurations evaluated with the same definitions |
| Measurable improvement | Met | Default crossing pairs 57 → 28, length 55,550 → 49,541 bp |
| Seven difficult models analyzed | Met | Candidate and geometry comparison above |
| Deterministic bounded selection | Met | Three named strategies, fixed tie order, fixed retry limit, repeatability checks |
| Hard requirements preserved during optimization | Met | Invalid candidates excluded before scoring; mandatory tests and readback |
| Regressions disclosed | Met | Per-model tables and discussion of compliance, backward edges, area, length and runtime |
| Corpus reproducible | Met | Configurable CLI, archived reference, software versions and explicit PDF switch |
| Structured metrics | Met | Version-2 per-render JSON and aggregate corpus JSON |
| Before and after retained | Met | Separate pre/post directories; historical geometry remeasured without regeneration |
| TikZ and PDF evidence | Met | Eight before/after pairs, complete current corpus and six motif examples |
| Documentation | Met | README, geometry contract and this report |

## Limits and next stage

The objective is a local design choice. It does not optimize the Pareto frontier, and its cycle-first preference can favor a less legible drawing. The crossing metric excludes all incident arc pairs and has no treatment of label ink. Spline clearance remains sampled. Greedy merging, bounded ring recognition, one chosen through path, and a single global side setting can miss feasible alternatives. Three candidates and quadratic arc-pair comparisons were practical on these small nets; scalability on larger models was not benchmarked. External Graphviz and TeX subprocesses still rely on caller-managed timeouts.

Proceed to **Extended Constraint System & Natural Language Interpretation**. The common API is stable enough to add explicit left/right and ordered groups one relation at a time, retaining provenance and final checks. Equal spacing needs a distance contract and tolerance tests. Per-loop orientation needs stable motif identifiers to disambiguate overlapping returns. More flexible Polish wording and a future LLM interpreter should target the same validated representation. Establish interpreter fixtures with ambiguous references, contradictions and equivalent wording before comparing interpreters.
