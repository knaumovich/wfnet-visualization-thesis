# WF-net — Architecture Consolidation Stage

**Implementation specification for Codex**  
**Project:** `inżynierka` — *Generowanie wizualizacji modeli workflow net z ograniczeniami opisanymi w języku naturalnym*  
**Stage objective:** unify template-based and user-constrained layout for acyclic and cyclic workflow nets without regressing existing functionality.

## 1. Project context and starting point

The final engineering project must accept a workflow net in DOT format and optional natural-language layout instructions, interpret the instructions as formal geometric constraints, compute a readable layout that respects the original network, and export a standalone LaTeX/TikZ drawing (optionally compiled to PDF). A later stage will compare rule-based and LLM-based interpretation using the same layout engine.

Relevant reference files in the project or supplied alongside it:

- `README.md` and `Codex_WFNet_Start.md`: existing implementation, commands and earlier requirements.
- `wfnet-templates.pdf`: the supervisor's 18 visualization templates. Treat the original diagrams as authoritative for template geometry.
- `model2.tex`: reference TikZ visual style.
- `modele_dot/`: the 20 supplied DOT models.
- `examples/`: existing Polish instruction examples.
- `wfnet/` and `tests/`: current implementation and regression suite.

The audited archive contained 125 passing tests, 20 valid input models (10 acyclic and 10 cyclic), a working DOT-to-TikZ/PDF baseline for all 20, rule-based layout for the 10 acyclic models, and specialized cycle layout for `model05`, `model06`, and `model44`. Templates 1–8 and selected instances of 9–12 are implemented. The current text parser supports `Above` (including below), `SameRow`, and `SameColumn` through four Polish sentence forms. There is no LLM interpreter yet.

These are observations from the audited snapshot, not assumptions about the current working tree. Verify the actual checkout before editing. If it has evolved, preserve newer correct functionality and reconcile this specification with the actual code. Do not overwrite unrelated user changes.

## 2. Why this stage is necessary

The audit identified architectural rather than stylistic technical debt:

| Current component | Problem to address |
|---|---|
| `wfnet/__main__.py` | `--constraints` is restricted to rules mode; cycle-side selection is separate. |
| `wfnet/resolution.py` | `resolve()` rejects cyclic networks; `placement()` treats all original arcs as strict left-to-right rank requirements. Even feasible same-column requests can be rejected as layout limitations. |
| `wfnet/layout.py` | Templates 1–6 use relations, while diamonds 7–8 use separate coordinate post-processing. `relation_holds()` implicitly treats unknown relation types as same-row. |
| `wfnet/cycle_layout.py` | Specialized layout requires exactly one supported ring and an unambiguous return transition whose removal leaves an acyclic WF-net. Selecting the upper side reflects the entire drawing. |
| `tests/drawing_checks.py` | Useful clearance and routing checks are available to tests but not systematically enforced by a shared production validator. |

Adding more cycle-specific renderers on top of this architecture would make later template and natural-language features difficult to combine and evaluate.

## 3. Scope and non-goals

This stage is **architecture consolidation**, not a complete implementation of the thesis.

Required: one constrained-layout execution path for DAGs and cyclic WF-nets; a separate ranking representation; composable template preferences and explicit user constraints; shared relation validation; common final routing and validation; deterministic diagnostics; regression and corpus tests.

Do **not** implement templates 13–18 in this stage. Do not add a new LLM API, a GUI, a full Polish NLP parser, a complete benchmark, or unrelated packaging/CI changes. Do not introduce a heavyweight optimization library unless the existing approach cannot meet the requirements and the trade-off is demonstrated and documented. Avoid broad rewrites and abstractions without a concrete use case.

This stage should prepare an extensible foundation for those later features, not claim that they already work. In particular, rendering a cyclic network with generic constraints is different from recognizing and correctly applying every cycle template.

## 4. Target architecture

```text
DOT parser / WF-net validation                  Existing Polish interpreter
              |                                            |
       Original Network                              User Instructions
              |                                            |
    Structural analysis / template detection               |
              |                                            |
    Ranking model + template proposals --------------------+
              |
    Unified constraint resolution / placement plan
              |
    Coordinate placement (common engine)
              |
    Fixed-position routing of ORIGINAL network arcs
              |
    Final structural and geometric validation
              |
    Render result + structured decisions / diagnostics
              |
    Existing TikZ / optional PDF exporter
```

