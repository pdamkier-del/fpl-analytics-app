# I12 — result, 2026-12-12
Protocol frozen b6f64a2107966953a8efcc9914c5fe17b3ee159a before execution. [Source](intelligence-i12-bounds.py) at 4efe0d2c5996a1907fd7ebc5e1b82ab3ad47b161, git blob c917e8ec5d4c1f8469a08a52df4eef58fcba3258 verified equal to locally executed file; SHA256 14e41a2b026010519becafc8ee2ddd8cb727a9a5273d1473c2c2e576b3ad8afb. Run python intelligence-i12-bounds.py, Python 3.13.5, Linux-6.18.64-x86_64-with-glibc2.41. Standard library only, no real player or manager data.

## Bound proof
For a partial assignment with cumulative cost C and gain G, remaining slots i..n-1 and r remaining changes, the relaxed suffix optimum U(i,r) maximizes additive gain ignoring budget and club cap, while L(i,r) minimizes cost under the same relaxation. Every legal completion belongs to this relaxation, so its final cost >= C+L and final gain <= G+U. The exact-k paid penalty p=500 max(0,k-FT) is constant. Therefore prune if C+L>bank, or if G+U-p is strictly below an existing feasible incumbent. Strict rather than weak inequality preserves equal-value canonical tie candidates. Club counts consist only of fixed members and assigned final slots; once count>3 no continuation can reduce that count. No partial negative-gain or over-budget pruning except the proven suffix tests. With disjoint candidate IDs, one unique slot assignment per bundle, and complete recursion otherwise, every optimum survives. This does not prove a bound for joint autosubs/captain or changing future transfer paths.

## Executed tests
240 synthetic four-slot states with nine choices each, exact k=0..4, independent itertools.product oracle verifies optimum integer score AND lexicographically smallest assignment for all 1200 cells in each of three repetitions. All random cells feasible; separate infeasible edge cases checked. Exact integer arithmetic, negative gains, paid penalty, keep, tie, zero bank, infeasible count cases. Explicit fixtures:
- Expensive upgrade cost +10, gain +400 followed by financing cost -10, gain -100; two FT and bank0. Optimal two-transfer bundle +300 hundredths despite negative financing leg and temporarily over-budget first leg.
- Two initially full clubs exchange players; neither one-leg move feasible, both together yield +400 hundredths and valid final roster.
- Negative values, equal choices, no affordable replacement, lexicographic ties.
All assertions passed. No full real TS regression or official transfer sequencing validation; abstract simultaneous final bundle and position compatibility by construction.

## Results
| Metric | Value |
|---|---:|
| Synthetic states | 240 |
| Exact-count cells compared | 1200 |
| Mismatches | 0 |
| Cartesian tuples enumerated by oracle | 1574640 |
| Oracle feasible leaves | 603426 |
| Bounded feasible leaves | 2352 |
| Bounded recursion nodes visited | 79895 |
| Transfer-count prunes | 25109 |
| Budget-bound prunes | 15006 |
| Value-bound prunes | 27913 |
| Club prunes before child visit | 6940 |

Compared with feasible leaves in oracle, bounded search scores 99.610% fewer feasible leaves. This is not a reduction in all visited nodes or a comparison with existing heuristic beam. Three alternating local timing repeats in seconds: exhaustive [1.567572209,1.574068235,1.489788595], bounded [0.106225434,0.048178036,0.046283522]. Median 1.567572209 vs 0.048178036, ratio 32.54x, reduction 96.93%. Includes DP construction and recursion, not synthetic state generation, full TS scenario scorer or storage. First bounded run slower; only three repeats, no memory/hosting profile. The 240 states are synthetic, not independent historical GW. No forecast accuracy or real transfer optimization claim.

## Handoff
PASS for I12 isolated additive problem. A04/R06/R07 can use this as a cheap exact proposal oracle, compare with MILP and vectorized alternatives, and handle duplicate player IDs and more slots. For real joint TS, use additive score to order proposals only unless a separately derived admissible upper bound covers all contributions and future state/arm; unsafe to prune real candidates on these gains alone. U05 must implement verified joint chip paths and rules before teacher C binding. Preserve I01 blocked status and all I02/U/D/P/A/R gates, #87 and Codex hold. No extra spend, production change, model promotion, deployment or new schedule.
