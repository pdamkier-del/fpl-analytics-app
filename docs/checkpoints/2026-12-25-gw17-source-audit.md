# D18 — source audit and conditional archive diagnostic, 2026-12-25

## Scope and authorization

This is a documentation-only continuation of D17 / PR93 and the owner's isolated decision-analysis instruction. The global Codex hold, existing D02 owner, blocked D03 and planned D10 remain unchanged. No operational adapter, model source/parameter change, account, trial, charge, production edit, deployment or merge. No private manager payload, roster, decision or scenario arrays belong in GitHub.

## Actual execution and limits

- Existing experimental FPL-only composition source: `f5ff69303214fb045d63d6f1a4388d71042fb2db`; frozen advanced reference remains `161b67b6fb8786a38e78c245b92a03ad841575d8`. This was not an accepted advanced-model forecast.
- Original archived inputs were dated 2026-12-19T09:23:02Z and ended at GW15. GW16 was absent. No new FPL endpoint extraction was performed. An attempted ordinary web read of a public page did not recover current data.
- A local six-GW conditional archive diagnostic generated 2400 joint draws per match. Runtime was 3847.085 seconds (64m07s), exceeding the existing 30-minute resource limit. This is a failed resource gate, not a successful full validation. Peak memory was not verified. Further large runs were stopped.
- No completed TS strategy search, frozen candidate-policy comparison, six-GW chip optimization or independent confirmation result is claimed. A generated 200-draw search derivative still carries full-sample start/cameo summaries and is explicitly quarantined; it must not be used for selection. A native-prefix verification script exists locally but was not run.
- Existing unchanged `fpl_only/test_contract.py`: **3 passed in 4.09s**. These check basic simulation contracts, not current-data quality, predictive acceptance, strategy optimality or D10 completion.
- Private interim receipt and outputs remain local. The narrow Monte Carlo standard errors exclude stale inputs, parameter/model uncertainty, injury and holiday rotation risk.
- Existing known fallback findings remain: goalkeeper goal prior, availability calibration, missing full non-PL workload/future bans and incomplete bonus/penalty treatment. No numerical correction or retuning was applied.

## Provider evidence — documentation, not operational data certification

Public OpenAPI documentation downloads both returned HTTP200 on 2026-12-25 around09:54 UTC. No API key, account or authenticated match request was used.

| Evidence | Premierlytics | BigBalls |
|---|---|---|
| Documentation | [Docs](https://premierlytics.com/docs), [OpenAPI](https://api.premierlytics.com/v1/openapi.json), [changelog](https://premierlytics.com/changelog) | [Soccer](https://bigballsdata.com/soccer-api), [introduction](https://bigballsdata.com/docs/introduction), [OpenAPI](https://bigballsdata.com/openapi.json), [xG](https://bigballsdata.com/docs/xg), [pricing](https://bigballsdata.com/pricing) |
| Free quota | 1000 requests/key/UTC day; 5/sec; authentication required for operational v1 endpoints | 1000/day, advertised 2000 with GitHub; 100/min; selected sport; key required |
| PL minutes / basic events | Documented per-match minutes, starts, goals/assists, cards, saves, goals conceded, tackles/recoveries/CBI | Basic schedules, events, lineups and raw stats advertised; complete individual minutes/starts across competitions not empirically verified |
| xG / xA | Nullable match xG/xA/xGC with provider metadata, including FPL | Player season xG/xA leaderboard Solo+; per-match individual xG unavailable in documented offer; team xG omitted below Solo despite endpoint itself being free |
| Ratings | No match-rating field verified | Club-form/derived season rating Solo+; not a verified match-by-match upstream rating |
| FPL bonus / DC / prices | Points schema includes bonus/BPS/CS/defensive contribution; price and status/news history documented | Complete FPL-native scoring/price/status field coverage not demonstrated |
| Non-PL workload | No verified full all-competition player workload | Cross-competition marketing is not evidence of complete per-player workload; no one-match verification performed |
| Identity / freshness | Source mapping uses stable cross-season FPL player code, not seasonal element ID; cursor pagination, provisional flags, data_as_of | xG leaderboard name bridge is incomplete; do not force name joins. Source tier is coarse, not vendor identity; ingestion timestamp is not provider knowledge cutoff |
| Rights | Current-season FPL is documented underlying source. Free API access does not establish upstream/downstream authorization. No explicit sufficient downstream license verified | Commercial-use marketing does not settle exact football upstream rights/redistribution. Specific source chain and license need verification |
| Result | Potential FPL-only transport only after rights/key/identity/freshness gates; not a complete advanced feed | Free tier does not satisfy advanced xG/xA/ratings requirements; no paid upgrade authorized |

Documentation hashes: Premierlytics SHA256 `405cffc8cd8d13c741030d84a4cd45cb1006132a53f5b21d239031a6fca1efb2` (68325 bytes); BigBalls SHA256 `b404d63dc7778f79a190ef88ff608336c05efa1b2a7b5baa103744a57eadff9c` (955721 bytes).

Neither provider has passed **one match → one GW → six GWs** ingestion tests. No adapter was implemented. Missing authentication/rights and free-tier coverage are unresolved gates, not passing tests. Do not mark D02/D03 accepted, or infer a license from an API key.

## Current-data and next-step gates

[FPL terms](https://fantasy.premierleague.com/help/terms) prohibit automated access/extraction in clause28(d); the old capture script was not restarted. Do not use a mirror to bypass that restriction. Obtain documented authorized data or user-provided manually saved current inputs; preserve actual timestamps, identity, prices and current manager-state provenance.

Fresh [official deadline news](https://www.premierleague.com/en/news/4802875), [captain discussion](https://www.premierleague.com/en/news/4803784), [lineup discussion](https://www.premierleague.com/en/news/4803742) and [suspension list](https://www.premierleague.com/en/news/4425344/which-players-are-suspended-or-close-to-a-ban-in-fantasy) were read separately. They do not update the archived numerical model by implication.

Next numerical work must fit the existing resource gate, use native search-only summaries, freeze candidate policies before held-out evaluation and confirmation, compare paired scenario differences and include official hits plus the unchanged extra uncertainty buffer. Six-GW second-half chip optimization is not supported merely because a single-week FH helper exists. D09/D10 prospective validation and release acceptance remain outstanding.
