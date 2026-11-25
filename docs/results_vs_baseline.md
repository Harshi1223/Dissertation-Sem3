# Results against the baseline: where Ours differs, where it does not, and why

Written 24 November 2026 from the committed result files (repo at commit 4deb6a6). Every number names its source file. Check each against its source before it goes in the report.
"Ours" is the calibrated split: one 10% run on the target instance, the formula `time(s) = max(s*T_ec2, (1-s)*T_lam) + overhead`, and the rule "cheapest within (1+eps) of the best predicted time". "Smartpick-style" is our re-implementation (the authors would not share code). "Cocoa (published)" is the rule as published; "Cocoa (warm)" is a stronger variant we added as a sensitivity check.

## 1. Headline: metric by method (6 functions x 10 EC2 types, 60 leave-one-family-out cases)

Feasible = share of cases whose measured time is within (1+eps) of the best measured time. Regret = mean extra cost, % above the cheapest configuration that meets the bound. A negative regret means the method is cheaper only because it breaks the bound.

| Method | Feasible % / regret %, eps 0.25 | eps 0.5 | eps 1.0 |
|---|---|---|---|
| **Ours (10% run)** | **93.3 / 2.2** | **91.7 / 2.9** | **98.3 / 7.5** |
| Smartpick-style | 61.5 / 14.4 | 58.3 / 41.3 | 75.0 / 46.0 |
| Cocoa (warm) | 71.7 / 15.2 | 91.7 / 49.6 | 100.0 / 62.9 |
| Cocoa (published) | 23.3 / 42.0 | 75.0 / 85.8 | 96.7 / 102.2 |
| Lambda-only (8 x 1769 MB) | 23.3 / 42.0 | 75.0 / 85.8 | 96.7 / 102.2 |
| Fixed 50/50 | 10.0 / -13.8 | 18.3 / 10.7 | 35.0 / 19.3 |
| EC2-only | 0.0 / -51.3 | 1.7 / -41.0 | 3.3 / -37.4 |
| Best in grid (reference) | 100 / 0 | 100 / 0 | 100 / 0 |

Sources: Ours rows from `results/fn_new/fn_equal_budget.csv` (10% run); all other rows from `results/fn_new/fn_comparison_6fn_10types.csv` (Smartpick-style is 600 cases, the 60 cases with repeated search seeds). In the comparison file "Ours" is the full-run calibration (88.3 / 0.7 at eps 0.25); use the 10% run as the headline because that is the method as designed, and say so. Cocoa (published) picks Lambda-only on our data, so its two rows are identical.

Prediction accuracy (840 predictions, `results/fn_new/paper_A_accuracy_rmse.csv`):

| Method | Within 10 s | Within 10% | RMSE | MAE |
|---|---|---|---|---|
| Ours (10% run) | 99.8% | 87.9% | 1.77 s | 1.03 s |
| Smartpick-style | 91.7% | 69.8% | 7.52 s | 2.97 s |

The paper reports 98.5% and 6.2 s on its own data. Those figures are not reproduced here, and ours are on our workloads, so do not compare the two columns directly.

## 2. In favour of Ours, similar, and against Ours or not shown

**In favour of Ours**
- Feasibility and regret at every eps against Smartpick-style, Cocoa (published), Lambda-only, fixed 50/50 and EC2-only (table above).
- Giving Smartpick-style the same measurement leaves a gap: 63.3% feasible at eps 0.25 against 93.3% for Ours (`fn_equal_budget.csv`). A 2x2 control test (`docs/control_test_2x2.md`) separates the predictor from the selector: the in-bound share changes mostly with the predictor (8 to 32 points when only the predictor is swapped), the cost regret with both. Regret is measured against the cheapest in-bound configuration, which is the aim of our selector, so in-bound share is the fairer comparison between selectors.
- Unseen functions: with a probe the Lambda-time error is 0% (by construction, it measures it), against 28.2% for nearest per-item time, 37.4% for the average and 51.9% for metadata only; in bound at eps 0.25: 100%, 81.2%, 60.0%, 58.8% (`fn_unknown.csv`, 80 cases).
- Live on the 8-vCPU c7i.2xlarge: the pick is 40-53% faster and 62-77% cheaper than Lambda-only; on the m6i.xlarge 13-35% faster and 42-65% cheaper. Hashes matched in every run.

