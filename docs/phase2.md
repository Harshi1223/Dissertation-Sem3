# Phase 2: EC2 baseline (21 Oct 2026)

- Instance: t3.small (2 vCPU, 2 GiB), us-east-1, Amazon Linux 2023, Python 3.11
- IAM: LabInstanceProfile attached (Learner Lab)
- Workload: same 10,000-posting sample (seed 42) and skills list as Phase 1
- Price: $0.0208/hour On-Demand, Linux, us-east-1 (AWS pricing page, 21 Oct 2026)
- Runs: 53.6057, 52.5126, 53.8746, 53.2824, 53.6131 s
- Median 53.61 s, range 1.36 s
- Output SHA-256 identical to the laptop output (c07e38a23b7321fa...)
- Compute cost per run about $0.0003 (runtime / 3600 x hourly price)

## Limitations
- Cost counts compute time only. It excludes start-up and idle time while the instance was on, and the EBS disk.
- Cost Explorer shows $0 in Learner Lab, so cost uses published prices.
- One instance type and one session so far.