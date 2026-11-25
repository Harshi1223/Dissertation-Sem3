# Spark phase: what it is evidence for (risk item 12)

Status in the report: supporting evidence only. It is not tied to RQ1 to RQ4 and no claim in Sections 4 or 5 depends on it.

What it is: the early SplitServe-style phase on Spark (`spark/`, `src/spark_analysis.py`, `src/default_cost.py`; results `results/spark_*.csv`). The job counts skills in job postings; it is not a SQL query and uses no Redis. One run in `results/spark_runs.csv` failed to start (executors_registered 0, hash_ok False, 9 Nov 21:58) and is kept in the file.

How the report uses it: one sentence in Section 6 ("Baseline and setup": the Spark phase is supporting evidence only) and a pointer in the appendix. It shows that the hybrid executor idea was implemented and run before the function benchmark was built, and nothing more.

Corrected CSV: `results/spark_default_runs.csv` has no header row. `src/default_cost.py` reads it by position and documents the columns (run, start, end, job_s, hash_ok, vm_exec, lambda_exec). `results/spark_default_runs_with_header.csv` is the same data with that header added. The original is left unchanged because `default_cost.py` does not skip a header row.
