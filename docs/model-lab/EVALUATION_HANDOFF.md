# Model Lab – data og evaluering: teknisk handoff (2026-11-30)
Status: kilde- og metadataaudit, **ikke implementeret eller numerisk godkendt**. Separat dokumentationsbranch; ingen ændringer i eksisterende UI, produktionsmodeller, workflows, forsøgsprotokoller eller database.
Formål: Codex skal kunne integrere en fælles evaluator i den eksisterende Library/Model Workspace, ikke oprette endnu et evalueringssystem.

## 1. Kildeinventar og genbrug
| Kilde | Pin | Genbrug |
|---|---|---|
| research/mm_pm_live/metrics.py | a07e8f7aef0e9bdc9e5dfbb6a31f157c37826af9 | probability, bernoulli, crps, law_summary, calibration, error_summary, block_intervals |
| research/mm_pm_live/evaluate.py | samme | score, component_probabilities, baseline, fixture_rows, point_rows |
| research/mm_pm_live/labels.py | samme | normalize, fetch_final, COMP, stable code, schedule, finality, official explain |
| research/mm_pm_maintenance/evaluate_roundoff.py | samme | eksisterende scorer-roundoff policy; læs og genbrug før ny adapter |
| research/mm_pm_live/archive_link_v2.py | samme | arkivlink (audit konkret API før brug) |
| research/mm_pm_live/tests/test_evaluation.py | samme | eksisterende regressioner |
| integration/research-data/MM_PM_EVALUATION.md | main (læst 2026-11-30) | registreret protokol, 16 origins, cutoff, finality, lock |
| scripts/weekly_model_review.py | 8fc197eafe4cedaba403bc317b38113168488feb | recover, select, report, collect_outcomes, player_traces, attach_actual_history |
| scripts/collect_completed_2026_gws.py | samme | officiel outcome collector |
| analysis/score_prospective_player_forecast.py | 161b67b6fb8786a38e78c245b92a03ad841575d8 | eksisterende ældre scorer, gennemgå schema før genbrug |
| src/fpl_xpts/season_replay.py | 5984798ac567340f9693c489c24b08f7f0e7d26a | actual_team_points, legal state, official hit |
| model_lab/engine/{operators,contracts,dispatcher,worker}.py | 8a3eda502d040880ce87556e519957af05fdd262 | godkendt tretrinskæde og portregister |
| model_lab/registry/store.py | samme | register_run, owner/track, version/config/composition/experiment/result |

Brug pinned checkout eller reviewet adapter med paritetstest; importér ikke ukritisk den registrerede evaluator i ny runtime. Den har bare imports (metrics, labels), en separat contracts loader og kræver hele originale component forecastet. Hold protokolimplementeringen byteidentisk. En generisk evaluator skal kalde rene scoringsfunktioner, ikke nødvendigvis hele score().

## 2. Dataaudit
Release API pagineret 1–3, i alt 220 metadatarecords: 199 diagnostic, 8 GW12 original, 10 GW13 original, 1 permanent GW13 input, 2 registrerede forsøgsrecords (window, selection-gw12). Ingen label-/evalueringsrelease i dette inventar. Dette er metadata, ikke bevis for hvert assets checksum, eligibility eller cutoff. Diagnostic-ZIP'er kan indeholde senere labels/providerrettelser; aldrig automatisk klassificeret som as-issued forecasts.
- Original forecast-release pr. revision indeholder forecast.json.gz, mm.json.gz, official-bootstrap/fixtures/provenance, manifest, publication, computation receipt, ts-config, catalogue/index og frozen-reference. Brug eksisterende archive reader, kontrollér bytehash, publication og cutoff, ikke kun tag.
- GW13 permanent originalinput: fpl-replay-input-2026-27-gw13-b5bac3d25932536500d32d8ccce0f6d16ee9a29fab7bfdb07eb1447f03ca3164. Ét origin-vindue GW13–18, 60 fixtures, 4.044 spiller-fixture rows, 400 draws/fixture. Fase 1C typed interventions: én kamp, syntetisk trup, chipfri, rho .6/.9. Ikke seks uafhængige origins. TC original full-half blokeret.
- STATUS.md 2026-11-28 rapporterer ugentlig offentlig review med GW8–11, 2.679 final labels og 183 scorer-only probability roundoff corrections (max 3.1086244689504383e-15). Kilde: /mm-preview/weekly-review/report.json; nuværende payload ikke genverificeret her. Brug kildepin 8fc197e...; adskil denne serie fra præregistreret forsøgsserie.
- GW6–8 retrospektiv B: analysis/results/current-season-b-backtest-20261027/{README.md,manifest.json,gw6.json.gz,gw7.json.gz,gw8.json.gz,gw*-audit.json.gz} ved 161b67b...; 667+667+668=2.002 rows; model_source 03d5c4d...; 5-kamps keeper-warmup blokerer GW1–5. Senere valgt model og delvist rekonstruerede roller, known-at +3/+4h proxy; development diagnostic, ikke holdout. Manifest binder inputs og forecast hashes. Rebuild via prepare_season_backtest_capsule.py / backtest_current_season_b.py / locked_numerical_runtime.py. Disse er mulige første sandbox-origins, men først efter version/port/replay audit.
- 2025–26 legacy-season-technical-replay-v1/summary.json: GW1–38, 2096 pts, simple_3gw, Phase5Q/v1.1, manual chip schedule, warmup og schedule/DefCon caveats. IKKE aktuel TS v3 eller B reference. runtime_input_manifest.json kan bruges til at lokalisere gamle outcome-kilder. 2024–25/2025–26 dynamic-pm-v2-20261015 og full-model-audit-20261012 er forskningsarkiver; nuværende B parity ikke påvist.
- Automatisk PR55/58 prospektiv evaluator: GW12–27, prereg boundary 2026-11-23 11:04:39.640399Z, published <= deadline-60m, én valgt original per origin, 30d lock, 12 GW/120 fixtures minimum. Bevar uændret; ingen parameter-tuning på denne serie. GW12 selection findes; ingen færdig scored release i inventaret.
- Ikke nødvendigt at hente alle 199 snapshots. Start med manifest/receipt-indeks og én GW6–8 capsule + ugentlig originalserie; hent store assets on demand.

