# Model Lab – parameter- og beregningshandoff (2026-11-30)
Supplerer EVALUATION_HANDOFF.md. Kildeaudit ved PR81 SHA 8a3eda502d040880ce87556e519957af05fdd262, ikke ny runtime, ingen modelændring. Codex skal først aflevere sin eksisterende Library-opgave.

## 1. Genbrug kataloget, ikke en ny parameterliste
model_lab/catalog.py: factors(), parameter_library(), load_public_library(). factors flattens numeriske leaves (int/float, ikke bool) i mm.designs/mm.physical, pm.parameters inkl frozen_models.value, ts composition.configuration/component_parameters. PM frozen fit filer verificeres med sha256, json_path, check_subset, consumer IDs. Audit af JSON-kilder gav 65 MM, 248 PM, 30 TS = 343 numeriske leaves, ingen identiske rå parameter-ID'er mellem disse kataloger ved denne pin. Ikke 343 frie parametre: vektorer, normalisering, træningsstatistik, tællinger, scores, seeds, regler og inaktive værdier indgår. Brug model+ID+version som stabil identitet. factors.kind (fixed/estimated_frozen) er ikke editability. Categorical/bool settings er ikke med i numeriske leaves; bevare deres oprindelige kontrakt. Kataloget har ikke en generisk runtime setter.

Tilføj capability metadata som et separat lille register keyed på katalog/definition-ID og version, genereret ind i fælles Library export. Default read-only. Distinguish:
- mathematical preview (reviewet ren funktion med domæne/enhed, ingen påstand om ændret runtime),
- hypothetical input override,
- allowed executable model configuration,
- requires upstream refit/rebuild or new operator,
- protected invariant/rule/reproduction parameter,
- inactive/unknown.
Ikke automatisk sliders på alle 343. Fittede coefficients, feature scales og prior strengths bør bevares i deres grupper; fit hyperparameter ændring kræver ny fit på korrekt træningssplit. Vis fit metadata og dokumenteret consumer, ikke falsk dynamisk relation. Read-only parameterværdier skal fortsat være tilgængelige.

## 2. De eneste nuværende interventioner (phase1c)
Kilde: engine/operators.py::configuration, composition, validate_composition; engine/worker.py::original_match, plan; dispatcher.py::start, weekly, execute, certify; test_phase1c.py::experiment. Alle afgrænset originalt GW13–18, én kamp, én syntetisk manager state, chipfri.
| Capability | Actual binding | Domain | UI |
|---|---|---|---|
| MM local input | MATCH.mm_override {player_uuid,start_minutes_mean} | original roster non-GKP, finite 1..90 physical minutes, or null | numeric input, selected fixture/player; reset null; label hypothetical |
| PM point experiment | MATCH.appearance_bonus | strict integer 0/1 | toggle; explicitly rule counterfactual, not official scoring improvement |
| TS objective | PLAN.rho | float .6/.9; shortlist_rho=.6 | segmented selection, no arbitrary slider for actual transfers |
Pure TS weights rho^k can preview other rho values as mathematics only, no executable recommendation outside allowed domain. MM override baseline may vary by player/fixture; do not hardcode 78. Reset removes override. No arbitrary Python/eval/formula injection.
MATCH='b.mm-pm.fixture@1.0.0', WEEK='b.pm.weekly@1.0.0', PLAN='b.ts.plan@1.0.0'. Compose using existing manifest() / configuration() server-side; ordinal derived from original fixture order, never supplied by uncontrolled UI.
MM test modifies one prepared player's start_minutes_mean=44, not start probability. Previously reported test verifies changed timeline/event hashes and player point vectors; TS path need not change. PM test verifies exact P1=P0+I(M>0) and unchanged minute/events/BPS/bonus hashes. TS v4.1 test reuses original weekly artifact, same state, shortlist .6 and different weights/path in fixture example. These are existing tests, not rerun here. Range acceptance does not prove statistical benefit.
Current MATCH exposes fixture minute/point vectors, analytic minute, p_play, hashes for internal timeline/event/BPS; not full timelines/event ledgers or all point components. WEEK strips stale affected fixture components intentionally; only recomputed fields can be displayed. No p_start inference from minutes>0. A missing component is unavailable, not zero. See EVALUATION_HANDOFF for targets.