Keep the original `Network` as the source of truth. A ranking model may omit, reverse, or relax arcs **for coordinate computation only**. Never use these synthetic arcs for export or claim that they are changes to the WF-net. Retain all original node IDs, types, labels and directed arc multiplicities.

The baseline renderer remains an independent control configuration. Legacy entry points should be retained for compatibility, but must not be the only way to run specialized algorithms. A unified mode must execute a common pipeline, not simply dispatch to the old rules or cycle renderer depending on whether a graph is cyclic.

## 5. Implementation requirements

### 5.1 Establish the regression baseline first

- Inspect the source modules, README, test fixtures and existing generated examples. Locate the reference files rather than assuming a particular path.
- Run the full existing test suite before modifying code. Record Python, Graphviz and LaTeX versions, pass/fail/skip counts, and any environment limitation.
- Run the 20-model baseline corpus and the existing model02, model05, model06 and model44 demonstrations where tools are available. Record representative geometry and output behavior.
- Preserve pre-existing behavior unless deliberately superseded by the new mode. Do not delete, weaken, skip or rewrite tests merely to obtain a green suite. If an old test encodes a deliberately changed public contract, explain the change and retain equivalent regression coverage.

### 5.2 Decouple topology from ranking

Introduce a small, explicit representation of layout-ranking decisions, separate from the original graph. The exact data classes and filenames are implementation decisions; reuse the current `Network`, `Layout`, `Box`, `Route` and helper functions wherever practical.

- Identify cycles deterministically, using SCCs or an equivalent documented graph algorithm. Handle multiple, overlapping and disconnected-from-each-other cyclic components within a valid WF-net.
- Build a ranking policy that does not require the original graph itself to be acyclic. Use supported return-motif information where it is reliable; for other cycles choose a deterministic layout-only strategy (e.g. feedback-arc relaxation or SCC-based ordering).
- Record which original arcs were relaxed for ranking and why. Do not label arbitrary relaxed arcs as semantic return transitions.
- Detect rank-group cycles after column merges, not only before merging. Treat rank conflicts as layout-policy issues, not automatically as contradictory user requirements.
- Preserve the existing left-to-right aesthetic whenever feasible. A vertical or backward arc is permitted in the unified mode if required by compatible explicit geometry. If the heuristic cannot realize a request, return a specific layout limitation, not a false claim of mathematical infeasibility.
- Avoid enumerating every possible simple cycle of a general graph. Keep structural analysis deterministic and bounded in scope.

### 5.3 Consolidate the constraint contract

Reuse the existing immutable relation classes and instruction provenance. Make the handling of every supported relation explicit in validation, resolution, application and final verification. Unsupported relation types must fail explicitly, never fall through to `SameRow` or be silently dropped.

Distinguish:

- **Hard invariants:** original topology and labels, valid geometry and routing, mandatory user constraints.
- **Soft preferences:** structural templates, default forward progression, compactness and similarity to baseline.

Preserve existing geometry conventions: upward Y, bp units, `ALIGN_TOLERANCE` (0.01 bp), and the current shape-boundary gap for `Above` (36 bp), unless a justified change is explicitly documented and tested.

A true contradiction (e.g. `A above B` and `B above A`, or forced coincident distinct vertices) must be distinguished from an algorithmic limitation. Preserve line number and original instruction text in diagnostics. Validate unknown IDs and malformed relations before placement. Do not silently drop mandatory instructions.

Design the interface so that future relation types (left/right, ordering, equal spacing) and an LLM interpreter can be added without modifying unrelated components. Implement only minimal internal relation types needed for existing templates; no new public language features are required now.

### 5.4 Integrate templates through a common placement contract

Keep existing detection logic in `templates.py` where suitable. Normalize detected template instances into identifiable proposals with member IDs, geometry requirements, priority, provenance and an applied/skipped outcome.

- Templates 1–6: preserve current chain and split/join alignment semantics.
- Templates 7–8: reuse diamond recognition and centering. Express midpoint geometry as a shared relation or a well-defined proposal evaluated through the same acceptance/validation contract. A carefully isolated post-placement phase is acceptable; do not require a general optimizer merely for symmetry.
- Templates 9–12: preserve supported forward rows, shared columns and return-side geometry for existing successful cases. Use the existing orientation logic where it can identify a reliable local motif. Allow multiple compatible local proposals in one network instead of globally requiring exactly one ring. Ambiguous or unsupported orientations may be skipped with a reason; the unified layout must still attempt generic constrained placement.

