# Report outline

Working title: Calibration-guided EC2/Lambda allocation: a Smartpick-style baseline across instance types.

Length: about 20 pages, 4,000 to 6,000 words. No table of contents, no code in the report. The configuration manual is separate and written last.
The comparison method is called Smartpick-style throughout and is stated to be our re-implementation. All runs are on AWS us-east-1.
Updated 23 November 2026: four research questions (see `docs/rq_map.md`); relay runs, the two newest functions and the surplus-credit correction added.

| Section | Words | Content |
|---|---|---|
| Abstract | 150 | Question, method, main numbers, main limit |
| 1. Introduction | 450 | Hybrid EC2 + Lambda; Smartpick (Middleware 2023) as baseline and the gap its Section 8 names; main question and RQ1 to RQ4; contributions |
| 2. Background and related work | 900 | Written as a literature review, one short paragraph per area, each ending with what it leaves open for this study (see the areas below) |
| 3. Method | 900 | Six headline functions on ten EC2 types and why (`docs/report_tables.md` table 1); grid and reference hashes; cost model (table 4); one 10% calibration run and the formula, with a worked example; cheapest-within-(1+epsilon) rule; Smartpick-style re-implementation and fidelity table; Cocoa rule; leave-one-family-out evaluation; hypothesis for each experiment; the live tool, the unseen function `sortint` and the two-stage function `wcount` |
| 4. Results | 2,300 | 4.1 RQ1 coverage and search space; 4.2 RQ2 prediction; 4.3 RQ3 selection and epsilon (including the non-monotonic dip); 4.4 RQ4 comparison, equal-information check, intervals and robustness; 4.5 live tool on real instances (three repeats on `sortint` and `wcount`, calibration cost, probe noise); 4.6 relay on real VMs (two runs, surplus credits on t3) |
| 5. Discussion and limitations | 650 | When hybrid pays off; cost-model gaps (about 11% slice billing, S3 requests, t3 surplus credits); calibration cost on a single job; serial reduce step of two-stage jobs; Lambda probe noise and run-to-run variance; re-implementation; AWS only; small scale; relay and SplitServe evidence; energy as a labelled extension |
| 6. Conclusion and future work | 250 | Answers to the four questions; GCP and multi-VM clusters; memory limits and failure handling |
| References and appendix | n/a | Instance and price table; datasheet; reproduction steps |

Total about 5,600 words.

## Literature review: areas for Section 2

Status of each reference: verified means checked against a publisher or proceedings page (`references_verified.md`); to find means not yet looked up and must be checked before it is cited.

| Area | What it covers | References |
|---|---|---|
| Hybrid serverless and VM analytics | Smartpick (random forest, Bayesian search, relay, retraining), Cocoa, SplitServe | Smartpick, Cocoa, SplitServe: verified except a few details (see `references_verified.md`) |
| Performance prediction for cloud jobs | Ernest | Ernest: verified |
| Searching configurations | CherryPick | CherryPick: verified |
| Parallel speed-up limits | Amdahl; the serial reduce step in `wcount` | Amdahl: verified |
| Serverless benchmark suites | where the six functions come from | FunctionBench, SeBS: to find |
| Lambda memory, CPU and billing | 1769 MB = 1 vCPU; billing per millisecond and per GB-second | AWS documentation: to find |
| Burstable instances and credit billing | T3 unlimited mode and surplus credits (relay and live-tool costs) | AWS documentation: to find |

## Figures (all in `results/figures/`, listed in `figure_list.md`)

| Figure | Section |
|---|---|
| `fig_architecture.png` workflow of the live tool | 3 |
| `fig_v_curve.png` wall time against EC2 share | 3 or 4.1 |
| `fig_accuracy.png`, `fig_calibration.png`, `fig_unseen_function.png` | 4.2 |
| `fig_inbound_eps.png`, `fig_eps_dip.png`, `fig_eps0_time_cost.png` | 4.3 and 4.4 |
| `fig_cost_bias.png` | 5 |
| `fig_slices.png`, `fig_job_size.png`, `fig_drift.png` | 4.5 or appendix |
| `fig_relay.png` | 4.6 |

Order of work: report draft (25 to 26 Nov), then presentation, demo and videos, then the configuration manual.
