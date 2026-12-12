# I09 result — 2026-12-12
Protocol frozen at 82e00e0f30d66f0b8d01741690333fba71ddac66 before execution. [Source](intelligence-i09-toy.py) committed at 17c2b0b8f9067bccba06f44e2ad4de5fdb3df23d; local executed SHA256 f2181a633033af7de968dcbf6c092969a9b5047f36f85c22ca3eec87e91770cf; git blob c0d3d61169a71b29c3237c73d799a3e0bce67741 verified against remote. Run: OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python intelligence-i09-toy.py. Local Python 3.13.5, numpy 2.3.5, scikit-learn 1.8.0; not pinned production Python 3.12. All embedded assertions passed. No full model suite or CI run. No private/live inputs. Fixed synthetic seed; every origin distinct. All first-count strata and protected financing candidate retained when present.

| Partition | Origins | States | Feasible candidate labels |
|---|---:|---:|---:|
| Train | 12 | 144 | 4093 |
| Validation | 4 | 48 | 1243 |
| Calibration | 4 | 48 | 1285 |
| Held-out synthetic test | 16 | 192 | 5394 |

Validation Ridge: recall 48/48, mean regret 0; HGB: 47/48, mean regret .0136294, max .6542116. Ridge selected by predeclared rule before evaluating test. Calibration MAE .3195492, absolute error p90 .662897 (descriptive). No adaptive tuning after test.

| Test policy | Exact-best recall | Mean regret J | p95 regret | Max regret | Scored bundles | Measured ranking+scoring s |
|---|---:|---:|---:|---:|---:|---:|
| Marginal h | 181/192 (94.27%) | .0328820 | .0846258 | 1.2810452 | 1339 | .03052 |
| Independence-aware h_ind | 188/192 (97.92%) | .0154143 | 0 | 1.7948744 | 1339 | .02113 |
| Learned Ridge residual | 192/192 (100%) | 0 | 0 | 0 | 1339 | .06109 |
| Exact enumeration | 192/192 | 0 | 0 | 0 | 5394 | .07421 |

70 test states have a protected financing pair. Learned policy and both heuristic controls use identical evaluation budgets: 75.18% fewer score calls than exhaustive, not 75% wall-clock savings. Ridge is ~17.7% faster than exhaustive **only for this isolated single-run ranking/rescoring stage** but ~2.9x slower than h_ind. Feature generation and full label creation .67049s, fit .07578s. No hardware repeat, CI, end-to-end speed measurement or uncertainty intervals. Full enumeration is cheaper than complex ML on many tiny tasks; vectorized analytical joint scoring or cached exact contributions may outperform all three. Test labels precomputed for measurement only; prediction uses features only. Timing excludes initial generation (including oracle labels) and training, and is not U04/I01 benchmark evidence.

Important design limitations: teacher score is additive across two active slots with fixed captain and position-specific backup; full FPL XI/bench ordering, cross-position substitutions, DGW, future state transitions, 3+ transfers, chips, changing sale prices, true outcomes, all-player scouting and historical cutoffs absent. All candidates enumerated before ranking, not full search acceleration. Fixed roster other slots implicit, legal club cap, position and budget checked; current price=purchase for toy. Synthetic club absence patterns especially amenable to linear regression; 192 states are grouped in 16 synthetic origins and not independent real GW. The validation and test origin-specific shock values overlap by design; no out-of-distribution or forecast validation claim. Feature/protocol uses absolute toy J (equivalently subtract same state-specific constant for ranking); I01 reference-relative label and corrected C teacher still required. Test scope is the embedded assertions and exact enumeration, not full U04 cases or independent implementation of production TS.

Conclusion: PASS for bounded I09 engineering proof; NO-GO for real deployment or claim of 50% speed improvement. A mathematical independence-aware baseline is strong and faster, so retain it as comparison for I02; investigate exact joint expectation precomputation before adding ML (A04/R07). Corrected C missing; I01 remains blocked; I02/I05 unchanged. Do not select or refit based on this toy test for real holdout. Zero paid spend, no production changes, no schedule activation. Source and result may be reused in isolated research only.
