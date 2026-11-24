# Closing the rubric gaps: methodology alternatives, synthesis with theory, objectives attained

Written 23 November 2026. Numbers are copied from `docs/rq_map.md`, `docs/relay_run.md`, `docs/report_tables.md`, `docs/phase2.md` and `docs/limitation_options.md`; check each against its source before it goes into the report.
References [1] Amdahl, [2] Ernest and [3] CherryPick are in `references_verified.md`. Any other work named here must be looked up before it is cited.

## 1. Alternative methodologies considered and the choice justified (rubric: Artefact and methodology, 27%)

One table for the method chapter. Each row is a design decision, the alternatives, what was chosen, and the evidence that justifies it.

| Decision | Alternatives considered | Chosen | Why (evidence) |
|---|---|---|---|
| How to predict run time on a new instance type | (a) Random forest on configuration features (Smartpick-style); (b) random forest with hardware features; (c) similarity matching to a known function; (d) a formula from one short calibration run | (d) calibration formula, with (b) kept as a comparison | Within 10% of actual time: 87.9% for ours against 69.8% for Smartpick-style; RMSE 1.8 s against 7.5 s (`rq_map.md`). Formula error 0.47% when EC2 is the bottleneck and 2.79% when Lambda is. Similarity on metadata alone had 51.9% Lambda-time error against 28.2% for nearest per-item time and 0% for a probe (`limitation_options.md`). A random forest needs grid data from the target type; the formula needs one 10% run |
| How to choose the split from the predictions | (a) Smartpick's Eq. 4 search (random forest with Gaussian-process and probability-of-improvement search); (b) Cocoa's published rule; (c) cheapest split within (1 + ε) of the best predicted time; (d) fixed splits (50/50, EC2-only, Lambda-only) | (c) | Skills grids, family-level cost regret at ε 0.25: ours 2.6%, Smartpick-style 17.3%, Cocoa 17.9% (`phase2.md`). Fixed 50/50 overruns the time bound by 102% at ε 0.5 |
| How much information each method gets | Give ours a calibration run and the baseline none, or give both the same | Both (equal-information comparison) | Answers the objection that ours simply measures more; Smartpick-style rescaled by the same measurement still loses (`report_tables.md` section 3) |
| What to run the experiments on | (a) Spark with TPC-DS as in the paper; (b) SplitServe's own stack; (c) a lightweight function runner on EC2 and Lambda | (c) for the main evidence; (a) and (b) only in the earlier Spark phase | Spark and TPC-DS at the paper's scale needs weeks; the supervisor asked for the baseline's metrics only; SplitServe was measured in the Spark phase (39 fixed-mix runs and the default allocation). The runner gives 10 instance types x 8 to 10 functions with hash-checked output |
| Which workloads | One job (skill extraction) or a justified mix | Mix: CPU, memory, network, process fork, a second language, short and long | The supervisor asked for a justified mix; the mix is in `report_tables.md` section 1 |
| How many calibration items | 5%, 10%, 25% of the job | 10% by default | All three measured (`results/fn_raw/calibration/`); the 10% run over-predicts EC2 time by about 6% (start-up), kept as a safety margin offline and corrected in the live tool |
| How to validate | Random split, or leave one hardware family out; modelled or real runs | Leave one family out, plus paired real runs | Unseen hardware is the question; 10 paired rounds on a real t3.large, shuffled order, all hashes match |
| Relay | Model only, or real runs | Both | Model (`src/relay_model.py`) then real runs on t3.large and on 8-vCPU VMs (`relay_run.md`) |
| Prices | On-demand, spot, savings plans | On-demand | Stable and published; spot and savings plans stated as limits |

What to write: one paragraph per row would be too long. Use the table, then three sentences on the two decisions that matter most (the predictor and the selection rule).

## 2. Synthesis with theory and insight (rubric: Evaluation and analysis, 25%)

The top band asks for data tied to theory and conclusions that show understanding. Five links the data already supports; each is a short paragraph in the discussion.