## 3. Fælles evalueringskontrakt (forslag, ikke ny database)
Et genbrugeligt langt observationsformat (eller view på eksisterende rows), én målvariabel per record:
- forecast origin season, origin_gw, target_gw, lead=target-origin, origin cutoff, publication receipt, forecast hash; model/composition/config/run hashes; evidence class (original_as_issued, retrospective_replay, prospective_locked, synthetic, hypothetical); dataset split (development, holdout, prospective).
- entity scope (player_fixture, player_gw, team_fixture, manager_gw), season-scoped stable IDs, fixture ID where applicable, club/position/role/availability from frozen reference snapshot, label ID/revision/finality/observed_at; target_id canonical catalogue ID or reviewed metric target alias.
- prediction type (probability, scalar, empirical draws), unit, target definition, value/asset reference, observed value; missing reason; draw identity if applicable.
- Pair key = season + origin ID/time policy + target GW + entity scope and keys + target_id + same label revision. Reference and working should share origin inputs, label version and frozen cohort. Each arm retains its own model/output hashes. Reject duplicate keys, mismatched units/targets, unaligned schedule and incompatible draw IDs. Do not equate missing with zero. Keep blank-GW player_week separate from no appearance in scheduled fixture. DGW: per-fixture starts, weekly aggregate points, no duplicate weighting.
- Filtering (player, club, position, role, availability, horizon, date) selects same reference-defined keys in both arms. Distinguish club's player aggregate and team-level target. Candidate-derived rotation/top50/active subsets must NOT be recomputed separately when comparing; freeze baseline cohort or explicitly label a common independently defined one.
- Aggregate row-level scores then compare on intersection; report eligible count, matched count, excluded count/reasons, fixture/GW counts, coverage, absolute delta L_work-L_ref and relative delta only if denominator nonzero. Default micro-average and explicit macro options with weighting. For inference block by time/origin and account for clustered matches/player repetition; individual player small N descriptive, no fake confidence. Keep same bins for calibration, report bin n.
- Historical evaluation must use genuine as-of features, not hypothetical input intervention plus observed label interpreted as prediction. Counterfactual outputs are response-only unless model is actually replayed on admissible historical inputs. Candidate training/fitting happens only inside proper time split. No inspection of held-out score during tuning.

## 4. Metric target registry (initial)
Use existing metrics.py directly where compatible. Binary LL clamps probability at EPS=1e-6 for scoring only, Brier uses original p. Preserve PR58 score-only roundoff tolerance <=1e-12 via its reviewed adapter; don't mutate archive. CRPS empirical formula; avoid treating xP as probability.
| target | granularity | source forecast | actual | metrics |
|---|---|---|---|---|
| start | player_fixture | item.p_start | official per-fixture starts | Brier, LL, calibration |
| appearance | player_fixture | original_mm.p_play | minutes>0 | Brier, LL, calibration |
| >=60 | player_fixture | item.p_60_plus | minutes>=60 | Brier, LL, calibration |
| =90 | player_fixture | item.p_90 | minutes==90 | Brier, LL; distinguish physical vs official clocks |
| bench cameo | player_fixture | (1-p_start)*q_sub | not started and appeared | Brier, LL via same Bernoulli |
| conditional cameo | nonstarter fixture | q_sub | played | conditional Brier/LL only where official nonstarter known |
| minutes | player_fixture | item.xmins | official minutes | MAE/RMSE/bias with clock caveat |
| minute law | player_gw | scenarios.minutes | actual sum | CRPS, coverage; no exact physical->official mapping |
| coarse minute bin | player_fixture | distribution.minute_bins | 0/1–59/60–89/90 | multiclass Brier |
| qualified CS | player_fixture GKP/DEF/MID | cs_points divided by 4/4/1 | official awarded CS points similarly | Brier, LL |
| DefCon award | player_fixture outfield | dc_points/2 | official award/2 | Brier, LL |
| goal/assist counts | player_fixture | verified mean count (or goal_points/position factor, assist_points/3) | actual count | MAE/RMSE/bias |
| goal>=1/assist>=1 | player_fixture | verified event count draws or explicit probability | count>=1 | Brier/LL only if such forecast exists, not from mean |
| points | player_gw | xpts | official total | MAE/RMSE/bias |
| point law, points>=2/5/10 | player_gw | scenarios.points | official total | CRPS, coverage, threshold Brier/LL |
| team clean sheet | team_fixture | verified team event law | opponent goals=0 | Brier, LL; not player-qualified CS |
| TS | manager_gw | committed plan first action/state | official settled points | paired net points/hits; no Brier on xP or unlike objective values |

