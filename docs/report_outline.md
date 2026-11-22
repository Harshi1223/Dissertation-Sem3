# Report outline

Working title: Calibration-guided EC2/Lambda allocation: a Smartpick-style baseline across instance types.

Length: about 20 pages, 4,000 to 6,000 words. No table of contents, no code in the report. The configuration manual is separate and written last.
The comparison method is called Smartpick-style throughout and is stated to be our re-implementation. All runs are on AWS us-east-1.

| Section | Words | Content |
|---|---|---|
| Abstract | 150 | Question, method, main numbers, main limit |
| 1. Introduction | 450 | Hybrid EC2 + Lambda; Smartpick (Middleware 2023) as baseline and the gap its Section 8 names; main question and RQ1 to RQ4; contributions |
| 2. Background and related work | 500 | Smartpick (RF, GP/PI, Eq. 4, relay, retraining); Cocoa; SplitServe; Lambda memory and CPU (1769 MB = 1 vCPU); Amdahl; Ernest; CherryPick (references to be verified) |
| 3. Method | 900 | Six functions and why; 10 EC2 types; grid and reference hashes; cost model; one 10% calibration run and the formula; cheapest-within-(1+epsilon) rule; Smartpick-style re-implementation and fidelity table; Cocoa rule; leave-one-family-out evaluation; hypothesis for each experiment |
| 4. Results | 1,900 | 4.1 RQ1 coverage and search space; 4.2 RQ2 prediction; 4.3 RQ3 selection and epsilon (including the non-monotonic dip and its cause); 4.4 RQ4 comparison, intervals and robustness checks; 4.5 live tool on real instances |
| 5. Discussion and limitations | 600 | When hybrid pays off; cost-model gaps (about 11% slice billing, S3 requests); re-implementation; AWS only; small scale; relay and SplitServe evidence; energy as a labelled extension |
| 6. Conclusion and future work | 250 | Answers to the four questions; GCP and multi-VM clusters; memory limits and failure handling |
| References and appendix | n/a | Instance and price table; datasheet; reproduction steps |

Figures: wall time vs EC2 share (V shape); search-space comparison; in-bound rate vs epsilon for both methods with intervals; cost vs number of EC2 types; live-run predicted vs measured.

Order of work: report draft (25 to 26 Nov), then presentation, demo and videos, then the configuration manual.
