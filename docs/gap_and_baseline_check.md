# Gap statement and baseline-paper check (25 Nov 2026)

Source: the two baseline papers read in full on 25 Nov (Smartpick, Middleware '23; Cocoa, IC2E 2021). Page and section numbers are those printed in the papers.

## Gap statement (draft for the introduction and literature review)
Smartpick (Mohapatra and Oh, 2023) predicts completion time with a Random Forest trained on past runs; its evaluation fixes the VM family (t3) and Lambda memory (2 GB), and the authors name other instance families and memory sizes as future work (Section 8). Its retraining is triggered by observed prediction error (Section 4.2). Cocoa (Oh and Song, 2021) solves a mixed-integer program but assumes that accurate execution-time inputs are supplied by an external predictor, which it says "may not be true" (Section VI). The open question is whether the split can be chosen for an unseen function or instance type from a measurement taken at selection time, without prior training, and what that measurement costs.

Research questions that test it: RQ2 (prediction on unseen types, families, functions) and RQ3 (epsilon trade-off); RQ1 and RQ4 give the search space and the comparison.

## What the papers document (with locations)
- Smartpick Section 8: plans to "include VM instance families and SL memory sizes". Table 4 and Section 6.1: t3 family, 2 GB Lambda.
- Smartpick Section 4.2 and 6.5.2: retraining when actual and predicted time differ by more than a threshold. Figure 10a shows a first-execution error of about 53 s on AWS before retraining (read from the figure; confirm on the page).
- Smartpick Section 6.2: accuracy within 10 s is 98.5% for Smartpick and 97.05% for Smartpick-r (relay) on AWS; RMSE 6.2 s and 8.2 s. The abstract's 97.05% is the relay variant. Name the variant when quoting.
- Smartpick Section 5 and 6.1: 20 random configurations for each of 5 TPC-DS queries, expanded by +/-5% perturbation to 1,000 samples, shuffled, split 800/200. As described, the held-out samples are from the same five queries and may include near-copies of training points. State this as a reading of the description.
- Smartpick Section 6.3.2: "Cocoa tends to always favor SLs" because of static values.
- Cocoa Section VI (limitations): accurate predictor inputs assumed; "Sharing compute resources for multiple queries" and "Dynamics" listed as open challenges. This is the documented reason for the contention test.

## Cocoa rule check (risk item 36)
`src/cocoa_rule.py` follows Cocoa Section IV: minimise latency, then minimise cost subject to time <= Threshold x minimum latency. Published defaults: SL overhead 1.3, VM cold boot 60 s. Stated adaptations: candidates N_sl in {0,4,8}, N_vm in {0,2}; share snapped to the measured grid; 1769 MB as the closest memory to 2 GB; T_vm taken from our measured EC2-only run (more generous than the paper). `fn_compare.py` runs two variants: Cocoa (published, 60 s cold boot) and Cocoa (warm, sensitivity, 0 s cold boot because our EC2 workers are already running). The published variant adds a 60 s cold start to every VM path, which favours Lambda-only on short jobs; Cocoa's own Section III says serverless wins for short queries. Not re-run on 25 Nov: this is a reading of the code and the papers.

## Request-cost check (risk item 15), from `results/function_benchmark/extra_F_request_costs.csv`
| function | request cost / modelled cost | best pick changes |
|---|---|---|
| matmul_s, matmul_l, gzip, pyaes | 0% (request counts assumed zero, not measured) | 0% |
| thumb | 18.2% | 0% |
| s3xfer | 401.5% | 0% |
Say it this way: S3 requests are not in the cost model; adding them does not change the best pick in any tested case; request counts are assumed zero for four functions; for s3xfer the request cost is larger than the modelled compute cost, so do not call it negligible.

## Column mapping (risk item 29), from `src/fn_compare.py`
- `feasible_%` is the in-bound share: picks whose measured time is within (1+eps) of the best measured time.
- `regret_%` is the extra cost above the cheapest configuration that meets the bound, over all picks.
- `regret_feasible_%` is the same, over in-bound picks only.

## Overnight JSON files (risk item 33)
Keys: fn, total, eps, calibration, calibration_cost_usd, pick_share, predicted_wall, run, error, recalibrated, new_pick_share, factors, rerun. No instance field. State in the report that the instance was derived from the billed price and cross-checked against the run files.

## References (risk item 24), from the two PDFs
- Mohapatra, A. D. and Oh, K. 2023. Smartpick: Workload Prediction for Serverless-enabled Scalable Data Analytics Systems. 24th International Middleware Conference (Middleware '23), Bologna, 11-15 Dec 2023. ACM. 14 pages (printed pp. 29-42). DOI 10.1145/3590140.3592850.
- Oh, K. and Song, M. 2021. Cocoa: Towards a Scalable Compute Cost-aware Data Analytics System. 2021 IEEE International Conference on Cloud Engineering (IC2E), pp. 110-117. DOI 10.1109/IC2E52221.2021.00025.
- Jain, A., Baarzi, A. F., Kesidis, G., Urgaonkar, B., Alfares, N., Kandemir, M. 2020. SplitServe: Efficiently Splitting Apache Spark Jobs Across FaaS and IaaS. Middleware '20, pp. 236-250 (author order as in both papers' bibliographies; check once against the ACM page).
- Still open: SeBS pages; Lambda pricing wording.