Existing score() only scores origin-GW. General horizon evaluation needs explicit join to later final labels, not changing origin cutoff, and handling fixture reschedules, stable identity, prices and transfers. Existing fixture_rows + point_rows are useful exports. Existing groups aggregate within fixed report, not a generic paired evaluator; in DGW, don't infer role from last fixture for a weekly grouping without explicit policy. Full per-fixture goal-count law, saves law, background BPS law, validated injury-return cohort and full per-fixture minute PMF in DGW not guaranteed.
Current phase1c weekly() removes unrecomputed components from changed fixture; do not pass it as complete forecast to old score(). Gate metric availability by actual port output, not by catalogue name. Initial supported changes may only expose minutes and points, not all Brier targets.

## 5. Reduce compute and frontend duplication
- Use one data context (reference version, working version, origin/dataset, period, entity selection) and one compare schema for all charts/tables. Reference is immutable; working copy references base + overrides; no duplicate full model registry. Distinguish global model selection and sandbox local hypothetical override.
- Define separate catalogue graph and executable DAG. Never use unverified catalogue edges as cache dependency proof.
- Reuse Dispatcher.start / weekly / certify. execute() currently runs MATCH -> WEEK -> PLAN every call. Cache within same dispatcher first using stage operator/version + config + verified parent artifact identity + runtime/code/port hashes + RNG + original origin/cutoff. TS-only changes reuse weekly artifact. Current HMAC proof is lifetime-bound: persisted bytes alone cannot be authenticated in new dispatcher; rehydrate only with reviewed durable provenance verification or rerun. No use of arbitrary self-sealed artifacts. PM score-only could later reuse event ledger, but current worker keeps digest only and replays coupled match. MM/PM interleaved RNG must stay intact. Multiple changed fixtures/player-week currently unsupported.
- Eval cache key also includes final label revision, target/metric version and weighting/filters; no simulation for selecting population in same stored results. Keep full row-level score table then aggregate locally or by backend. For huge public data load chunks, never embed private manager data in Pages. Existing offline dispatcher + JSON export first; no additional hosting.
- Two TS arms objective values differ in weights, so compare common realised net points (or explicitly common objective) rather than interpreting raw v3/v4.1 objective gap as improvement.

## 6. Implementation order and acceptance
1. After current Library delivery, inspect its actual data/export contracts; adapt one shared query/compare view. Do not rebuild its frontend.
2. First static evaluation view from an existing verified completed weekly original report or retrospective sandbox, with source and evidence class. Recompute known scores from row-level data against existing pinned functions. Show missing targets explicitly.
3. Add paired evaluator independent of UI: two arms with matching origin and outcome keys, population filters, coverage and uncertainty metadata. Tests for identity, label revision, horizon, invalid p, missingness, blank/DGW, cohort freeze, unit mismatch, zero denominator, leakage. A label revision creates new evaluation record. Compare identical arm yields exactly zero deltas. Known synthetic example p=.8,y=1 -> Brier .04, LL -ln(.8). No improvement claim from synthetic tests.
4. Integrate already approved interventions with offline worker, display reference and working actual result. Cache reuse test: changing rho keeps fixture and weekly artifact hashes; selecting player/team doesn't execute numerical worker. Changed PM appearance point and MM start duration follow existing phase1c contracts. Show unsupported metrics rather than inferring.
5. Expand historical origins/ports only after audit and replay parity. Keep prospective holdout/protocol untouched. Add system-wide research trials after interactive sandbox works.

## What was and was not checked
Read source at pins above for metrics, evaluate, labels, weekly function names, phase1c dispatcher/operators/contracts/store, STATUS and backtest manifests. Release metadata paginated. Did not fetch every large asset, run full model or scoring suite, inspect ongoing Codex UI branch, verify new live registry, or establish new historical performance claims. These are integration recommendations and reproducible pointers, not approval of unrestricted model composition.
