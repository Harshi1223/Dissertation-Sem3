# SplitServe-style Spark phase: rebuilt from scratch and rerun (1 and 2 December 2026)

Purpose: show that every step of the Spark phase was repeated from an empty virtual machine, in the AWS account that holds all other measurements, with nothing carried over from earlier work. The manual (Section 6.11) lists the same steps.

## What was done

| Step | What | Result |
|---|---|---|
| 1 | New VM: Amazon Linux 2023, t3.large, 30 GB gp3, us-east-1, instance role (no keys) | running |
| 2 | `spark/vm_setup.sh`: Java 8, HDFS 2.7.7, SplitServe (PSU-Cloud/splitserve) at commit `28c810a`, `spark/fixed_mix.patch`, Maven build | 266 jars built, 0 build failures; the only modified source file is `ExecutorAllocationManager.scala` (the patch) |
| 3 | `spark/lambda_package.sh`: layer of the Spark jars (about 181 MB) and the handler jar, uploaded to S3 | layer.zip and handler.jar in the bucket |
| 4 | `spark/lambda_create.sh`: function `spark-lambda` (java8.al2, 1769 MB, 900 s timeout, default VPC, layer version 2) | state Active |
| 5 | Settings file from `spark/spark-defaults.conf.example`, input from `spark/prep_input.py` (10,000 postings), cluster started, `spark/build_job.sh` (job jar, postings in HDFS) | 10,000 postings loaded |
| 6 | Test run `run_skills.sh 0 16` | 16 Lambda executors registered, job 19.5 s, `hash_ok=True` |
| 7 | `run_mix_grid.sh 3`: 14 VM/Lambda mixes, 3 repeats, 16 partitions | 42 passing runs (the test run counts as the first repeat of 0 VM + 16 Lambda) |
| 8 | `lambda_cost.py` (CloudWatch REPORT lines), then `src/spark_analysis.py` | 270 Lambda executors expected, 272 REPORT lines, 0 unassigned |

## Files

- `results/spark_runs.csv`: one row per run (42 with `hash_ok=True`, 1 with `False`).
- `results/spark_runs_cost.csv`: the 42 passing runs with Lambda cost.
- `results/spark_summary.csv`, `results/outputs/spark_analysis.txt`: mean per mix and the picks (from `src/spark_analysis.py`).
- `results/spark_rerun/grid_first.log`: console log of the whole grid.
- `results/spark_rerun/runlogs.tgz`: Spark log of the last run of each of the 14 mixes (executors registered, tasks on 169.254.x.x Lambda addresses, job time).

SHA-256 of the two CSV files as written on the VM (line endings may change when the repository is checked out on Windows):

- `spark_runs.csv`: `dfca872bf8cc99456563ff5a967d05356477883d0ca641f2efe68f0b12eb0d39`
- `spark_runs_cost.csv`: `45e256a3107ab031b13d9ac0bcb0bdb27664880d0ffcc3b54d777fcf6c259623`

## Notes

- One failed start is kept in `results/spark_runs.csv`: the 0 VM + 2 Lambda run at 23:40:33 on 1 December died about 30 seconds in, before Spark finished starting, so it has no job time and `hash_ok=False`. The same mix ran again and passed. The analysis keeps only rows with `hash_ok=True`. The log of that run was overwritten by the rerun of the same mix, so the cause is not recorded. Its 2 Lambda executors produced the 2 extra CloudWatch lines (272 found against 270 expected); both were skipped, so no run was charged for them.
- `spark/run_mix_grid.sh` had a counting bug: when no earlier run of a mix existed, the skip check printed `integer expression expected` and ran the mix anyway. The grid was run with the old version and behaved correctly. The corrected version is in the repository.
- `spark/spark-defaults.conf.example` has to be filled in and copied to `~/splitserve/conf/spark-defaults.conf` before the first run (VM address and bucket), and the credentials of the instance role exported with `aws configure export-credentials`. Both steps are now in manual Section 6.11.
- The Spark setting (Spark 2.1.0, a skill-count job, one t3.large) is not comparable row by row with the function benchmark. It is supporting evidence only.
- The earlier run of the same grid on 9 November (same account) gave the same shape: fastest mix 0 VM + 16 Lambda at 22.0 s against 22.7 s now; VM-only about 80 s against 78 s now.