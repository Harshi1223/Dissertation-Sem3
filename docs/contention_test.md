# Contention test: what happens when jobs share the instance (design, 25 Nov 2026)

Why: Diego asked for a representative or failure-mode scenario ("bursty traffic, traffic surge, contention ... does the system saturate?"). Every earlier run
used a dedicated instance. The calibrated pick assumes the VM is not shared.
Code: `src/fn_contention.py`, `scripts/contention_queue.sh`. Not yet run on AWS: this file records the design and the hypotheses before any result exists.

## Design
- **Control variable:** N, the number of identical jobs started at the same moment on the same instance: 1, 2, 4. Function (gzip, 700 items), instance (t3.large, 2 vCPU), Lambda memory (1769 MB, 8 slices) and the reference hash are fixed.
- **Arms**, each run at every N: `ec2` (share 1.0), `lambda` (share 0.0), `hybrid` (share 0.30, the pick after recalibration on 23 Nov, `results/fn_raw/overnight_queue/auto_retrain_gzip.json`).
- **Repeats:** 3 per cell; the order of the N levels is shuffled inside each repeat. 27 batches, 63 jobs. Pause of 20 s between batches.
- **Recorded:** wall time, EC2-part and Lambda-part time, Lambda cost, hash check, exit code; cost per job counts the VM once per batch (instance price x batch time / N).
- **Estimated size:** about 40 minutes (the ec2 arm at N = 4 is the longest), under about 0.5 USD (upper bound: 63 jobs at the Lambda-only cost of about 0.005 USD, plus one hour of a t3.large). T3 CPU credits: check `CPUSurplusCreditsCharged` afterwards as in the overnight checks.

## Hypotheses (written before running)
1. `ec2` arm: time per job grows roughly in proportion to N once the VM cores are shared.
2. `lambda` arm: stays within 10% of N = 1 (8 x 4 = 32 concurrent slices is far below the default account limit of 1,000).
3. `hybrid` arm: moves with its EC2 part, so for N >= 2 the pick exceeds its (1 + epsilon) bound.

## What would change our mind
- If `hybrid` time at N = 4 stays within 25% of N = 1, contention does not hurt this pick on this instance, and the report says so.
- If the `lambda` arm shows failed or throttled jobs, or hash mismatches, the Lambda side also saturates and that is a result, not a nuisance.
- Any `hash_not_ok` or failed job is reported as such, in the table, not removed.

## Limits (state in the report)
One instance type (a burstable 2-vCPU VM), one function, N up to 4, identical jobs started together (a burst, not a ramp), one region. This does not test node faults or a gradual load increase.

## How to run
Start the controller, copy `src/fn_contention.py` and `scripts/contention_queue.sh` to it (the other files are already there), start the queue with nohup, then fetch `contention/` and run `python3 src/fn_contention.py analyse`. The queue stops the VM itself when it finishes (and after 3 hours at the latest).