**Similar, or a small gap**
- Cocoa (warm) is slightly more often in bound at eps 1.0 (100% against 98.3%), at a regret of 62.9% against 7.5%.
- Against EC2-only the pick is faster but dearer (it pays for Lambda); on the c7i.2xlarge `wcount` they are the same configuration.

**Against Ours, or not shown**
- Live on the 2-vCPU t3.large the pick is not faster than Lambda-only for `wcount` (about 20% slower), `pyaes` (0.1% slower) and `thumb` (4.4% slower); it is 9-18% cheaper. For `sortint` it is 8.1% faster and 14.7% cheaper. The tool saves money there, not time (`docs/break_even.md`).
- Calibration costs 19-37% of the pick cost on the live runs and 88% for the short `wcount` job on the c7i.2xlarge. It pays for itself in 0.19-0.35 jobs on the larger instances and in 0.9-1.9 jobs on the t3.large (`docs/break_even.md`).
- With a predictor that uses no calibration run (a random forest on hardware features) plus our rule, Cocoa (informed, warm) is more often in bound: 100% at eps 0.5 and 1.0 against 73.8% and 88.8%, at a higher regret (25.6% and 26.7% against 11.4% and 12.7%). This table compares the two rules, not the calibration formula (`fn_hard_baseline_8fn_10types.csv`, 8 functions).
- The 10%-run version has more regret than the full-run version (2.2-7.5% against 0.7-1.0%): it is deliberately cautious because the 10% run over-predicts EC2 time by about 6% (start-up).
- Smartpick-style is a re-implementation and the paper's own figures are not reproduced. Cocoa is the published rule, not its code.
- The offline headline uses 6 functions (8 in the extension); relay runs cover one workload; energy is modelled and not compared with the baseline.

## 3. Each experiment: hypothesis, result, explanation

