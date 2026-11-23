# Real relay runs on new VMs

Smartpick's relay-instances idea (Sec. 2.2): Lambda starts work at once while a new VM boots, and the VM takes over when it is ready.
Two real runs complement `src/relay_model.py`:

| Run | Date | Job | VM | Script | Results |
|---|---|---|---|---|---|
| 1 | 11 Nov 2026 | skills job x10, 80 chunks, about 70 s on Lambda | t3.large | `src/relay_prepare.py`, `src/relay_worker.py`, `src/relay_run.py` | `results/relay_runs.csv` (15 runs) |
| 2 | 23 Nov 2026 | `gzip`, 14,000 items in 40 chunks, about 300 s on Lambda | t3.2xlarge and m6i.2xlarge (8 vCPU each) | `src/fn_relay.py` | `results/fn_raw/relay_8vcpu/fn_relay8_gzip.csv` (t3.2xlarge, 10 runs), `results/fn_raw/relay_8vcpu/fn_relay8_m6i_gzip.csv` (m6i.2xlarge, 15 runs) |

All hashes match in all runs. Model output for run 1: `results/relay_model.csv`.
The folders `results/fn_raw/relay_5x` and `results/fn_raw/relay_20x` hold earlier `src/fn_relay.py` runs of `gzip` on a t3.large (17 Nov; the folder names give the job size): 5x has 7 boot times of 65.9 to 75.0 s (median 69.0 s), 20x has 6 of 63.8 to 88.7 s (median 73.1 s). `results/fn_relay_prebaked_gzip.csv` holds two relay runs on a t3.large (18 Nov) with boots of 26.1 and 32.9 s. The launch records (CloudTrail, first instance of each file) show image `ami-0c230065b91270bc6` for the two 17 Nov folders and `ami-08049081755f6d4e1` for the 18 Nov file. None of these runs is summarised in this note.
Run 2 was added because the run-1 job is short: the VM takes a large share of the job's time just to boot, which favours Lambda-only. Run 2 uses a job about four times longer and a VM with 8 vCPUs, which is the regime the relay idea is meant for.

---

## Run 1: skills job on a new t3.large (11 November 2026)

### Design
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

### Results (mean of 3 runs; sd of wall time in brackets)
| Mode | Boot, s | Wall, s | Cost, USD x1000 | Lambda / VM chunks |
|---|---|---|---|---|
| lambda | none | 72.7 (1.6) | 16.26 | 80 / 0 |
| keep | 20.8 | 70.7 (1.1) | 16.32 | 72 / 8 |
| static | 28.4 | 115.1 (31.2) | 16.76 | 69 / 11 |
| relay | 33.2 | 287.6 (89.7) | 14.72 | 40 / 40 |
| vm_cold | 21.9 | 519.8 (4.7) | 12.02 | 0 / 80 |

Boot time over the 12 VM launches: 18 to 53 s, median 20.6 s, mean 26.1 s (the paper reports 55 s).

### Model against measurement (t3.large, job x10, boot 25 s in the model)
| Mode | Measured wall, s / cost | Model wall, s / cost |
|---|---|---|
| lambda (all-Lambda) | 72.7 / 16.26 | 78.4 / 18.06 |
| keep (relay + keep) | 70.7 / 16.32 | 71.1 / 18.02 |
| relay (paper) | 287.6 / 14.72 (runs: 329, 163, 371) | 362.3 / 14.13 |
| vm_cold | 519.8 / 12.02 | 520.2 / 12.02 |
`static` is not compared: the model uses a balanced split, the run a fixed 14% share.
The model reproduces `vm_cold` almost exactly and the time of `lambda` and `keep` within 7%. It overstates the cost of the Lambda-heavy modes by about 10%
(billed milliseconds are lower than the modelled durations). The real relay time depends strongly on boot time, which a single-boot model cannot show.

### What run 1 shows
- At this job size, Lambda-only is hard to beat on time. `keep` is as fast at the same cost, so the VM adds nothing.
- Cost savings come only from the VM-heavy modes, and they cost time: relay saves 9.5% against Lambda-only but is 4 times slower; `vm_cold` saves 26% and is 7 times slower.
- `static` is slower and costs more than Lambda-only, because the VM starts late and a fixed share does not recover that.
- Relay as in the paper gets slower when the VM boots faster: with an 18 s boot the VM took 56 chunks and the run took 371 s; with a 53 s boot Lambda did 63 chunks and the run took 163 s.

---

## Run 2: `gzip` on 8-vCPU VMs (23 November 2026)

### Design
- Job: `gzip`, 14,000 items cut into 40 chunks. The result hash is checked against a stored reference (the first run for a new size sets it; every later run must match).
- Lambda: 8 workers take chunks from the front of the queue. A new VM is launched for each run that uses one; boot = launch call until the VM is ready. Each run's instance id is in the CSV.
- Same five modes as run 1, run in a mixed order. The chunk splits that the modes produced:

