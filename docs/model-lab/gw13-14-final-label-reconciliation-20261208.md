# GW13–14 final-label reconciliation — 8 December 2026 (H08)

Read-only scoring audit. No model run, parameter changes, new forecast, archive publication, prospective registry modification or retrospective registration. This document confirms finality of observed outcomes; it does not repair the missing original GW14 forecast.

## Official final-label gate

On 8 December the public [bootstrap](https://fantasy.premierleague.com/api/bootstrap-static/), [fixtures](https://fantasy.premierleague.com/api/fixtures/), [GW13 live](https://fantasy.premierleague.com/api/event/13/live/) and [GW14 live](https://fantasy.premierleague.com/api/event/14/live/) payloads were retrieved read-only. Only public match/player data were used. Both gameweek objects now report finished=true and data_checked=true. All ten fixtures per GW have finished=true; each fixture has 22 official starts. For each single-fixture player row, the sum of explained scoring components equals total_points; no active aggregate, invalid or duplicate match key found. The bootstrap extraction was truncated after the event section; both required event flag objects were present in that section. Fixtures and live outcomes parsed in full. No raw payload redistributed.

| Target GW | Official deadline UTC | Official rows | Official points | Archived rows matched | Missing keys | Changed minute/start/point triples | Unforecast rows |
|---|---|---:|---:|---:|---:|---:|---:|
| 13 | 2026-12-01 18:30 | 677 | 909 | 675 | 0 | 0 | 2 |
| 14 | 2026-12-05 11:00 | 679 | 915 | 675 | 0 | 0 | 4 |

All six unforecast rows have zero official minutes, starts and points. Keep them excluded, not fabricated zero predictions. Both original audit CSVs were read at exact revisions and joined by FPL element + fixture ID. Compare numeric mins, start, pts against live stats minutes, starts, total_points respectively. GW13 CSV blob `99855790aaa67b834672c840c503dde8171aeeea`; GW14 CSV blob `0b1678bee3d78bda7aea13b58dc8b28eb188be27`. There were no changed triples among all 1,350 matched rows. This establishes final labels for these metrics, not identity of every raw provider field or a newly sealed raw-source archive. Earlier reports retain their original dated provisional label descriptions.

Sources: [GW13 frozen forecast audit](https://github.com/pdamkier-del/fpl-analytics-app/blob/4f759114979a14a28ddfbc818f76bd808e2ab23d/model_lab/evaluation/gw13-20261204/README.md), [GW14 audit and archived pair scores](https://github.com/pdamkier-del/fpl-analytics-app/blob/ea22c3e6f98e33bb67248a588a6125bb4f134dd5/model_lab/evaluation/gw14-20261206/metrics.json), [GW13 CSV](https://github.com/pdamkier-del/fpl-analytics-app/blob/4f759114979a14a28ddfbc818f76bd808e2ab23d/model_lab/evaluation/gw13-20261204/observations.csv), [GW14 CSV](https://github.com/pdamkier-del/fpl-analytics-app/blob/ea22c3e6f98e33bb67248a588a6125bb4f134dd5/model_lab/evaluation/gw14-20261206/observations.csv).

## Final scores of the registered GW13-origin forecast

Revision `0b3f799bfb1eda89b0b18f49bf22507de4572200b562ce2bd2b23e06cdf85598`, cutoff 2026-11-30 21:46:21.998838 UTC, completed publication 22:16:39 UTC in the paired audit receipt, before GW13 deadline; [registered selection](https://github.com/pdamkier-del/fpl-analytics-app/releases/tag/fpl-research-mm-pm-v1-selection-gw13). Numerical model source `161b67b6fb8786a38e78c245b92a03ad841575d8`. GW13=lead 0, GW14=lead 1; GW14 is NOT a fresh origin.

Recomputed directly from archived prediction scalars joined to now-final official labels. MAE=mean absolute residual, RMSE=square root of mean squared residual, bias=actual minus forecast; start Brier=mean squared probability residual, log loss with probabilities clipped to [1e-12, 1-1e-12]. N=675 per target.

| Target | Lead | MM MAE | MM RMSE | MM bias | PM MAE | PM RMSE | PM bias | Start Brier | Start log loss | Sum xP | Actual |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| GW13 | 0 | 12.457520 | 22.401102 | -0.100741 | 0.995648 | 1.831324 | -0.006574 | .090397 | .285721 | 913.4375 | 909 |
| GW14 | 1 | 12.593502 | 22.295860 | -0.213333 | 1.194737 | 2.178858 | -0.004011 | .086004 | .270727 | 917.7075 | 915 |

## Paired lead comparison (same 674 player-fixture rows per target)

Registered GW12-origin revision `9e03db632b5297c24238e55002baa9992156f9006e510993adc6d501552f2a41` cutoff 2026-11-23 13:19:06.692127 UTC, publication 20:32:38 UTC, [selection](https://github.com/pdamkier-del/fpl-analytics-app/releases/tag/fpl-research-mm-pm-v1-selection-gw12). For each target the previously audited 674 common rows are a subset of the 675 matched GW13-origin rows. Because all corresponding minute/start/point labels are unchanged, the existing paired scores use the same now-final labels. They are read from the pinned metrics.json (blob `db43081c47c11d2e36872e718b58e1ab1c528683`), not a new reconstruction of the older original draws or CRPS.

| Target | Origin | Lead | MM MAE | PM MAE | Start Brier | CRPS |
|---|---:|---:|---:|---:|---:|---:|
| GW13 | 12 | 1 | 15.079319 | 1.071792 | .113865 | .718159 |
| GW13 | 13 | 0 | 12.471273 | .996951 | .090529 | .670916 |
| GW14 | 12 | 2 | 14.386846 | 1.189384 | .108331 | .791572 |
| GW14 | 13 | 1 | 12.609429 | 1.196376 | .086130 | .782902 |

Later origin reduces minute MAE by 2.608046 (17.30%) and 1.777417 (12.35%) respectively; both start Brier and CRPS improve. GW14 point MAE is slightly worse (+.006992), despite improved CRPS. Two correlated target GWs are descriptive only; no claim of statistically established lead-decay law, general performance gain or model promotion. Preserve distinctions between separately selected weekly series, registered prospective series and retrospective replays.

## Evaluator and missing originals

[8 Dec workflow 48020872647](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/48020872647) has overall success, but verify job 147321348606 succeeded and evaluate job 147321604420 was SKIPPED. It is not proof of final prospective evaluation or new evaluation artifact. [Archive job 48020804958](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/48020804958) reports missing completed origin 14. [Source capture 48012936075](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/48012936075) registered zero forecasts for GW15; no approved fresh origin. Retain the actual final labels for GW14 without inventing lead 0, relabelling GW13 lead 1 or registering a later reconstruction. This independent audit is not a new prospective registry entry.

H08 acceptance: final official flags and matched outcome triples checked for both weeks, paired lead comparison and missing-origin gap documented, frozen selection unchanged. Remaining Codex/automation tasks: archive workflow recovery, verify exact final-label snapshot retention and evaluator skip conditions; ingest eligible original selections through existing registry once authorized inputs and archive gates pass. Keep missing-origin alert visible; do not make a failed archive look like a completed scoring job or waive original-receipt checks. No new forecast, runtime, release or user-manager data.