| Experiment | Expected before running | Observed | Why / limit |
|---|---|---|---|
| Time against EC2 share | V-shaped: time falls as work moves to Lambda, then rises once EC2 is the slow side; minimum at s* = T_lam/(T_ec2 + T_lam) | `sortint` on the t3.large: minimum 15.3 s at share 0.10, 15.6 s at 0.15, then rising almost linearly to 102 s at EC2-only (`results/checks/grid_sortint.csv`); `wcount` minimum 9.1 s at 0.15 | This is the curve Diego asked about: the fall from share 0 to 0.2-0.3 is the left side of the V. The balance point predicts the tool's pick |
| Prediction accuracy | One calibration run makes both parts nearly linear in items, so error is small; a random forest without a target-type run has higher error on unseen types | 87.9% within 10% against 69.8%; RMSE 1.8 against 7.5 s | Formula error 0.47% when EC2 is the bottleneck, 2.79% when Lambda is. Limit: our data, not the paper's |
| eps trade-off | More allowed slowdown gives cheaper picks and more cases in bound | Ours: 93.3, 91.7, 98.3% in bound at eps 0.25, 0.5, 1.0, with true time over best 1.11, 1.26, 1.50 | Cost falls and time rises as eps grows, as expected. The percentages do not rise smoothly: see section 4 |
| Equal information | If the gap is only about extra measurement, rescaling Smartpick-style by the same measurement closes it | It barely moves: 61.7 to 63.3% at eps 0.25 | The gap is the selection method and predictor, not only the measurement |
| Search space | A wider space (more EC2 types) finds cheaper picks | Restricted space (one t3 type, 2048 MB): best time 32.5% slower; gains continue up to 10 types (`fn_search_space.csv`) | Diminishing returns, not a flat gain |
| Unseen functions | A probe of the function itself beats guessing from other functions | Probe 0% Lambda-time error; best alternative 28.2% | Probe error is zero by construction; the cost is the probe itself |
| Live tool, three instance types | The pick follows the hardware | `sortint` picks 0.15 on the t3.large and 0.70 on the c7i.2xlarge; `wcount` 0.20-0.25 then EC2-only | A fixed split cannot follow this. 3 repeats each, so ranges are reported |
| Probe noise | Repeating the calibration should not move the pick much | 15 repeats on the t3.large: probe spread 1.0% (`sortint`) and 2.5% (`wcount`); pick unchanged at eps 0.25 in 15 of 15; at eps 0.5 `wcount` moved to the next step in 2 of 15 (`docs/overnight_checks.md`) | An earlier 25% probe spread on `wcount` was not repeated, so it depends on when the probe runs |
| Best in grid | The pick should be the cheapest share inside the measured bound | At eps 0.25 it was for both functions; `wcount` at eps 0.5 picked 34% slower than the fastest, inside the bound | Best of 15 shares in steps of 0.05, not the true optimum |
| Relay | Starting EC2 late and handing over should beat Lambda-only | m6i.2xlarge: 23.6% faster and 41.8% cheaper; t3.2xlarge with surplus credits: 3.3% slower, 9.2% cheaper; t3.large (job x10): about 4 times slower, 9.5% cheaper | Billing and boot time decide it; one workload (`gzip`) |
| Serial reference | Lambda-only with many slices reproduces the serial output | 14,000 `gzip` items: serial 1,829.7 s, Lambda-only 74.0 s, identical hash | One function, one run |
| Energy | Modelled only | Not compared with the baseline | Diego: "only collect things you can compare". Keep as a short labelled extension or drop it from the claims; ask him |

## 4. The dips in the eps curve (Diego's question)

Diego asked why the percentage in bound goes from 62 to 58 and then to 75 as eps grows. Those are the Smartpick-style numbers (61.5, 58.3, 75.0). Ours goes 93.3, 91.7, 98.3. The per-case file (`results/fn_new/fn_epsilon_explain_by_case.csv`) shows three things.

1. **The grid is discrete.** There are 14 candidate shares, so the pick moves in steps. When eps rises past a step the pick jumps to the next, cheaper, slower share, and its true time ratio jumps, for example from 1.0 to 1.54 times the best.
2. **The pick sits on the edge of its own bound.** For Ours between eps 0.4 and 0.5, 5 cases dropped out of bound and 2 entered, a net loss of 3 cases of 60 (96.7% to 91.7%). The five that dropped were `thumb` on four instance types and `matmul_l` on the c6i.large; after the step their picks sat at 0.98-1.00 of the predicted bound, so a small prediction error pushed them outside the true bound.
3. **Smartpick-style flips in a few function and type groups.** Its edge is 0.93 at eps 0.5 against 0.84 for Ours, and its in-bound share for `pyaes` falls from 90% to 40% between eps 0.25 and 0.5 while `matmul_s` rises from 30% to 60%. I have not traced why those two flip; the cases are in the file. Its search is also randomised (a Gaussian-process search).

The dips are 3 net cases of 60 for Ours (5 points) and 19 of 600 for Smartpick-style (3 points), smaller than the 95% bootstrap intervals (about plus or minus 7 points or more for 60 cases). So the honest statement is: the curve is a step function of a discrete grid with picks near the edge of the bound, and the dips are within noise; the trend (more eps, cheaper, slower, more cases in bound) holds.

## 5. Suggested questions for Diego

1. Energy: keep as a short labelled modelled extension, or drop it from the claims?
2. Is 6 functions in the headline (8 in the extension, plus three live instance types) broad enough to generalise?
3. How should the report treat the t3.large result where the pick saves money but not time?
