# Reference components for Codex prompts 3 and 4

Prepared independently of the active historical replay task. These are small, dependency-free reference implementations, not deployed Model Lab modules. Selectively copy/adapt them after reviewing the successor to PR83; do not merge the entire handoff branch.

## Tests

From this directory:
```sh
python -m unittest -v test_weight_expression test_experiment_batch
```

15/15 passed locally on 2026-11-30 (7 expression, 8 batch). The exact tested blobs are:
- weight_expression.py: 32f452c5c641f98a97b591b0fdc9aa2d14a6fcc0
- test_weight_expression.py: ccecb076116d3bf66c9569dd67caa23eaf9acd6f
- experiment_batch.py: 10046ecb56708f08c190da885c51e7f8ec02525d
- test_experiment_batch.py: 99b513ff2df2e6c1b76c9e28846fac9a23966fcc

## Prompt 3: safe weight expressions

`compile_weights(tree, parameters)` returns a canonical expression manifest, SHA-256 identity and six dimensionless weights for k=0..5. Its bounded AST is a starting point for the approved TS replacement slot, not a generic unit-aware mathematical language. Retain the current rho=.6/.9 operator unchanged.

Review PR83 `model_lab/engine/worker.py::plan`: it validates the weekly forecast and manager state, binds the pinned manager runtime and enters original_decision_clock and scoring contexts, invokes run_live_locked_ts.run as control, and invokes service.preview_manager_job.research_plan for rho=.9. Any custom weights require a new versioned, reviewed operator, preserving the existing shortlist suffix, accounting rules, original inputs, scenario scorer, isolated process and nomination/first-action verification. The AST prototype does not authorize or execute that operator. Test actual default parity on archived GW13–18 and compare against builder_experiment_oracles.json. Do not compare unlike weighted objectives as efficacy. General units, continuous domain proofs, upstream MM/PM feature changes and fitting remain outside this prototype.

## Prompt 4: response sweep

`experiment_batch.plan` builds an ordered, content-identified reference plus candidate list, limited to a single intervention family and at most 12 total requests. `attempts(runner, manifest)` yields (attempt_record, result_or_none). It uses the actual PR83 request/result schema names and runner.run(request, timeout=...), and can reuse the same runner's in-process stage cache. Only the runner validates intervention-specific capabilities; unsupported values are intentionally allowed into the planned list so the runtime can record rejection. The prototype itself does not extend the allowlist.

Illustrative integration (not executed with real FPL archives):
```python
from model_lab.engine.workspace import WorkspaceRunner
from model_lab.engine.archive import RuntimePaths
from experiment_batch import plan, attempts

runner = WorkspaceRunner(paths)  # paths: existing verified RuntimePaths
ref = runner.reference
manifest = plan(ref["id"], ref["origin"], fixture_uuid,
                [{"kind": "ts", "rho": .9}, {"kind": "ts", "rho": .6}])
# Persist the manifest before starting.
for record, result in attempts(runner, manifest):
    # Persist record immediately, not only after the entire sweep.
    # Preserve the verified result and use existing signing/import flow.
    pass
```

Use existing registry and signed result mechanisms, not a new untrusted result store. Source PR83: model_lab/engine/workspace.py and engine/worker.py; ContractError inherits ValueError. WorkspaceRunner is the authority for archive, runtime, capabilities and authenticated artifacts. The prototype checks response schema/request/digest but a digest alone is not a trusted signature or proof. The caller owns persistence and signing. Include status of planned-but-not-run requests if stopped. Timeout is per stage, not total batch time. Record operational metadata separately from deterministic configuration identity. Unexpected I/O or internal exceptions may propagate; add safe logging and recovery at integration boundaries. Adapt single-family kinds/schema for the reviewed P3 operator when it exists. Keep historical evaluation and predictive comparisons in the existing separate evaluator. No historical fitting, official score calculation, parallel jobs, live execution, durable journal, or true FPL run is implemented here.

Run actual runtime acceptance tests and browser integration before declaring either component delivered. Use PR83_HISTORICAL_DELTA.md and FIVE_DELIVERY_QUEUE.md to sequence the work.

## Prompt 3: scalar units and dependency validation (additional prototype)

`math_contracts.py` adds `infer_unit(tree, symbols)` and `validate_graph(nodes, external, operators, ports)`. Twelve local unittest methods passed (7 unit tests, 5 graph tests) in a separate container. Verified Git blobs: math_contracts.py e9f569832ed816e17d2ecf8f3665a96d68c298be; test_math_contracts.py bfc0f643804b646c82dd95d219225e4f3f2e7466. Run `python -m unittest -v test_math_contracts` in this directory. This is additive to the prior 15 prototype tests; no actual Model Lab integration or real worker test was executed for these files.

