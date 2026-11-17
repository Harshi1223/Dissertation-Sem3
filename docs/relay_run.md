# Real relay run on a new t3.large (11 November 2026)

Smartpick's relay-instances idea (Sec. 2.2): Lambda starts work at once while a new VM boots, and the VM takes over when it is ready.
This is the real run that complements `src/relay_model.py`. Scripts: `src/relay_prepare.py`, `src/relay_worker.py`, `src/relay_run.py`.
Results: `results/relay_runs.csv` (15 runs, all hashes match). Model output: `results/relay_model.csv`.

## Design
- Job: the skills job scaled x10: 80 chunks of 1,250 postings (the 10,000-posting sample repeated ten times; skill counts scale exactly, so the expected hash is known).
  Chunks are separate S3 objects; each Lambda call and the VM download only the chunks they process.
- Lambda 1769 MB (version 3), 8 concurrent workers. The VM is a new t3.large started from an image of the controller at the start of each run
  (boot = launch call until the worker reports ready), and terminated as soon as the job is done.
- Modes, shuffled within each of 3 rounds:
  - `lambda`: Lambda only.
  - `vm_cold`: launch a VM, wait until it is ready, the VM does all 80 chunks.
  - `static`: VM launched at t = 0 with a fixed 14% of the chunks (the EC2 share of the combined rate from the t3.large calibration); Lambda does the rest; no handover.
  - `relay` (as in the paper): at handover the VM takes all remaining chunks and Lambda stops.
  - `keep`: at handover the VM takes 14% of the remaining chunks and Lambda keeps working on the rest.
- EC2 cost = max(60 s, launch to terminate) x $0.0832/h (t3.large, per-second billing, 60 s minimum); EBS and S3 requests are not counted. Lambda cost from billed milliseconds.

## Results (mean of 3 runs; sd of wall time in brackets)
| Mode | Boot, s | Wall, s | Cost, USD x1000 | Lambda / VM chunks |
|---|---|---|---|---|
| lambda | none | 72.7 (1.6) | 16.26 | 80 / 0 |
| keep | 20.8 | 70.7 (1.1) | 16.32 | 72 / 8 |
| static | 28.4 | 115.1 (31.2) | 16.76 | 69 / 11 |
| relay | 33.2 | 287.6 (89.7) | 14.72 | 40 / 40 |
| vm_cold | 21.9 | 519.8 (4.7) | 12.02 | 0 / 80 |

Boot time over the 12 VM launches: 18 to 53 s, median 20.6 s, mean 26.1 s (the paper reports 55 s).

## Model against measurement (t3.large, job x10, boot 25 s in the model)
| Mode | Measured wall, s / cost | Model wall, s / cost |
|---|---|---|
| lambda (all-Lambda) | 72.7 / 16.26 | 78.4 / 18.06 |
| keep (relay + keep) | 70.7 / 16.32 | 71.1 / 18.02 |
| relay (paper) | 287.6 / 14.72 (runs: 329, 163, 371) | 362.3 / 14.13 |
| vm_cold | 519.8 / 12.02 | 520.2 / 12.02 |
`static` is not compared: the model uses a balanced split, the run a fixed 14% share.
The model reproduces `vm_cold` almost exactly and the time of `lambda` and `keep` within 7%. It overstates the cost of the Lambda-heavy modes by about 10%
(billed milliseconds are lower than the modelled durations). The real relay time depends strongly on boot time, which a single-boot model cannot show.

## What it shows
- At this job size, Lambda-only is hard to beat on time. `keep` is as fast at the same cost, so the VM adds nothing.
- Cost savings come only from the VM-heavy modes, and they cost time: relay saves 9.5% against Lambda-only but is 4 times slower; `vm_cold` saves 26% and is 7 times slower.
- `static` is slower and costs more than Lambda-only, because the VM starts late and a fixed share does not recover that.
- Relay as in the paper gets slower when the VM boots faster: with an 18 s boot the VM took 56 chunks and the run took 371 s; with a 53 s boot Lambda did 63 chunks and the run took 163 s.

## Limits (state in the report)
- 3 runs per mode, one instance type, one workload; the sd of relay and static is large, so quote direction and spread, not tight intervals.
- The job is the sample repeated ten times, not ten different samples. Throughput does not depend on duplicates, but it is not new data.
- Our relay is a policy-level re-implementation (handover when the VM reports ready); the paper's relay is guided by its own predictions.
- EC2 cost counts launch to terminate, which slightly overstates it; EBS and S3 request costs are not counted. Boot includes starting from an image whose disk loads lazily.