## 3. Candidate backlog (no optimization now)
Prioritize by reuse and mathematical boundary, not presumed model improvement.
| Family | Reference values from catalog | Boundary / recommended next step |
|---|---|---|
| TS solver knobs | beam_width 20, local_bundle_beam 60, top_targets/candidate_limit 18, return_per_depth 12, hit buffer 1, max transfers 5 | review planner config and allowlist new operator version; isolate objective vs candidate generator; don't change official hit rule |
| MM tactical | strength .5, history half life 10 games, q_importance_scale .25, h_importance_scale 1, formation last 12, formation half life 5 | upstream prepared role/formation artifacts must be regenerated; archive forecast alone insufficient |
| MM baseline | fast/slow/minutes half lives 3/10/3 GW; logistic coefficients | new feature extraction/re-fit policy; not just patch final xM |
| MM conditional duration | role/duration half life 1.3150986300759975/.32192611540889443 observations | upstream duration; historical start_logit terms are not used for active p_start according to catalogue |
| MM PR4/PR9/upstream | C=1/.1, cameo C=4, cameo blend .75, sub ridge 80, sub blend .5, XI residual L2 .5 | distinguish fitted hyperparameters vs inference blend; audit dependencies before exposing |
| PM team latent | ridge .25, half life 16 GW, clip [.05,5] | refit/rebuild team goal rates; archived rates fixed upstream |
| PM nonpenalty goal | half life 11.483267688643744, position tau 592.7757058757786 minutes | frozen NP head and feature regeneration; avoid modifying inactive original inclusive head |
| PM assist | half life 28.106996692019756, tau 365.22361910394244 min | upstream fit/exposure rebuild |
| PM DefCon | history half 6, opponent half 2, tau 29.763037559224358, gamma .3228390216376611; position NB2 alphas | upstream inputs plus calibration, not change only award mean |
| PM penalty | conversion/occurrence tau 20, taker half 6, p_save_given_miss .7333333333333333 | preserve complementary event probabilities and eligible on-pitch allocation |
| PM BPS | background half 3, l2 200, position variance fitted | upstream feature and standardization, entire shared bonus ranking |
| GK | selected SOT and saves regression, attack/defence half 13/20, minimum history 5 | upstream shot/save rates; warmup guard not a tunable slider |
| chips | FH/WC/BB lambda 10/20/20; TC baseline 8.57 and tolerance .5 | separate chip contracts, not authorized by chip-free PLAN; TC original archive missing |
Protected by default: 900 normal physical outfield minutes, 90 keeper minutes, substitution/window rules 5/3, official goal/CS points, FT/currency rules, scenario count 400, Sobol states 128, seed profiles. Rule changes require explicit hypothetical model version; RNG/draw-count changes break baseline parity, don't masquerade as parameter sensitivity. Legacy/inactive parameters visibly marked.
Counts: MM designs PR4 8, PR9 3, upstream 12, tactical 6, GK 7, baseline 21 plus physical 8. PM frozen models attack 4, dc 8, negative 2, keeper 10, penalty 4, bps 73, bpsvar 11, ga 23, dc_model 73, dc_cal 5, np 14 plus top-level numeric leaves. These counts are structural inventory only.

## 4. Concrete caching implementation plan (proposal)
First implement same-dispatcher in-memory reuse with authenticated Artifact objects, no persistent HMAC key or new cache service. Keep existing execution contract; adapter orchestrates:
1. archived = dispatcher.archived(); state = dispatcher.manager_state(synthetic_state, decision_at).
2. validate new manifest using existing config checks BEFORE cache lookup.
3. lookup MATCH by trusted context, operator/version, canonical config, parent artifact identity, code/port/runtime/RNG identity. If miss call start(MATCH,...).result(timeout). Cache only successful validated artifact.
4. lookup WEEK by archive + fixture artifact identities; call weekly() on miss. A repeated TS-only change with same MATCH/WEEK config reuses both artifacts. A new manager state invalidates PLAN only, subject to valid scope.
5. PLAN keyed by weekly and manager artifact identity + config; start only on miss. certify(manifest, (fixture,weekly,plan)) for complete output, including cache hits. Preserve synthetic state and decision_at.
6. comparison data view loads exact paired reference/working artifact lineage; mark potential impact vs measured delta. UI filter changes never run numerical workers. If not computed display stale/not run for requested version, never show old result under new config.
7. For read-only inspection prefer archived values instead of running workers. Derive mean/distribution from vectors once and cache per artifact. Distinguish analytic xM and simulated mean. TS objective values with different weights not a common metric.
8. Bound jobs, timeouts, LRU memory, cancellation and stale responses. Single-flight for same key with isolated per-job processes, cancellation must not kill work still used by another consumer. Test identity on hits, config invalidation, no result cached on failure. No shared monkeypatches.
9. Durable cache later only after trusted provenance revalidation across dispatcher lifetimes. Current HMAC per instance cannot be rehydrated from bytes with SHA alone. Existing immutable registry stores metadata, not necessarily enough to reauthenticate all numerical results. Keep large public outputs as checksummed archive assets and private state owner/track scoped. No live Neon change.
10. Future incremental graph only for independently verified executable boundaries. MM/PM shared interleaved PCG64 stream means same seed doesn't guarantee equal trajectories across altered PM kernel. Current PM appearance_bonus postprocessing theoretically can reuse point/minute vectors but existing worker recomputes coupled MATCH and retains only internal ledger hashes; don't invent new authenticated producer or modify scoring without contract tests. One-fixture projection not multi-fixture DGW generalization.

Suggested MVP acceptance:
- Same manifest twice: byte-identical verified output; second call no worker for cached stages.
- rho .6 -> .9 -> .6: same MATCH and WEEK identities; PLAN changes config, returns previous reference on reset; verify same manager state.
- Change player/team filter: zero new worker starts.
- MM local override: rerun MATCH, WEEK, PLAN; compare all affected players, not only selected one.
- PM +1: minute vectors exact; points delta per draw exact. Official evaluation disabled/labeled hypothetical.
- Rejected unsupported config (incl rho=.8 or goalkeeper override) cannot hit cache or worker.
- Cache never crosses source origin/cutoff, config, code version, RNG, parent identity, private owner/track.
- Baseline immutable, no production or active research protocol changes; no new dependencies unless actual measurement shows need.
- Before any new editable family add reviewed adapter, input/output contracts, default parity, intervention test, no-op/restore test, error/cancel tests, source and semantic evidence.

## 5. Next integration sequence
After Codex Library delivery inspect actual UI and reuse its data selectors/charts. First show all numeric catalogue values with capability labels, then one static reference/working output from existing receipts, then three real offline intervention controls + stage reuse. Attach paired evaluator only to compatible historical targets and available labels, not to hypothetical outcomes. Broader editable families follow audited upstream rebuild. Do not fork another web UI or build generic math engine up front.
This work inspected source and counted catalogue leaves; did not run numerical suites, inspect ongoing Library branch, measure runtime gains, validate new adapters or audit every parameter's semantics. No production files or live infrastructure modified.
