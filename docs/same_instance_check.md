# Same-instance check: the pick against EC2-only and Lambda-only on the live runs (25 Nov 2026)

Why: a pick that is faster than Lambda-only on a large instance may owe that to the VM and not to the split (Diego: change one variable at a time).
Comparing the pick with EC2-only **on the same instance** separates the two. Source: `results/new_analysis/break_even_summary.csv` (means over the live runs of `src/fn_auto.py`; `src/fn_break_even.py`). No new runs.

Faster/cheaper/dearer are percentages relative to the stated alternative; negative = slower.

| Instance | Function | Runs | Pick vs Lambda-only: faster % / cheaper % | Pick vs EC2-only (same instance): faster % / dearer % |
|---|---|---|---|---|
| c7i.2xlarge | gzip | 3 | 52.5 / 63.7 | 29.3 / 55.2 |
| c7i.2xlarge | pyaes | 3 | 46.6 / 62.1 | 29.5 / 48.9 |
| c7i.2xlarge | sortint | 3 | 48.3 / 62.4 | 29.6 / 47.9 |
| c7i.2xlarge | wcount | 3 | 39.7 / 77.2 | -2.1 / 2.0 (the pick is EC2-only here) |
| m6i.xlarge | gzip | 6 | 25.1 / 42.8 | 49.1 / 85.9 |
| m6i.xlarge | matmul_l | 6 | 35.4 / 65.0 | 27.0 / 77.4 |
| m6i.xlarge | s3xfer | 6 | 13.1 / 42.1 | 51.7 / 62.5 |
| t3.large | pyaes | 2 | -0.1 / 9.2 | 83.9 / 37.7 |
| t3.large | sortint | 3 | 8.1 / 14.7 | 84.7 / 33.4 |
| t3.large | thumb | 2 | -4.4 / 17.6 | 79.8 / 66.2 |
| t3.large | wcount | 3 | -20.6 / 18.0 | 72.5 / 57.5 |

## Reading (observations, then bounded claims)
- **c7i.2xlarge, gzip, pyaes, sortint:** the pick takes 47 to 53% less time than Lambda-only and costs 62 to 64% less. Against EC2-only on the same instance it takes about 29 to 30% less time at 48 to 55% higher cost. So on this instance the split adds a time reduction over the VM alone, paid for with the Lambda cost.
- **c7i.2xlarge, wcount:** the pick is the EC2-only configuration (share 1.0); the 2.1% and 2.0% differences against the EC2-only run are run-to-run variation. The 39.7% time and 77.2% cost reduction against Lambda-only is therefore an effect of choosing the VM, not of splitting the job.
- **m6i.xlarge:** a split in every case; 27 to 52% faster than EC2-only on the same instance, at 62 to 86% higher cost.
- **t3.large:** 73 to 85% faster than EC2-only (one 2-vCPU VM is slow for these jobs), but not faster than Lambda-only for three of four functions; 9 to 18% cheaper than Lambda-only.
- The statement the evidence supports: on these instances and functions, the tool's choice reduces time against the VM alone in every row where it splits, and reduces cost against Lambda-only in every row; whether it also reduces time against Lambda-only depends on the instance (yes on c7i.2xlarge and m6i.xlarge, no on t3.large for `wcount`, `pyaes` and `thumb`).

## Limits
3 to 6 runs per row, three instance types, 4 functions on c7i.2xlarge and t3.large, one region. EC2-only cost includes no calibration; the pick's cost does not include the calibration cost shown in `docs/break_even.md`.
