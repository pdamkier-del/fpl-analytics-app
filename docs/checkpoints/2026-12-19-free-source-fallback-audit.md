# FPL D17 — isolated free-source and fallback audit, 2026-12-19

This is technical evidence only. Manager payloads, recommendations, financial state, player-level forecasts and policy artifacts remain local/private. No production code, numerical model files, parameters, accounts, workflow schedules, merge or deployment were changed. The owner's isolated analysis authorization does not remove the global Codex hold or transfer D03/D10 ownership.

## Source recovery

- The four requested Actions runs were inspected. `46516783771` completed current/preview successfully. `46630971514`, `50141517433` and `50356528196` failed current collection. The latest run passed frozen-reference checks before failing “Capture current official data and rebuild unchanged original chain twice” with `Source collection errors: publication blocked`.
- An ordinary local request to the current FotMob `/api/data/leagues` endpoint returned HTTP 403 with `TURNSTILE_SILENT`. The obsolete `/api/leagues` path returned 404. No challenge-solving, alternate identity, proxy or access-control workaround was attempted.
- Existing diagnostic release `diagnostic-46516225624-1` was downloaded: SHA-256 `2455d1ebf386572379c551af0474d963f034bf6228b60dafdb088ed29730b534`. It contains 120 completed PL matches and 76 other competition matches. Official current fixtures contain 150 completed PL matches. The 30-match gap plus incomplete current cross-competition workload prevents a verified fresh original-input composition. A complete fresh original-chain run was not achieved or claimed.
- Official FPL bootstrap, fixtures and GW1–15 live requests returned 200. Coverage verified 22 starters per historical match. Subsequent rights review found that FPL game terms 28(d) prohibit automated extraction. HTTP availability therefore is not approval for a permanent ingestion service. No further automated FPL refresh or scheduled collector was installed after that finding.
- Anonymous API-Football returned 403/missing application key. Its current free-plan documentation limits seasons and does not establish access to 2026/27. Anonymous football-data.org PL matches returned 403; its current free tier covers delayed scores, schedules and tables, while lineups/subs/deeper data are paid features. No account or payment method was created.
- Official club news and calendars provide useful individual confirmations, but no complete verified replacement for every player's multi-competition workload, formations, roles and ratings was established.

## Reused fallback and actual validation

The existing FPL-only composition at `f5ff69303214fb045d63d6f1a4388d71042fb2db` was reused offline, rather than inventing a second competing fallback. All 78 local Python source files match their original Git blobs. This variant differs from the frozen advanced numerical reference `161b67b6fb8786a38e78c245b92a03ad841575d8`, including joint simulator and TS files. It must not be presented as the locked chain.

- Existing `fpl_only/test_contract.py`: **3 passed**.
- Forecast coverage: **683 players × 6 weeks**; aligned match scenarios retained. Search used 200 native draws. Replay with 1,200 draws reproduced the first 200 minute/point arrays exactly. Component observations sum exactly to simulated player points; no model source edits were needed.
- First fixed-policy evaluation used 1,000 disjoint draws (200–1199). A practical decision and comparators were then explicitly frozen before a third batch. That separation is documented; interpretation of the first evaluation is not claimed to be untouched prospective research.
- **64 fixed policies, 384 weekly actions and 44 FH squads** passed explicit sale-price/budget, position/club, XI/bench, captain/vice, FT, hit/buffer and FH checks. Future prices are held at captured prices. Joint autosubs are scored by the existing implementation.
- Five chronological cases use authentic SHA-verified archived GW12/GW13 bootstraps/fixtures and the actually stored predeadline GW15 forecast. Features stop at origin−1. Point MAE ranges 1.25–1.43, RMSE 2.08–2.40; minute MAE 14.08–18.29. Populations are 567–573 comparable rows per case and contain many nonparticipants; they are not whole-season independent OOS certification. Probability-band calibration, bias and intervals are retained privately. Final-label revisions remain a limitation, although current GW1–12 live payloads equal the November30 archive exactly.
- Paired raw overlap covers 4,789 uniquely matched player/match rows; every start indicator agrees. Eleven club-conflicting rows were excluded rather than guessed. Available-minute MAE is 0.271 on 3,701 rows. All 242 comparable keeper-save observations agree. Missing provider statistics were excluded, not zero-filled; assists may have definition differences. There is no independent official FPL rating comparator.
- Input stress tests use unchanged model constants and frozen policies: team goal expectations ±20%, and actual defensive goals replaced by observed keeper-event xGC with the same shrinkage. Availability/cameo/Christmas/booking boundary tests only rescore manager outcomes and are explicitly not a newly fitted injury or suspension model. One paired keeper-substitution fixture totals 89 recorded minutes due to minute rounding; that evidence is retained.

## Concrete limitations requiring review

1. The fallback's global xG prior allocates nontrivial goal weight even to zero-xG goalkeepers. The prior is not position-conditioned; absolute forecast levels are not validated.
2. Relative availability inputs are transformed by legal-XI competition. A nominal availability flag can become an almost-certain selected marginal. It must not be relabelled as the original calibrated probability.
3. There is no future fifth-yellow suspension propagation, full current non-PL workload, normal-match goalkeeper injury substitution or red-card minute truncation. BPS residuals and separate penalty miss/save/taker modeling are incomplete.
4. Actual defensive goals versus xGC can reverse a captain ranking. This is input/model uncertainty and is not included in narrow Monte Carlo confidence intervals.
5. Existing TS search and scenario rescoring are heuristic, and the FH bridge does not prove a global stochastic optimum. Small policy/timing differences and changes between search and evaluation were retained rather than hidden.
6. Missing fresh ratings cannot be assigned invented values or a causal numerical effect. The historical external-ratings experiment rejected its candidates (`selected_l2=null`) and reverted to its locked baseline on reused data. That is not evidence that ratings are universally irrelevant or a new GW16 test.

Existing local Python environments were used without installation changes; forecast and TS NumPy versions differ (2.5.4 and 2.1.3). No bit-identical reproduction of the original CI environment is claimed.

## Gates and next work

This audit does not release a fallback or restore the advanced production source. Existing owners/reservations and release gates remain in force. Before automated free updates: establish provider permission/licensing and actual current-season coverage, then use existing typed adapters with immutable timestamped/hash-checked caches and explicit missing-field failures. Review the documented fallback issues in the existing D03/D10 workstream; do not silently promote a repaired or reparameterized variant. A scheduled FPL scraper was not authorized by successful HTTP tests.

References: [FPL terms](https://fantasy.premierleague.com/help/terms), [API-Football free-season documentation](https://www.api-football.com/news/post/how-to-get-all-data-from-a-league-with-api-football), [football-data pricing](https://www.football-data.org/pricing), [existing fallback README](https://github.com/pdamkier-del/fpl-analytics-app/blob/f5ff69303214fb045d63d6f1a4388d71042fb2db/fpl_only/README.md).
## Additional fixed-decision confirmation

After the local decision/comparators were frozen at 2026-12-19T09:43:16Z, the unchanged native model was replayed with 2,400 draws. All prior 1,200 minute/point arrays reproduced exactly. The additional 1,200 draws (1200–2399) were used only to score frozen policies and paired differences; manager outcomes remain private. This is Monte Carlo confirmation within the same experimental model, not an independent season holdout or release approval. Native replay took 397.656 seconds of execution time; it is not added to agent work time when overlapping other work.
