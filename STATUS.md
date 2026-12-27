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

Run from repository root with PR91 commit available locally. Forecasts use only synthetic inputs. Cohort checks use local archives. Keep outputs local and outside version control.

```sh
set -e
export PYTHONPATH=src:scripts:. OPENBLAS_NUM_THREADS=1
ulimit -v 2097152
tmp=$(mktemp -d)
git archive 235593cd7ac62da28276919753f80004b6f89831 model_lab/site/{minimal-mm.js,mm-generator.js,test_data_lab.cjs} | tar -x -C "$tmp"
export D10_MINIMAL_MM="$tmp/model_lab/site/minimal-mm.js"
(cd "$tmp" && node --disable-wasm-trap-handler model_lab/site/test_data_lab.cjs --math-only)
timeout 1800 python -m pytest -q model_lab/d10 fpl_only/test_contract.py tests/test_run_live_vfinal_joint_simulation.py tests/test_live_locked_ts_bridge.py
python -c 'import sys,pathlib; from model_lab.d10.test_contract_d10 import synthetic; synthetic(pathlib.Path(sys.argv[1]))' "$tmp"
timeout 1800 python -m model_lab.d10.check_cohorts "$D10_MINIMAL_MM"
pin=$(timeout 1800 python -m model_lab.d10.contract "$tmp" "$D10_MINIMAL_MM" "$tmp/fit.json" --freeze-fit)
timeout 1800 python -m model_lab.d10.contract "$tmp" "$D10_MINIMAL_MM" "$tmp/result.json" --fit "$tmp/fit.json" "$pin"
sha256sum "$tmp/result.json"
git diff --exit-code 7830caee56a48940a5c92b2132be9edde9eaf611 -- src scripts fpl_only
```

## QA rework after 53bce4a · PARTIAL

30 passed (14 adapter, 16 existing), 4.59 s. PR91 math-only passed. The separate
freeze step wrote synthetic fit SHA-256
e57074a4d0c92de52177e289f0847ca6134bd0db93472b701c9b834a018df2fc.
Two CLI exports (28 synthetic players, three fixtures, 400 draws each, 84 keys)
took 2.212 and 2.444 s, yielding identical 864429-byte files, SHA-256
e4b903240cb5ad73c1f2a8f08a38c6538126437030520a62ed1c1e75af5ccd6e.

Replayed PR91 offline with the original evaluator and the D10 fit bridge.
The checksum-verified Core database and app/model-lab/archive projection
reproduce all published primary test counts and A–D RMSE to table precision.
The adapter check took 16.595 s, maximum reported RSS 243616 KiB per process.
Each job used a 2 GiB per-process address-space limit. No result cache.
No optional role/news extensions, rolling windows or prospective inference.
PR91 uses season-scoped UUIDs and proxy times here. Keep these rows separate
from the official-ID prediction track. The replay creates temporary local files.

| Season | Input | Test | A | B | C | D |
|---|---:|---:|---:|---:|---:|---:|
| 2022/23 | 26505 | 12020 | 26.05 | 24.57 | 23.62 | 23.94 |
| 2023/24 | 29725 | 12777 | 23.25 | 22.16 | 21.66 | 21.88 |
| 2024/25 | 27283 | 11590 | 25.70 | 24.28 | 23.13 | 23.18 |
| 2025/26 | 29747 | 12346 | 24.43 | 23.74 | 22.61 | 22.60 |
| 2026/27 | 7506 | 2949 | 24.80 | 23.77 | 23.42 | 23.92 |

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
* Freeze exactly once on the development capture. The write-exclusive fit file
  binds pre-freeze rows, their hash, PR91 revision, ranges, parameters, training
  population, start bins and shrinkage. Retain its independently reviewed SHA-256
  outside origin manifests. Only the synthetic example derives it on the fly.
  Every prediction requires that same external pin. Substituting both file and
  trusted pin would be a new experiment and is outside this contract.
  Origin prediction never calls evaluate. The QA revision of GW10 known time to
  freeze + 1 hour keeps 260 selected rows. Subsequent minute revisions and GW12
  change A predictions 60 → 45 → 75 with identical frozen fit and calibration.
  The test also replays the archived rows and rejects a changed fit.
* minimal.cjs checks PR91 source bytes before exposing private training and
  probability helpers and the original calibrated expression in memory.
  D ages from the latest observed kickoff. Per-arm p.start, p.play and p.sixty
  use frozen calibration on each origin PMF. All 12 synthetic Brier scores
  reproduce native PR91 test scores within 1e-14. No joint PM stream for A–D.
* BLOCKED for F historical parity. fpl_only/validation.json contains aggregates.
  Local project, scratch and shared archive searches did not locate the 2026/27
  pl/gw1.json through gw14.json set, the original GW12 and GW13
  official-bootstrap.json.gz and official-fixtures.json.gz pairs with manifests
  for cases 12→12, 13→13 and 13→14, or a verified matching GW14 advanced
  mm.json.gz and manifest for the paired check in fpl_only/validate.py.
  Core and published minute projections cannot replace those original snapshots.
  No new collection. Full six-GW chip-free TS benchmark and 2000-draw sensitivity
  remain unverified. PR93's 3847.085 s run still fails the resource gate.
  No current forecast or promotion. Keep D11, D12, D16 and P05 closed pending
  their separate decisions. Independent review is recorded below.

## Independent QA closure · 2026-12-26 · BLOCKED

Dot accepted the isolated fit and calibration fix on PR94 revision
15fe9c5a408494a97c09f5a59b941161b3040a21. Independent results were 30 Python
passes in 4.84 s (one plugin deprecation warning), PR91 math-only PASS and
all five published cohort counts and RMSE rows reproduced under a 2 GiB
per-process cap (244972 KiB peak reported). This checkpoint changes documentation only.

