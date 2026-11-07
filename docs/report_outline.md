# Report outline (step 7.1)

Working title: Calibration-guided EC2/Lambda allocation: a Smartpick baseline across instance families and Lambda memory sizes.

1. Introduction: hybrid EC2 + Lambda for data analytics; Smartpick (Middleware 2023) as baseline; its t3.small / 2 GB setting and the gap named in its Section 8 (VM families, Lambda memory sizes). Research question and sub-questions RQ1 to RQ6. Contributions.
2. Background and related work: Smartpick (RF + GP/PI, Eq. 4, relay-instances, retraining, similarity checker); Cocoa; SplitServe; Lambda memory/CPU allocation (1769 MB = 1 vCPU).
3. Method: workloads (skills, tokens) with reference hashes; the 49-configuration grid x 2 repeats; instance types and price source; Lambda sizes; cost model; calibration-guided formula model; Random Forest variants; cheapest-within-bound rule; Smartpick re-implementation and where it follows or departs from the paper (fidelity table); Cocoa rule; relay model; energy model (estimate).
4. Evaluation: 4.1 grid findings; 4.2 prediction on held-out types, families and workload; 4.3 selection and the epsilon sweep; 4.4 comparison with fixed splits, Cocoa, Smartpick, SplitServe; 4.5 search space (RQ5, incl. 2048 MB); 4.6 component-by-component fidelity (RQ6); 4.7 relay run versus model. Report bootstrap intervals (family level) and paired differences.
5. Discussion: when hybrid pays off; limits (Lambda drift, 14 types, two workloads, burstable t3 behaviour, SQL-based similarity not applicable, no EBS/Redis cost); ethics and data handling.
6. Conclusion and future work.
Appendix: instance and price table; datasheet; model card; reproduction steps.

Figures: cost-time scatter with Pareto fronts; time vs EC2 share; trade-off curves; epsilon sweep (both selectors); regret with bootstrap intervals; held-out time error by family; relay model vs measurement.