Explicit user geometry takes precedence over template defaults. A template with several required relations must be accepted as a coherent unit, or report precisely which optional sub-feature was skipped. Never report a template as fully applied when its required geometry is absent. Treat conflicts between overlapping templates deterministically. Keep the existing greedy heuristic if adequate; global optimality is not required.

Remove global reflection as the mechanism for switching a return motif's side in the unified path. Encode the upper/lower choice through local geometry (such as `Above` relative to the relevant forward row). Other nodes may move if necessary for valid placement, but unrelated mandatory relations must remain satisfied.

### 5.5 Provide one constrained-layout API and CLI mode

Add a shared orchestration entry point (e.g. `constrained_layout(net, instructions=(), ...)`) and a result object that contains the layout, detected/applied/skipped template proposals, ranking decisions, and validation status. Names may be adapted to existing code.

Expose an additive CLI mode to avoid unnecessary breakage in this stage:

```bash
python3 -m wfnet render modele_dot/model02.dot --mode constrained \
  --constraints examples/t3_above.txt --out build/consolidation/model02 --pdf

python3 -m wfnet render modele_dot/model05.dot --mode constrained \
  --constraints examples/cycle_constraints.txt --out build/consolidation/model05 --pdf
```

Create `examples/cycle_constraints.txt` with verified valid IDs from model05, rather than assuming arbitrary IDs. The new mode must work without a constraint file and with the existing supported Polish syntax. If `--return-side` is supported in the new mode, document its scope and precedence; it must not override explicit mandatory relations. Do not invent a new natural-language cycle-reference grammar at this stage.

Preserve existing `baseline`, `rules`, `cycle` and `inspect-cycles` commands and their established behavior during this migration, including documented limitations of legacy modes. Factor shared implementation out rather than copying the old algorithms wholesale. Document `constrained` as the primary route for future development. Legacy modes may become thin adapters where this can be done without breaking their contract.

### 5.6 Use shared routing and a production validator

After coordinates are finalized, route the original graph using the existing fixed-position Graphviz/Neato mechanism. Ensure invisible ranking edges and temporary reversed arcs never enter the exported layout.

Extract or adapt useful logic from `tests/drawing_checks.py` into a production module (e.g. `wfnet/validation.py`). Production code must not import tests or pytest. Test helpers may call the production checks, but retain independent assertions for key invariants.

Check every successful unified result for:

- exact original node set and directed arc multiset (`Counter`, not just arc count);
- finite coordinates, positive node sizes, complete and finite cubic routes with valid endpoints;
- no overlapping node shapes and no routes intersecting unrelated node interiors, using documented numerical tolerances and sampling assumptions;
- every mandatory relation satisfied after routing;
- every reported applied template satisfying its documented required geometry.

A validation failure must not be published as a successful constrained visualization. An explicitly reported failure is preferable to silently returning an unconstrained baseline. If retrying with relaxed soft preferences, re-check mandatory geometry and report the relaxation.

Edge-edge crossings, drawing area and external label overlap can initially be diagnostic metrics or documented limitations, not universal hard failures. Do not assert exact collision-free routing from approximate sampling alone. Full label-aware layout and optimization are later tasks.

### 5.7 Provide minimal structured reporting

Write a machine-readable `result.json` for successful unified renders, with a schema version and at least:

- mode, source model, node/arc counts;
- normalized user constraints and their satisfaction status;
- template instances, members, applied/skipped status and reasons;
- ranking-relaxed arcs or equivalent ranking diagnostics;
- final validation outcomes and warnings.

Keep existing human-readable CLI and TikZ diagnostics. Use deterministic ordering. Do not include timestamps or temporary absolute paths in deterministic artifacts unless isolated from reproducibility comparisons.

Integrate `result.json` into the existing transactional output mechanism in `__main__.py` so a failed run cannot overwrite the previous successful report or drawing. Preserve the existing documented behavior for a first-time PDF compiler failure, and prevent stale success reports from surviving a different successful render. Failure diagnostics should distinguish invalid input, unsupported instructions, true contradictions, layout limitations, routing/validation failures and compilation failures; do not require a full exception-framework rewrite.

## 6. Suggested implementation order

Complete and test each increment before starting the next. Prefer small coherent edits over a single large rewrite.

1. Baseline verification; explicit relation validation and regression tests.
2. Separate original topology from ranking; deterministic cycle-aware ranking tests.
3. Shared placement/resolution API; common handling of user constraints and template proposals.
4. Integrate existing diamond and return-cycle semantics through the common contract.
5. Add unified CLI, final validation and structured reporting; preserve transactional publication.
6. Run the corpus and new synthetic regression cases; inspect representative drawings and update documentation.

