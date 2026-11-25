# Risk register (25 Nov 2026)

Built from Diego's group session (25 Nov) and a review of the project. Items marked [unverified] are a reading of the project that needs a repo check. Tick the box when done.

## HIGH (can lose marks or fail the module)
- [ ] 1. No failure-mode or representative test (no contention, burst or fault scenario). Fix: contention test, number of concurrent jobs as the one variable; Lambda concurrency pressure and a node-fault test optional.
- [ ] 2. Confounds in headline comparisons [unverified]: c7i/m6i gains mix VM size with the split; the selector may search a finer share grid than the Smartpick-style candidates; calibration budgets differ between comparison files. Fix: compare against EC2-only on the same instance; check `fn_compare.py` and `fn_equal_budget.py`; rerun with identical candidate sets if they differ; use equal-budget numbers for claims.
- [ ] 3. Baseline is a re-implementation on different workloads, without original code. Fix: write it plainly as a qualified common-testbed comparison; two architecture figures; claims-and-limits page; ask Diego if it counts as an acceptable substitute.
- [ ] 4. Gap statement. "Nobody combined these ideas" is not a gap. Fix: state a missing capability (Smartpick needs trained models; calibration worked on an unseen 8-vCPU type where the grid RF did not).
- [ ] 5. No falsifiability statement. Fix: for each research question, write the result that would disprove it.
- [ ] 6. Grid lookup vs live head-to-head [unverified]. Fix: say so in the methodology and threats to validity; if feasible, run one live Smartpick-style pick against ours on the same instance.
- [ ] 7. No report text yet, and the clock. Fri 27 Nov 18:00 is Diego's optional review cut-off; Thu 10 Dec 14:00 is the hard deadline; the configuration manual is also due 10 Dec. Fix: stop adding experiments; write from `docs/report_outline.md`.
- [ ] 8. Over-claiming language (better, superior, robust, significantly, great, best in 8 docs). Fix: sweep and rewrite as observation, explanation, confound check, trade-off, bounded claim.

## MEDIUM (weakens the argument or marks if left)
- [ ] 9. Mixed results must be reported: t3.large saves cost but not time; cluster-state RF no better than a linear fit; grid RF far off on an unseen instance; Smartpick-style epsilon dips.
- [ ] 10. Statistical validity: show an interval on every table, state sample sizes, label small samples inconclusive.
- [ ] 11. Metrics vs noise: keep time, cost, in-bound share, regret, error; drop energy or label it an extension; ask Diego.
- [ ] 12. Spark phase not tied to a claim (skill-count job, not SQL, no Redis; one failed start; `spark_default_runs.csv` has no header). Fix: link it to a question or label it supporting evidence; corrected CSV.
- [ ] 13. Retraining evidence is thin (six runs, one configuration per function, our own trigger); update the out-of-date fidelity table.
- [ ] 14. Calibration overhead (34 to 35% of pick cost, 88% for wcount; break-even 0.20 to 0.26 jobs on c7i, 0.9 to 1.9 on t3.large): report next to every saving.
- [ ] 15. Cost-model scope: EBS and S3 requests excluded from per-run costs; "negligible" rests only on `fn_request_cost.py`; Redis absent; slice billing overstates about 11%.
- [ ] 16. External validity: one region, one Lambda size per setting, three live instance types.
- [ ] 17. Qualitative analysis missing: failure cases (t3.large, wrong calibration, drift, 8-vCPU mismatch).
- [ ] 18. Figure audit: 20 files in `results/figures`; map each to a research question; split the architecture figure in two.
- [ ] 19. Reproducibility: private repo, AMI in your account, commands name your bucket; the manual explains the image build and own bucket; confirm how examiners get the artifact.
- [ ] 20. Traceability across four assets: commit `results_vs_baseline.md` and `references_verified.md`; name script, config and output for every result.
- [ ] 21. Messy result folders (`v2`, `v3`, `new`, `new_v5`): add a `results/README` mapping folders to scripts and research questions; do not rename.
- [ ] 22. Narrative: six connected decisions; connected literature review; introduction without tools; implementation describes the final system only.
- [ ] 23. Abstract and introduction promises: write the abstract last, with numbers the report shows.

## LOW (tidy before submission)
- [ ] 24. References: Smartpick pages, Cocoa title and pages, SplitServe author order, SeBS pages, Lambda pricing wording.
- [ ] 25. `docs/datasheet.md`: two [confirm] fields; note that `data/sample_postings*.csv` stay off Git.
- [ ] 26. Limitation entries: add probe-noise, best-in-grid, serial-reference and credits results.
- [ ] 27. Tests run on Linux only; say so in the configuration manual.
- [ ] 28. AWS housekeeping: stop the controller when idle; clean up by 1 Feb 2027 (AMI ami-08049081755f6d4e1, its snapshot, data, instances).
- [ ] 29. Numbers marked [confirm]: in-bound vs regret column mapping; c7i.2xlarge hardware values.
- [ ] 30. Optional extras not done (Spark SQL mini, Redis, t3.small, second relay workload): record as stated limits unless time remains.
- [ ] 31. Questions for Diego: energy; whether eight functions is broad enough; how to present t3.large; whether a Spark SQL mini is worth it; whether contention is the right representative test.
- [ ] 32. Optional Docs artifact and Word record not updated.
- [ ] 33. Overnight JSON files have an empty instance field; state that the instance was derived from billed price and cross-checked.
- [ ] 34. Appendix rule: nothing needed for the main argument goes there.
- [ ] 35. Strongest finding vs the box avoided: make sure item 9 is in the report.
- [ ] 36. Cocoa's published rule picks Lambda-only on our data: explain whether that is the rule or our data and prices.
- [ ] 37. Diego's slides with the ten check questions: paste when shared.
- [ ] 38. Secrets check: confirm `smartpick-key.pem` is not committed.

Suggested order: items 2 and 6 (one repo check), then 1, 8, 5, then start writing (7).
