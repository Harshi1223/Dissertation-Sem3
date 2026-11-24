# Break-even of the calibration (23 Nov 2026)

Script: `src/fn_break_even.py` (run from the project root). Data: the 40 live runs that measured the pick, EC2-only and Lambda-only on the full job. Output: `results/new_analysis/break_even_runs.csv` (per run) and `break_even_summary.csv` (mean per instance and function).

Break-even jobs = calibration cost / (Lambda-only cost - pick cost). It is the number of jobs after which the one-off calibration has paid for itself against always using Lambda-only. Calibration is the 10% EC2 run plus the Lambda probe.

| Instance | Function | Runs | Pick vs Lambda-only (time) | Pick vs Lambda-only (cost) | Pick vs EC2-only (time) | Pick vs EC2-only (cost) | Calibration, % of pick cost | Break-even vs Lambda-only |
|---|---|---|---|---|---|---|---|---|
| c7i.2xlarge | gzip | 3 | 52.5% faster | 63.7% cheaper | 29.3% faster | 55.2% dearer | 35% | 0.20 jobs |
| c7i.2xlarge | pyaes | 3 | 46.6% faster | 62.1% cheaper | 29.5% faster | 48.9% dearer | 34% | 0.21 jobs |
| c7i.2xlarge | sortint | 3 | 48.3% faster | 62.4% cheaper | 29.6% faster | 47.9% dearer | 35% | 0.21 jobs |
| c7i.2xlarge | wcount | 3 | 39.7% faster | 77.2% cheaper | 2.1% slower | 2.0% dearer | 88% | 0.26 jobs |
| m6i.xlarge | gzip | 6 | 25.1% faster | 42.8% cheaper | 49.1% faster | 85.9% dearer | 23% | 0.31 jobs |
| m6i.xlarge | matmul_l | 6 | 35.4% faster | 65.0% cheaper | 27.0% faster | 77.4% dearer | 37% | 0.19 jobs |
| m6i.xlarge | s3xfer | 6 | 13.1% faster | 42.1% cheaper | 51.7% faster | 62.5% dearer | 26% | 0.35 jobs |
| t3.large | sortint | 3 | 8.1% faster | 14.7% cheaper | 84.7% faster | 33.4% dearer | 20% | 1.14 jobs |
| t3.large | wcount | 3 | 20.6% slower | 18.0% cheaper | 72.5% faster | 57.5% dearer | 26% | 1.17 jobs |
| t3.large | pyaes | 2 | 0.1% slower | 9.2% cheaper | 83.9% faster | 37.7% dearer | 19% | 1.92 jobs |
| t3.large | thumb | 2 | 4.4% slower | 17.6% cheaper | 79.8% faster | 66.2% dearer | 19% | 0.91 jobs |

## What it says
- On the 8-vCPU c7i.2xlarge and the 4-vCPU m6i.xlarge the calibration pays for itself within the first job (0.19 to 0.35 jobs): the pick is both faster and cheaper than Lambda-only.
- On the 2-vCPU t3.large the saving over Lambda-only is small (9% to 18% cheaper), so the calibration needs about one to two jobs to pay back. For `wcount`, `pyaes` and `thumb` the pick is not faster than Lambda-only (0.1% to 20.6% slower); on this instance the tool saves money, not time.
- Against EC2-only the pick is faster on every row except c7i `wcount` and costs more, because it pays for Lambda. EC2-only is the cheapest option in money but the slowest. For c7i `wcount` the pick was the same configuration as EC2-only, so the difference is noise.
- Calibration is 19% to 37% of the pick cost, and 88% for c7i `wcount`, where the job is short (5.9 s) and the pick is almost all EC2. Calibration is a real cost for short jobs; it is a small cost only when the job is repeated.

## Limits
- 2 to 6 runs per row; means only, no intervals. Treat the percentages as indications.
- The `pyaes` and `thumb` JSON files have an empty `ec2_type` field because the flag was not passed in the overnight queue. The instance is established three ways: `results/fn_raw/overnight_queue/README.txt` records that all of these runs were on the t3.large controller; the runs used 2 EC2 workers (`ec2_workers: 2`, the t3.large's 2 vCPUs); and the EC2-only cost divided by its time gives $0.0832 per hour in all four files (`auto_pyaes`, `auto_thumb`, `auto_hash_pyaes`, `auto_hash_thumb`), the t3.large price in `docs/prices.md` and no other type's. `src/fn_break_even.py` makes the last check itself.
- Break-even is against Lambda-only at the same job size, assuming later jobs are the same as the calibrated one. Ernest [2] reports under 5% training overhead for long jobs; our calibration is 19% to 88% of a short job's cost, so that figure does not carry over.