Dot located release manifest metadata for
[GW12](https://github.com/pdamkier-del/fpl-analytics-app/releases/tag/fpl-forecast-2026-27-gw12-9e03db632b5297c24238e55002baa9992156f9006e510993adc6d501552f2a41)
at 2026-11-23T13:19:06.692127Z and
[GW13](https://github.com/pdamkier-del/fpl-analytics-app/releases/tag/fpl-forecast-2026-27-gw13-0b3f799bfb1eda89b0b18f49bf22507de4572200b562ce2bd2b23e06cdf85598)
at 2026-11-30T21:46:21.998838Z. Both match validation.json and list bootstrap
and fixture hashes. Package bytes remain unverified. Neither supplies the
original pl/gw1.json through pl/gw14.json history. The original GW14 advanced
comparator and matching manifest also remain unverified. Original F parity
and the full six-GW chip-free TS benchmark within 30 min and 2 GiB remain
blocked. No further retrieval, simulation or release action at closure.

## A04 short synthetic checkpoint · 2026-12-27 UTC

Session dot-fpl-A04-audit-20261227T1324Z. Pending independent Dot QA. Full acceptance unchanged.
PR94 base 92375597c0489ff89c1d0d8aa9b6460f2c226c56 (STATUS only over code 15fe9c5a408494a97c09f5a59b941161b3040a21).
Linux, Python 3.12.16, NumPy 2.3.5. Selected source blobs matched the Git tree. pytest unavailable, so extract only the existing synthetic helper. Replay from that base:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=src timeout -k 1 119 prlimit --as=2147483648 python3 -B - <<'EOF'
from pathlib import Path
from datetime import datetime,timedelta,timezone
import tempfile,json,os,time,resource,cProfile,pstats
from model_lab.d10 import contract as lab
lab.verify_sources()
src=Path('model_lab/d10/test_contract_d10.py').read_text()
exec(src[src.index('def synthetic'):src.index('def test_joint_parity')])
with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    m=synthetic(root)
    s,f,t,_,_=lab.load_origin(root,m)
    args=(s,f,root/'pl',m['cutoff'],11,range(11,13),8,10)
    print([x['id'] for x in t if x['event'] in args[5]],lab.fingerprint(m))
    for i in range(3):
        pr=cProfile.Profile()
        w,c=time.perf_counter(),time.process_time()
        if i==2: pr.enable()
        y=lab.F.build(*args)
        if i==2: pr.disable()
        print(i,time.perf_counter()-w,time.process_time()-c,resource.getrusage(0).ru_maxrss,lab.fingerprint(y))
        if i: assert y==first
        else: first=y
    pstats.Stats(pr).strip_dirs().sort_stats('cumulative').print_stats(12)
EOF
```

GW11–12, eight draws per match, fixture IDs 11, 12, 50. NumPy default_rng seed 20261206 + fixture ID.
Manifest fingerprint 142f26d47efea0b10754893f69de62cdf2744b04769fa88ca0b797efff836553.
All three full weekly outputs compared equal, SHA-256 via lab.fingerprint
977fe9ea88ede2872f80caf15bc85ec22542cf75629992d26a12e68ca939cbd7.

| F.build call | wall ms | process CPU ms | process peak RSS KiB |
|---|---:|---:|---:|
| first |29.494|29.338|80968|
| repeat |26.338|26.342|81096|
| cProfile |41.707|41.704|81352|

Imports and fixture preparation precede timing. RSS is cumulative high water. Single samples cannot establish a warm speedup.
cProfile counted 74,283 calls. Within build (41 ms cumulative), simulate_match took 20 ms across 24 calls and choose_intervals 11 ms across 48 calls. Two hypotheses for later testing:

* Interval selection rebuilds IDs, positions and valid indices. Prepare these once per unchanged ordered squad and parameters. Compare every interval and RNG state after each draw including substitutions, tied ranks and zero start probabilities.
* Inside simulation, BPSComponents.__post_init__ took 5 ms cumulative across 580 calls including 20,300 generator calls. Test replacing repeated list construction with ordered field checks retaining integer conversion and all validation. Compare errors for invalid counts and saves, bonus ties and each player's draw-level points.

Times overlap. Require identical source/version records for unchanged dependencies, explicit candidate revision, unchanged seeds, exact scenario and weekly equality plus the baseline hash before comparing timings. No optimization applied.

PR93 at 2d4b0cea8e728276b1767b5af81a7bce7b2e5be8 recorded 3847.085 s for a conditional six-week diagnostic with archive through GW15 and 2400 draws per match. The 30-minute gate failed and peak memory remains unknown. This microprofile cannot attribute that runtime or certify the 2 GiB gate. No hosted, manager, chip, end-to-end D10 export, full horizon, queue, retry, service timeout or cost validation. No release decision.

Independent Dot QA 2026-12-27 UTC: **ACCEPT for the short synthetic checkpoint only**, [PR95 review](https://github.com/pdamkier-del/fpl-analytics-app/pull/95#pullrequestreview-6521712609). Exact e61585c3 fresh clone and compare to 92375597 (STATUS only). Replayed documented bounded command; matched original fixture IDs, manifest, three full output hashes, and 74,283 calls. Independent first/repeat/profile wall 28.441/28.737/68.488 ms, CPU 28.443/28.741/60.115 ms, peak RSS 81,228 KiB. 24 simulate_match, 48 choose_intervals, 580 BPS validation calls. No established warm speedup or attribution of six-GW runtime. Full A04 remains planned, all original acceptance criteria/resource/freshness gates unchanged. Session released after terminal and independent checkpoint review; no production/merge/deployment or new optimization dispatch.