Source review at PR83 f99da30d1148b4f7ec9a15b39a185ff80b1a5189:
- model_lab/engine/contracts.py::Port already declares mathematical_type, unit, dtype, dimensions, domain, identity, cutoff, scenario_order; validate_port compares the full canonical contract. Keep that contract authoritative. The illustrative Port dataclass here is NOT a replacement for it. In production graph checks use full existing port contract, including domain and cutoff. Current operator versions already validated by engine/operators.py::configuration and validate_composition, and current catalogue uses TopologicalSorter and catalog_contracts.py::validate_lineage/REQUIRED_FIELDS. Reuse those; do not make a parallel operator registry or weaken the exact three-stage phase1c manifest validation.
- The scalar unit map uses explicit semantic bases, e.g. physical_minute vs official_minute; no inference from loosely named catalogue strings. Add reviewed mappings with source and version (including scale and clock). A rate per 90 physical minutes is not a rate per minute; convert by the appropriate factor explicitly. Probability and weight are dimensionless but not interchangeable as semantic ports. Domain/range, dtype, axes, aggregation, actual identity values, source hashes and cutoff remain separate checks. Unknown unit/scale is blocked, never silently dimensionless. Structured/mixed ports are not scalar unit expressions. Exponent inference checks units, not whether a numerical power is real or defined.
- For first TS function slot, compile_weights and scalar unit inference can share the same bounded AST. Existing prototype compiler canonicalizes literals to float, whereas the dimensioned-power rule expects an integer literal: if/when integrating dimensioned expressions, settle one versioned canonical integer-power representation and parity tests before reuse. No need to introduce dimensioned arithmetic into the first dimensionless TS slot. Use existing runtime numerical guards as well.
- Graph prototype checks one output per stage, named inputs, semantic equality, registered version, unknown dependencies, cycle, and coarse forecast/evaluation phase separation. external/ports/operators must be trusted server-built inputs; never accept caller-defined permission or phase metadata. Its equality is not proof of actual compatible origin/fixture/player/draw values; existing authenticated dispatcher and archive validation remain mandatory. Multi-output operators, actual artifact identities, time-layer graph and lagged state require explicit reviewed extensions. No arbitrary new operators or permission grants. Do not silently drop cycles by labelling an edge lagged; time-dependent recurrence needs its own contract and initial state.

Reuse this code selectively for static Builder validation and regression cases. Run it against actual catalogue bindings and existing port objects after adaptation, preserve REQUIRED_FIELDS checks and all existing phase1c/Workspace regressions. Keep offline/local trust boundary and separate scientific validation.

## Prompt 3: TS weight-path adapter (additional tested prototype)

`ts_weight_adapter.py::plan_weighted(planner, state, meta, origin, gw, config, weights, horizon)` implements the isolated weighting replacement seam, modeled on service/preview_manager_job.py::research_plan at manager pin 5984798ac567340f9693c489c24b08f7f0e7d26a. Seven unittest methods passed locally on 2026-11-30 using a planner test double (0.002 s). Exact tested blobs: 25ea1c2153b73a736359e43021e651c0394ed304 (adapter), 611688327e788c208373d0acfbad39b87addc808 (tests). Run `python -m unittest -v test_ts_weight_adapter`. No original archive or actual planner execution was performed. Previous 27 prototype test methods plus these seven = 34, not a combined latest full-suite rerun.

Integration path (new reviewed versioned research operator only):
1. Keep PR83 fixed PLAN operator and .6/.9 contracts unchanged. In a new worker's validated configuration, use compile_weights; bind expression/config/runtime/port identity and exact evaluated weights to manifest and cache. Use existing engine/archive and contracts to validate full weekly samples, authenticated provenance and synthetic manager state. Keep manager code untouched.
2. Reuse model_lab/ts/adapter.py::bind, scoring and model_lab/ts/replay.py::original_decision_clock as current worker.py::plan does. Original clock/context patches are process-local; only one request per isolated worker, no concurrent monkeypatch calls. Use existing original run_live_locked_ts.run control to obtain reference manager identity, project(forecast), parse_state(raw,meta,gw,decision_at), and exact frozen cfg() from run_joint_fh_wc_stopping_replay.py. Verify pinned runtime/code and all config fields via existing contracts; prototype checks only relevant shortlist/cost/chip constraints, not every planner option. Do not expose planner injection to browser/untrusted callers.
3. Pass actual transfer_planner module, state, meta, origin, gw, frozen cfg(), validated weights and forecast['gws'] to plan_weighted inside existing scoring context. It replaces only objective/beam weights while patching both shortlist entry points with original absolute suffix from cfg().weights. Validate horizon completeness, result weights, path GW sequence, official hits, uncertainty penalty, per-action FT transition and objective reconciliation. Short horizon slicing has synthetic test; current archive scope remains GW13–18. Reuse planner.clone_state, execute_first_action and optimize.plan_squad to obtain first action/lineup. Preserve nomination, legal state, forecast and manager identity validation in dispatcher; prototype does not independently validate squad/bank/roster or chain FT continuity.
4. Exact .6 parity needs original cfg().weights bytes; pow(.6,k) vs original literal weights may differ by roundoff. Do not silently normalize arbitrary candidate weights. Define explicit reference-vector handling with provenance and run exact structural/path/float parity for reference; .9 compare against original research_plan. Verify the fixed shortlist ranking trace and both existing synthetic squads using original archive. Run a real custom blend on same inputs, verify objective independently. Tests with mocks check suffix forwarding, invalid configs, result mismatches, cost/FT and restoration on error; they do not prove numerical TS parity or improvement. New operator and certificate validation must be explicitly reviewed and extend allowlist and signed import schema, not bypass existing validation. Never claim comparable performance from unlike objective weights.
5. P3 UI exposes approved expression and evaluated weights; graph first, real signed execution/import second. Existing WorkspaceRunner cache should reuse MATCH/WEEK when only TS weighting changes. Need actual browser, runtime and parity tests. If P2 changes runtime schema, adapt after review; no production edit or merge from this reference implementation.