If a step requires an algorithmic change beyond the existing heuristics, implement the smallest defensible solution, explain its limitations and test it. Do not spend this stage attempting to solve general graph drawing optimally.

## 7. Acceptance tests / definition of done

### A. Existing functionality

- [ ] All pre-existing regression tests pass (125 in the audited snapshot; use the actual checkout count). Report any genuine dependency skips separately.
- [ ] Baseline renders all 20 models, preserving topology and style.
- [ ] The existing acyclic rules, cycle and inspection examples remain reproducible.
- [ ] A conflicting or failed render preserves previously successful output artifacts.

### B. Unified functionality

- [ ] `--mode constrained` attempts all 20 supplied models without rejecting a graph merely because it contains cycles.
- [ ] Target: 20/20 valid constrained-mode renders without instructions, including all 10 cyclic models. Generic valid layouts with honestly reported skipped templates count; an unvalidated or silent baseline fallback does not.
- [ ] Run at least one independently chosen, structurally meaningful and feasible existing-language instruction scenario on **each** model, including each cyclic model. Target: 20/20 successful verified layouts. Record the actual instruction and expected relation per model; do not choose only tautologies or silently replace failed cases.
- [ ] Reproduce both `model02` t3/t4 orders and preserve template 4 alignment of t5/t6 where compatible.
- [ ] For `model05`, `model06`, and `model44`, verify that the new mode retains the supported cycle-template geometry when there is no conflicting user instruction. Test both return sides through the API or CLI, and test a compatible user instruction in the same execution.
- [ ] Demonstrate local cycle-side selection in a network with an unrelated vertical user requirement; switching the side must not violate that requirement.
- [ ] Exercise a feasible same-column instruction involving directly connected nodes (e.g. model02 p0/t1), preserving topology. This is a new unified-mode target; the legacy mode may retain its documented forward-order limitation.
- [ ] Include synthetic fixtures for two cycles, overlapping cycle candidates, an unsupported loop motif, and mixed templates with shared nodes. Ensure the unified path never requires exactly one recognized cycle to proceed.
- [ ] Test explicit user constraints overriding incompatible template preferences, vertical contradictions, forced coincidence, unknown node IDs and unsupported relation types.
- [ ] Test deterministic repeated layout and report generation in a fixed environment; compare normalized geometry/reports, not PDF bytes with volatile metadata.
- [ ] Every successful unified result passes final validation, and all skipped preferences have explicit reasons.

### C. Evidence and honest completion status

- [ ] Produce a per-model table covering baseline and unified-mode results, cycle status, constraint scenario, topology preservation, validation, and applied/skipped templates. Include errors for failed cases.
- [ ] Generate representative `.tikz`, `.tex`, `result.json` and, when LaTeX is available, `.pdf` outputs for model02, model05/model06, model44 and at least one formerly unsupported multi-cycle model.
- [ ] Inspect representative drawings (e.g. rendered PNG previews) for obvious regressions in routing, spacing, labels and template geometry. Distinguish visual inspection from automated geometric checks.
- [ ] Document commands, new mode, ranking policy, priority rules, known limitations and the path for adding templates 13–18.

Targets are acceptance criteria, not permission to fabricate successes. If a target is unmet, identify the exact model and reason, keep correct existing behavior intact, and report the stage as partial rather than complete. Do not relax mandatory requirements, alter the supplied dataset or weaken validators to reach a numerical target.

## 8. Required final report

After implementation, provide a concise but evidence-based report containing:

1. Architecture before and after, including how cycles and user constraints now coexist.
2. Files changed and the purpose of each substantive change.
3. Ranking and constraint policy, including deterministic tie-breaking and how conflicts are classified.
4. Full test commands and actual before/after pass/fail/skip counts.
5. Corpus results table (20 models), including real instruction scenarios and failures.
6. Paths to generated representative outputs and reports.
7. Remaining limitations, unresolved acceptance criteria, and any decisions or trade-offs made.
8. Recommended next stage, limited to completing template coverage and extending the constraint system once the unified foundation is stable.

Do not claim all 18 templates, full natural-language understanding, LLM support or a completed thesis unless those features actually exist and have been verified. Do not modify the source DOT dataset or reference diagrams to make tests pass. Do not commit unrelated files, secrets, caches or bulk generated output unless the user specifically requests it.
