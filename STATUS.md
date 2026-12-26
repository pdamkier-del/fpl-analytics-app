# D10 review checkpoint · 2026-12-26 UTC

Branch `codex/fpl-d10-lab-contract-20261226` is an isolated offline comparison adapter.
The base has no STATUS.md. This branch-local receipt leaves the [main operational status](https://github.com/pdamkier-del/fpl-analytics-app/blob/d22b8eab94427c2807a0aa83cbd96fa22d311a0b/STATUS.md) intact.

## Source and scope

Use [D09](https://github.com/pdamkier-del/fpl-analytics-app/blob/a5b9ca643b8ef9d1083885ba6dd1d167929318b2/docs/model-lab/fpl-only-preregistration-20261208.md)
candidate F branch integration/fpl-only-recovery-20261206 at 7830caee56a48940a5c92b2132be9edde9eaf611
as parent to keep the existing F scorer and its simulator together. Compared with
PR93's f5ff69303214fb045d63d6f1a4388d71042fb2db only the GW15 diagnostic workflow
was removed. The advanced chain at 161b67b6fb8786a38e78c245b92a03ad841575d8
remains a distinct reference. PR91 supplies the exact Minimal MM module by local
path, checked by SHA-256. No merging of research branches or release changes.
Protected Git trees unchanged from F:
src fab111aee7d9f3b7605648c4b9403c26579ca953,
scripts 46b4f5e5e5b1b60d8e2b0c0c02ad5def29930240,
fpl_only aef5696f7e976bb849cba86a9831d7665bad254d.

## Offline reproduction (Linux, Python 3.12.14, Node v24.19.0)

Run from repository root with PR91 commit available locally. Only synthetic files
are generated here. Keep outputs local and outside version control.

```sh
set -e
export PYTHONPATH=src:scripts:.
tmp=$(mktemp -d)
git archive 235593cd7ac62da28276919753f80004b6f89831 model_lab/site/{minimal-mm.js,mm-generator.js,test_data_lab.cjs} | tar -x -C "$tmp"
export D10_MINIMAL_MM="$tmp/model_lab/site/minimal-mm.js"
(cd "$tmp" && node model_lab/site/test_data_lab.cjs --math-only)
timeout 1800 python -m pytest -q model_lab/d10 fpl_only/test_contract.py tests/test_run_live_vfinal_joint_simulation.py tests/test_live_locked_ts_bridge.py
python -c 'import sys,pathlib; from model_lab.d10.test_contract_d10 import synthetic; synthetic(pathlib.Path(sys.argv[1]))' "$tmp"
timeout 1800 python -m model_lab.d10.contract "$tmp" "$D10_MINIMAL_MM" "$tmp/result.json"
sha256sum "$tmp/result.json"
git diff --exit-code 7830caee56a48940a5c92b2132be9edde9eaf611 -- src scripts fpl_only
```

29 passed (13 adapter, 16 existing), 3.12 s. PR91 math-only passed exact weights,
leakage, aligned scoring, reproducibility, censoring and team constraints.
Two synthetic CLI exports with 28 players, three fixtures including a double,
400 draws each, 84 expected rows, 858848 bytes, SHA-256
ccbd1a5333dfed0f65b2e99b272250da2a9d9162a01b76e88badb77af79f4b38.
Last run 2.383 s wall, 2.704 s CPU, max RSS 87308 KiB (Linux RUSAGE_CHILDREN,
individual high-water mark, no simultaneous process sum). No result cache.
These are smoke checks only. PR93's 3847.085 s run still fails the resource gate.

## Contract and review boundaries

* See model_lab/d10/test_contract_d10.py synthetic() for the input schema.
  Require immutable local inputs and trusted capture metadata. The manifest binds
  exact file bytes, season, origin and UTC availability. The latest complete
  attempt 15 min to 24 h before deadline wins. A failed origin cannot be filled
  with a later snapshot. No download or manager input. Only 2026-27 is supported.
  Require final, single-fixture, explicitly attributed history through origin−1.
  Aggregate DGW history, unknown zero labels and ambiguous histories fail closed.
* population keys are season, origin GW, cutoff UTC, target GW, lead 0–5,
  fixture ID and official player ID. Excluded F players remain in the denominator.
  Missing Minimal histories yield null. final_labels is a separate fixture-level
  join for verified outcomes. Missing keys stay missing, including DGW legs.
* contract.py observes the original build through private function globals.
  The seed remains 20261206 + fixture ID. scenarios[fixture][draw][player]
  holds [entry, exit, points] on [0,90), with [90,90] unused. The same draw
  index spans both teams. Tests sum minutes and scores to exact weekly parity,
  verify native starts, 11 starters, formation, 990 minutes, paired same-position
  substitutions, maximum five and FplOnlyScorer.decision parity on a toy squad.
  F keeps one GK throughout. No GK substitution, injury or red-card early exit,
  no enforcement of three substitution windows, no individual non-PL workload.
  Penalty rates default to zero, so no explicit penalty miss/save forecast.
  BPS and bonus are approximate. No change to those assumptions.
* minimal.cjs uses PR91 evaluate on history known strictly before the fit freeze,
  then prediction with A–D fitted parameters on one origin history for all leads.
  D ages from the latest observed kickoff. Reuse identical frozen fit inputs
  across origins. The report includes PR91 calibration diagnostics. Target
  distributions are raw minute PMFs, without calibrated target start probabilities
  or a joint PM stream. Compare on matched outcomes only. No common RNG claim.
* Open for independent QA. No eligible original pilot bundle or PR91 recorded
  cohort supplied in these checkouts. Historical parity, capture provenance,
  cross-origin freeze continuity, prospective coverage, 2000-draw sensitivity,
  full resource benchmark including chip-free TS, and release gates remain open.
  Do not use as a current forecast. D11, D12, D16, P05 and the advanced trial
  remain separate. Review exact branch head and rerun above before any decision.