1. **Why one measurement is enough: both parts are close to linear in the number of items.** The time of an EC2 share is `max(s * T_ec2, (1 - s) * T_lam) + overhead`, so wall time is V-shaped in `s` with its minimum at `s* = T_lam / (T_ec2 + T_lam)` (makespan minimisation over two workers of different speed). The formula error of 0.47% to 2.79% shows the linearity holds. This is the same idea as Ernest [2], which fits a parametric model from small runs, applied to the split instead of the cluster size. It also explains the odd curve the supervisor asked about: the dip in time from share 0 to about 0.2 to 0.3 is the left side of the V.
2. **The optimum moves with the hardware, so fixed splits fail.** `sortint` picked EC2 share 0.15 on a 2-vCPU t3.large and 0.70 on an 8-vCPU c7i.2xlarge; `wcount` went from 0.20 to 0.25 to EC2 only. A fixed split cannot follow this. Search-based methods such as CherryPick [3] find a good configuration by measuring many; the calibration finds it by measuring two things once.
3. **A serial stage sets a floor (Amdahl [1]).** In `wcount` the reduce took about 10% of the run (0.56 to 0.62 s of 5.9 s on the c7i.2xlarge) whatever the split, so extra Lambda slices cannot remove it. The same logic explains the relay result: a long boot or a slow handover is serial time.
4. **Billing changes the answer.** Relay beat Lambda-only on the m6i.2xlarge (23.6% faster, 41.8% cheaper) but not on the t3.2xlarge once surplus CPU credits were counted (3.3% slower, 9.2% cheaper). The finding is not "relay wins" but "relay wins when the VM boots in 12 to 14 s and is billed per second without credits".
5. **The ε curve is not smooth.** In-bound percentages do not rise steadily with ε and the dips are real in this data (`report_tables.md` section 2: the pick sits at 0.70 to 1.00 of its own bound). A likely reason is that a small change in ε switches the pick to a different share, so the measured result moves in steps. Check this against `results/fn_new/fn_epsilon_explain.csv` before stating it as the cause.

Break-even analysis (done 23 Nov, `docs/break_even.md`): on the c7i.2xlarge and m6i.xlarge the calibration pays for itself within the first job (0.19 to 0.35 jobs) against Lambda-only; on the t3.large it needs about one to two jobs, and for `wcount`, `pyaes` and `thumb` the pick is slower than Lambda-only (0.1% to 20.6%), saving money but not time. Calibration is 19% to 88% of the pick cost of a short job. This turns the weakness "calibration is expensive for short jobs" into a quantified result with its limits.

Structure for each research question in the discussion: finding, mechanism (the link above), how it compares with the literature, what it means for a user, the limit.

## 3. Objectives specified and attained (rubric: Specification, 5%)

The rubric's top band is "specified, appropriate and fully achieved or surpassed". The way to get there honestly is to separate the core objectives (all achieved) from the extensions (stated as partial), and to say so at the start and again in the conclusion. Do not drop an objective in the conclusion that was never stated at the start.

| # | Objective | Status | Evidence | Wording for the report |
|---|---|---|---|---|
| O1 | Measure how cost and time vary across EC2 types, splits and Lambda sizes (RQ1) | Achieved | 14 types for skills; 10 types x 8 functions; search-space analysis | "Achieved" |
| O2 | Predict run time on unseen types, families and functions (RQ2) | Achieved on our data | 87.9% against 69.8% within 10%; unseen functions live (`sortint`, `wcount`) | "Achieved on our workloads; the paper's own figures (98.5%, 6.2 s) are on its data and are not reproduced" |
| O3 | Study the trade-off as the allowed slowdown ε changes (RQ3) | Achieved | ε curve, bootstrap intervals, dip explained | "Achieved" |
| O4 | Compare with Smartpick-style, Cocoa, fixed splits, EC2-only and Lambda-only (RQ4) | Achieved against our re-implementation | Fidelity table, equal-information comparison, 1000 trees and 30 seeds | "Achieved against a re-implementation of Smartpick, because the authors did not share their code" |
| O5 | Validate the choice on real runs | Achieved, small | Live tool on 3 instance types, 5 functions, 3 repeats each; 10 paired rounds | "Achieved; 3 repeats, so ranges are reported" |
| E1 | Real relay runs | Achieved for `gzip` | t3.large, t3.2xlarge, m6i.2xlarge | "Extension, one workload" |
| E2 | Jobs with a shuffle and a final stage | Partly | One function (`wcount`) on two instance types | "Partly achieved" |
| E3 | Reproduce Smartpick's full system | Partly | Components (RF, GP and PI search, Eq. 4, relay, retraining) rebuilt; Spark, GCP and Redis not | "Not an objective; components rebuilt" |
| E4 | Energy | Modelled only | Published coefficients | "Secondary, modelled" |

Why this counts as honest and not as re-scoping: the four research questions were fixed on 21 Nov and the main question was set earlier; O1 to O5 follow them. E1 to E4 are the items that were added to answer the supervisor's concerns or the limitations list, and they are labelled as extensions from the start.

## What to do, in order

1. Section 1 table: paste into the method chapter (30 minutes to adapt).
2. Section 3 table: put the objectives in the introduction and the same table, with "attained" filled in, in the conclusion.
3. Section 2: write the five paragraphs in the discussion; the break-even analysis is done (`docs/break_even.md`).
4. Look up and verify any literature before citing it (FunctionBench, SeBS, AWS documentation).
