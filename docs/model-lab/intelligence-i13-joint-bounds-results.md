# I13 — result, 2026-12-13
Protocol frozen 01d31ec8d05df71137016e93026292be45475cba. Executed [source](intelligence-i13-joint-bounds.py) at fd6d46b1b7f571e8fca6b9186814e2d59b0cdd3d; remote git blob 09615ac4f2bd1f695bc6833487860e5865dc202c equals locally executed file, SHA256 1835e995012ca0224921c6abbd3d595ec295554aa6a9d2bcd511878161aa0322. Command OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python intelligence-i13-joint-bounds.py. Local Python 3.13.5, numpy 2.3.5, Linux-6.18.64-x86_64-with-glibc2.41. No live or manager data.

## Proof
With a nominated XI, exact goalkeeper substitution and exact captain/vice bonus, the only unresolved contribution is field autosubs. If k field starters are absent, any allowed reserve subset contains at most k appearing reserves, so its score is bounded above by the sum of the min(k,3) largest nonnegative appearing reserve scores, padding zero. Ignoring negative reserve points and legal formation/bench priority relaxes, never tightens, the feasible choice set. Add this to signed nominated starter points, exact GK fallback and captain expectation. For arbitrary XI, any actual scorers occupy at most one GK and ten field slots; per-draw largest positive values bound base score, plus max of joint expected captain/vice bonus over all distinct squad pairs. BB sums all signed squad points and the chosen captain bonus (or max over all pairs when XI unrestricted). Positive discount weights preserve inequalities; exact paid-transfer penalty subtracted. These bounds retain dependence from aligned draws and require absent scores zero. For incomplete slots, the proposed relaxation in protocol is mathematical only, not implemented or tested here. Fixed-policy bound is NOT admissible for a different lineup policy; unrestricted-XI bound is admissible under stated rules but looser. No proof for arbitrary future transfer/FH/chip pathways.

## Executed evidence
80 synthetic states, 3 active slots, 5 choices each, 15-player roster, two weeks with 64 aligned draws, fixed squad after current actions. 640 exact-count/arm cells (4 infeasible), same optimal value AND canonical slot tuple or infeasible for all three alternating timing repetitions. Compare all legal final candidate squads to bound-filtered evaluation of the same pool, not existing TS beam. All 9100 feasible candidate-arm scores checked against both bounds, no violations beyond 1e-10. Negative score, absent captain/negative vice, all absent and all-zero fixtures passed. Exact scorer is an adapted implementation of pinned B-preview subset autosub semantics, not an actual imported live scorer; nominated XI uses local slot order for ties. Both variants share candidate construction and scorer; this is a search parity test, not independent validation of official FPL rules. No FH, TC, WC, later transfers, changing prices or unrestricted XI optimization. Synthetic choices are disjoint by position/slot.

| Metric | Value |
|---|---:|
| Full detailed candidate-arm evaluations | 9100 |
| Bounded detailed candidate-arm evaluations | 2165 |
| Skipped after admissible comparison | 6935 |
| Fewer detailed evaluations | 76.21% |
| Mean fixed-policy bound slack, weighted points | 1.5430377747 |
| Max fixed-policy slack | 4.3921875 |
| Mean unrestricted-XI bound slack vs fixed policy | 8.5421768544 |
| Max unrestricted-XI slack vs fixed policy | 18.2484375 |
| Full median seconds | 4.615344984 |
| Bounded median seconds | 2.589493442 |
| Speed ratio | 1.7823x |
| Time reduction | 43.90% |

Full times [4.694825755,4.561054508,4.615344984]; bounded [2.589493442,2.403274006,2.641971561]. Includes candidate enumeration, lineup preparation, captain matrix, sorting and both bounds for bounded mode, detailed scoring. Excludes generation and separate audit pass. Three repeats only, no memory/hosting profile or actual TS runtime. No independent optimized XI oracle; unrestricted bound checked against nominated policy only, proof given separately. Comparing fixed bound against I10 fast lookup may change economics substantially; this experiment uses original-style subset loop, not I10. The full candidate pool is enumerated before pruning, so savings are score calls, not enumeration. No model fitting, full suite or CI, no costs.

## Handoff
PASS isolated I13 scope. For R06/R07 evaluate inexpensive fixed-policy bounds and I10 together, then derive tighter bounds for unrestricted lineup and future-state paths. Do not use fixed-policy bounds to prune arbitrary joint lineup optimization or across chip timing/transfer-count arms. For A04 require actual archive parity, tie and rule identity, cost and peak memory profile. Corrected C teacher remains missing; I01/I02/U05 and all existing release gates, Codex hold and #87 unchanged. No production modification, paid resources, deployment, schedule or owner changes.
