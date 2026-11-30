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
