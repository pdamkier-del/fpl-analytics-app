# I11 — result, 2026-12-12
Protocol frozen at a43db00bae2f047a7b70e93ac246e8b1fb187d9e before execution. [Source](intelligence-i11-captain.py) at 62deca4516fa6fd516bfdad29bde87a3f129200b, blob b19bc2d0df1b5163e65d64c67abb724cc3886cc2 matches locally executed file exactly (SHA256 af0693413ddee936113b3f0a8aaed7613cce12314d208f137401d724a7625332). Run OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python intelligence-i11-captain.py. Python 3.13.5/numpy 2.3.5/Linux-6.18.64-x86_64-with-glibc2.41. Not production Python 3.12 or Render. Reference formula transcribed from pinned B-preview scripts/b_preview_ts.py f5ff69303214fb045d63d6f1a4388d71042fb2db (blob d42a9c7c59fdc15041db38f60548991cf07b9dd6), not a full execution of that scorer.

## Parity
All assertions passed. At each of 200,1000,4000 draws, 1000 random nominated XI and 1000 queries with one same-position replacement relative to an anchored XI; total 6000 integer-points XI matrices, maximum finite-entry difference 0, same row-major captain and vice selection and expectation. Overlap queries can repeat. 100 continuous-point XI comparisons at 200 draws, max difference 1.6653e-16, within 1e-12; continuous argmax tie parity not claimed (reference fallback for near ties needed). Explicit negative vice, absent captain/vice, diagonal, reordered XI, tied all-zero scores, weekly DGW appearance abstraction, bad shape, zero draws, absent nonzero and nonfinite cases checked. This is formula parity with fixed nominated XI, not official rules or full XI/chip validation. No real player/manager data. Synthetic XI selection has position counts only, no club or budget feasibility; query scope assumed nominated.

## Timing (ms)
Seven repetitions, median per workload. Separate build medians (include validation and dense construction), warm query medians (index XI and choose captain/vice), cold estimate = sum of build and warm medians, NOT directly timed cold total. Query timings alternate order; build measured before query timings, not interleaved as originally envisioned. No peak RSS or end-to-end TS measurement. Values rounded below.
| Draws | Sequence | XI queries | Reference | Warm | Cold estimate |
|---:|---|---:|---:|---:|---:|
|200|random|1|.028|.008|5.497|
|200|random|10|.231|.060|5.548|
|200|random|100|2.311|.784|6.273|
|200|random|1000|22.001|7.598|13.087|
|200|overlap|1|.021|.007|5.495|
|200|overlap|10|.194|.058|5.547|
|200|overlap|100|2.211|.618|6.107|
|200|overlap|1000|23.627|6.840|12.328|
|1000|random|1|.054|.009|23.916|
|1000|random|10|.524|.065|23.972|
|1000|random|100|5.129|.791|24.698|
|1000|random|1000|51.935|7.698|31.605|
|1000|overlap|1|.051|.007|23.915|
|1000|overlap|10|.496|.059|23.966|
|1000|overlap|100|5.234|.649|24.556|
|1000|overlap|1000|53.016|5.981|29.889|
|4000|random|1|.245|.009|95.178|
|4000|random|10|2.691|.117|95.285|
|4000|random|100|25.735|.900|96.068|
|4000|random|1000|282.534|8.143|103.311|
|4000|overlap|1|.164|.008|95.177|
|4000|overlap|10|1.693|.083|95.252|
|4000|overlap|100|17.548|.700|95.869|
|4000|overlap|1000|198.592|6.624|101.793|

Build median 5.489/23.908/95.168 ms. Matrix payload 3,699,200 bytes per GW (six independent GWs ~22.2 MB decimal); input array payload 1,224,000/6,120,000/24,480,000 bytes for the three draw counts respectively. Does not include temporaries, Python overhead, caches or other MM/PM/TS memory. At 1000 queries random, warm-only speed ratios 2.90/6.75/34.70; cold estimated reductions 40.5%/39.1%/63.4%. Overlap cold estimated reductions 47.8%/43.6%/48.7%. All tested <=100 queries slower including build. Approximate break-even from N*=build/(reference_per_query-warm_per_query), using observed 1000-query means derived from batch medians: random 381/541/347 queries, overlap 327/508/496; these are interpolated planning estimates, not measured thresholds. Actual number of distinct scorer cache misses, not total optimizer calls, determines payoff; existing decision LRU must be included in real profiling. Dense allocation should be bounded; smaller candidate subsets, lazy pair cache and exact direct fallback are future candidates, not implemented here.

## Decision
PASS for I11 isolated experiment only. Recommend A04 compare direct vs dense adaptively based on actual per-GW cache-miss count, memory and identity; no automatic adoption. Validate full archived baseline, captain ordering near ties and production dtype, scenario ID/cutoff and immutable input hashes; fail closed on invalid arrays. No code change to locked model, full CI, Render, model learning/approval or deployment. I01 corrected C-teacher, existing Codex hold, #87 and U/D/P/A/R gates unchanged. Zero additional paid resources.