| Mode | t3.2xlarge, Lambda / VM chunks | m6i.2xlarge, Lambda / VM chunks |
|---|---|---|
| lambda | 40 / 0 | 40 / 0 |
| vm_cold | 0 / 40 | 0 / 40 |
| relay | 8 / 32 | 8 / 32 |
| static | 26 / 14 | 20 / 20 |
| keep | 28 / 12 | 24 / 16 |

  The `static` share differs between the two types (35% of the chunks on t3.2xlarge, 50% on m6i.2xlarge), so compare the two types by the direction of an effect, not by exact percentages.
- VM image: `ami-08049081755f6d4e1` (the project image) for both types, from the CloudTrail launch records of the first instance in each CSV (m6i.2xlarge `i-0d417a4f59b352246`, t3.2xlarge `i-0b4148ab56c2df8c1`); only those two launches were checked. Each launch passes a user-data script that installs packages, downloads the code from S3 and starts the worker (`launch_vm` in `src/fn_relay.py`), so boot includes that script.
- Cost = EC2 billed seconds x hourly price + Lambda billed milliseconds. Prices: m6i.2xlarge $0.384/h; t3.2xlarge $0.3328/h. EBS and S3 requests are not counted.
- **Surplus credits (t3.2xlarge only).** t3 instances run in unlimited mode, so CPU used above the baseline is billed as surplus credits at $0.05 per vCPU-hour (1 credit = 1 vCPU-minute). The raw `total_cost_usd` column leaves them out. The credits each VM used were taken from CloudWatch and added: `total_adj` in `results/fn_raw/relay_8vcpu/relay8_t3_adjusted.csv` is the cost to quote for t3.2xlarge. A T3 instance never gets launch credits, so a freshly launched VM bills from its first busy second. m6i has no credit system and needs no adjustment.

### Results: m6i.2xlarge (mean of 3 runs, hashes 3/3 in every mode)
| Mode | Boot, s | Wall, s | Cost, USD x1000 |
|---|---|---|---|
| static | 13.9 | 157.9 | 48.4 |
| keep | 13.3 | 201.6 (runs: 163, 220, 222) | 60.5 |
| relay | 13.5 | 227.5 (sd 0.5) | 37.1 |
| vm_cold | 13.7 | 292.7 | 31.3 |
| lambda | none | 297.7 | 63.7 |

### Results: t3.2xlarge (mean of 2 runs, hashes 2/2 in every mode)
| Mode | Boot, s | Wall, s | Cost, USD x1000, raw | Cost, USD x1000, with surplus credits |
|---|---|---|---|---|
| keep | 18.3 | 215.8 | 64.1 | 68.4 |
| static | 17.8 | 219.7 | 62.4 | 68.0 |
| lambda | none | 302.0 | 62.9 | 62.9 |
| relay | 21.8 | 312.1 | 41.9 | 57.1 |
| vm_cold | 18.5 | 417.9 | 38.7 | 57.9 |

Boot time: m6i 12.3 to 15.2 s (median 13.7 s); t3.2xlarge 16.6 to 27.1 s (median 18.0 s). The paper reports 55 s.

### What run 2 shows
- **Relay against Lambda-only.** m6i: 23.6% faster and 41.8% cheaper. t3.2xlarge (with credits): 3.3% slower and 9.2% cheaper. The saving depends strongly on how the VM is billed.
- **Relay against a cold VM.** m6i: 22.3% faster and 18.6% more expensive. t3.2xlarge (with credits): 25.3% faster and 1.4% cheaper, which is within the spread of two runs, so read it as a tie on cost.
- **Without the credit correction, t3.2xlarge looks much better for relay** (33% cheaper than Lambda-only). That figure is wrong for a t3 VM running a busy job in unlimited mode and must not be quoted.
- On m6i three modes are on the time/cost trade-off: `static` is fastest, `relay` is in the middle, `vm_cold` is cheapest. `lambda` and `keep` are each beaten by `static`, which is both faster and cheaper.
- Compared with run 1, the longer job and bigger VM turn relay from "much slower than Lambda-only" into a real trade-off, because the VM does most of the work for most of the run.
- `keep` is erratic on m6i (one run took 163 s, the others about 220 s). The cause is not identified; report it as high variance.

### Limits (state in the report)
- Run 2 has 3 runs per mode on m6i and 2 on t3.2xlarge, one workload (`gzip`), one job size. Quote direction and spread, not tight intervals.
- Our relay is a policy-level re-implementation (handover when the VM reports ready); the paper's relay is guided by its own predictions.
- EC2 cost counts launch to terminate, which slightly overstates it; EBS and S3 request costs are not counted. Boot is the time from the launch call until the VM reports ready, so it depends on the image and the boot script: the 17 Nov runs (image `ami-0c230065b91270bc6`, the stock Amazon Linux 2023 image `al2023-ami-2023.12.20261102.0`) booted in 64 to 89 s, which is the worst case because everything is installed at boot; the runs on the project image (`ami-08049081755f6d4e1`) booted in 12 to 33 s. The contents of the project image were not looked up.
- The surplus-credit price ($0.05 per vCPU-hour) is the AWS rate for Linux unlimited mode; the t3.2xlarge ($0.3328 per hour) and t3.large prices were checked against the AWS Price List API on 23 Nov 2026.
- The job in run 1 is the sample repeated ten times, not ten different samples. Throughput does not depend on duplicates, but it is not new data.
