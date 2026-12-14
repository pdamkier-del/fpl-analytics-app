# Agent workflow

## Before working
- Read root STATUS.md for current operational references, frozen research candidates and release blockers. Verify its dated observations against live receipts; do not assume main is the deployed runtime.
- Inspect current branch, HEAD, working tree and relevant existing documentation. Do not overwrite unrelated changes or assume main is the active research branch.
- Read existing local AGENTS.md files and project-specific instructions; preserve more specific rules.
- Identify the requested outcome, scope and validation plan.

## Project-specific rules
Preserve current MM/PM/TS behavior and locked parameters unless explicitly asked. Verify actual model versions, data timestamps, forecast archives and live app routes from code. Prevent temporal leakage; use chronological validation, regression tests and baseline comparisons. Never commit private user data or runtime artifacts.

## Standing development principle: composable model operators
- Read [MODEL_LAB_MASTERPLAN.md](MODEL_LAB_MASTERPLAN.md) for the phased development roadmap. It is a provisional plan, not authorization for a wholesale rewrite or simultaneous implementation.
- User-approved direction (2026-11-28): continue research throughout the season using modular, versioned operators rather than rewriting the production pipeline. Production, frozen prospective observation and experimental Model Lab are separate execution tracks.
- Reuse existing model interfaces and research registry (PR44, PR45, C1, PR66) before introducing new abstractions. First wrap the current MM B, PM vFinal, TS v3 and TS v4.1 without numerical changes; verify identical baseline outputs on original archived inputs and shared draws.
- Declare each operator's typed input/output schema, version, configuration, source revision, dependencies, units, player/fixture identity, information cutoff, RNG/scenario semantics, and failure behavior. Preserve joint PM scenarios; never replace them with independent marginals silently. Reject incompatible compositions.
- A model composition is a versioned manifest of operators, parameters and input hashes. Evaluate one changed component against a fixed control before studying interactions. Separate historical development from untouched prospective evaluation; no mid-trial tuning or silent promotion.
- Experimental operators may run offline or in an isolated Model Lab, with resource limits and reproducible evaluation. Do not execute every candidate in the live Render request. Cache only immutable, identity-matched artifacts. New operator registration must not change the default production composition or existing prospective trials.
- First complete and verify Neon private persistence and the PR66 observation trial prerequisites. Then audit existing interfaces, add a minimal registry and adapters, prove parity, and only then add optional Model Lab composition selection. Do not redesign or migrate the live system wholesale.
- Record negative results and operator compatibility, and require explicit reviewed release approval before changing production. No private manager payload in GitHub or public artifacts.

## Validation and handoff
- Run relevant existing tests when possible; report commands, results and any unavailable checks honestly.
- Record decisions, changed files, commit/branch, tests, unresolved issues and next reproducible step in the existing project log or status document. If no such document exists, use STATUS.md when recording the first real handoff.
- Reuse existing theory, roadmap and research logs rather than create competing copies. Keep documentation aligned with the actual branch.
- Do not silently change model parameters, delete files, expose credentials, deploy or merge branches outside the requested scope.
- Provide a concise handoff so another agent can resume from the recorded state.
