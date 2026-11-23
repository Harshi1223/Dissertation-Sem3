# Report tables (working copy, 23 Nov 2026)

Every number below comes from a file in this repository. The source is named under each table.

## 1. Workloads and why they were chosen

| Function | What one item does | Stresses | Items per job | Idea taken from |
|---|---|---|---|---|
| `matmul_s` | small float matrix multiply | CPU | 80,000 | FunctionBench MatMul |
| `matmul_l` | large float matrix multiply | CPU and memory | 360 | FunctionBench MatMul |
| `gzip` | write, gzip, read back, gunzip a 2 MB buffer | disk and CPU | 700 | FunctionBench gzip-compression, SeBS compression |
| `pyaes` | AES-CTR in pure Python | CPU | 2,500 | FunctionBench pyaes |
| `s3xfer` | S3 download then upload | network and I/O | 900 | FunctionBench cloud storage download-upload |
| `thumb` | S3 image download, decode, resize | CPU and I/O | 1,000 | SeBS thumbnailer |
| `forkjob` | 40 short child processes per item | process spawning | 800 | FunctionBench / SeBS-style process spawn |
| `nodejson` | JSON serialise, parse, sort in Node.js | CPU and memory, second language | 1,100 | FunctionBench json-serdes |
| `sortint` | sort 200,000 integers | CPU and memory | 1,000 | added 22 Nov as an unseen function for the live tool |
| `wcount` | two-stage word count (map-reduce) | CPU, memory, S3 shuffle, serial reduce | 3,000 | added 23 Nov for the two-stage case (limitation 7) |

Every item returns a short value that does not depend on the machine, so the merged result of an EC2 and Lambda split is hashed and compared with a serial reference run.
The offline comparison uses six functions on ten EC2 types (60 leave-one-family-out cases).
Source: header of `src/fn_bench.py` (`DEFAULT_ITEMS`).

## 2. Effect of the allowed slowdown, ε (the dip)

In bound = share of cases whose measured time is within (1 + ε) of the best measured time. Edge = predicted time of the pick divided by (1 + ε) times the best predicted time (1.0 means the pick sits on the edge of its own bound). True over best = measured time of the pick divided by the best measured time, averaged.

| ε | Ours: in bound % | Ours: edge | Ours: true / best | Smartpick-style: in bound % | Smartpick-style: edge | Smartpick-style: true / best |
|---|---|---|---|---|---|---|
| 0.00 | 63.3 | 1.00 | 1.02 | 18.3 | 1.00 | 1.13 |
| 0.10 | 93.3 | 0.92 | 1.02 | 35.0 | 0.96 | 1.17 |
| 0.25 | 93.3 | 0.88 | 1.11 | 61.5 | 0.91 | 1.26 |
| 0.40 | 96.7 | 0.84 | 1.17 | 61.7 | 0.90 | 1.44 |
| 0.50 | 91.7 | 0.84 | 1.26 | 58.3 | 0.93 | 1.56 |
| 0.75 | 96.7 | 0.79 | 1.36 | 78.3 | 0.84 | 1.55 |
| 1.00 | 98.3 | 0.76 | 1.50 | 75.0 | 0.81 | 1.73 |
| 1.50 | 98.3 | 0.70 | 1.72 | 64.5 | 0.87 | 2.48 |
| 2.00 | 93.3 | 0.72 | 2.13 | 80.2 | 0.79 | 2.58 |

Ours: 60 cases. Smartpick-style: 600 cases (the 60 cases with repeated search seeds). Neither column rises steadily with ε; the dips are real in this data.
Source: `results/fn_new/fn_epsilon_explain.csv`, figure `results/figures/fig_eps_dip.png`.

## 3. Equal-information comparison

Smartpick-style is given the same single calibration measurement as Ours: its predictions are rescaled by (measured time) / (its predicted EC2-only time), the Lambda part is left as predicted, and its own search and rule are then used. Feasible = in-bound share, %. Regret = mean extra cost, % above the cheapest configuration that meets the bound.

| Calibration run | Method | ε | Cases | Feasible, % | Regret, % |
|---|---|---|---|---|---|
| 10% run | Ours | 0.25 | 60 | 93.3 | 2.2 |
| 10% run | Ours | 0.5 | 60 | 91.7 | 2.9 |
| 10% run | Ours | 1.0 | 60 | 98.3 | 7.5 |
| 10% run | Smartpick-style + same measurement | 0.25 | 60 | 63.3 | 15.9 |
| 10% run | Smartpick-style + same measurement | 0.5 | 60 | 60.0 | 40.4 |
| 10% run | Smartpick-style + same measurement | 1.0 | 60 | 75.0 | 46.0 |
| full run | Ours | 0.25 | 60 | 88.3 | 0.7 |
| full run | Smartpick-style (no measurement) | 0.25 | 60 | 61.7 | 14.2 |
| full run | Smartpick-style + same measurement | 0.25 | 60 | 63.3 | 14.8 |

Giving the baseline the same measurement barely moves it (61.7 to 63.3% at ε 0.25 on the full run), so the gap is not only about the extra measurement.
Source: `results/fn_new/fn_equal_budget.csv`.

## 4. Cost model

| Item | Value | Note |
|---|---|---|
| Lambda duration | $0.0000166667 per GB-second | x86, us-east-1, AWS price page checked 21 Oct 2026 (`src/fn_run.py`) |
| Lambda request | $0.0000002 per request | |
| Lambda memory used in live runs | 1769 MB (version 3) | versions 1 and 2 are 512 and 1024 MB |
| EC2 | hourly price x seconds from start to end of the run | on-demand; EBS and S3 requests not counted |
| t3.large | $0.0832 per hour | to be re-checked against the AWS price list |
| t3.2xlarge | $0.3328 per hour | to be re-checked against the AWS price list |
| m6i.2xlarge | $0.384 per hour | |
| T3 surplus CPU credits | $0.05 per vCPU-hour (1 credit = 1 vCPU-minute) | unlimited mode; added to t3 costs in the relay table; controller not charged |
| Relay VM | max(60 s, launch to terminate) x hourly price | `src/fn_relay.py` |
| Calibration | priced separately | the 10% EC2 run plus the Lambda probe; reported next to each live run |

The analysis cost model overstates cost by about 11% from slice billing (`src/fn_cost_bias.py`).

## 5. Live tool on the two newest functions (t3.large, ε = 0.25, 3 repeats each)

| Function | Pick (EC2 share) | Pick time, s | Pick cost, $ x1000 | Lambda-only, s / $ x1000 | EC2-only, s / $ x1000 | Prediction error, % | Hashes |
|---|---|---|---|---|---|---|---|
| `sortint` run 1 | 0.15 | 15.36 | 3.056 | 16.46 / 3.563 | 99.42 / 2.298 | 0.1 | match |
| `sortint` run 2 | 0.15 | 15.07 | 3.054 | 16.48 / 3.622 | 99.89 / 2.309 | 3.7 | match |
| `sortint` run 3 | 0.15 | 15.27 | 3.127 | 16.79 / 3.638 | 100.25 / 2.317 | 2.4 | match |
| `wcount` run 1 | 0.20 | 9.57 | 1.434 | 8.34 / 1.700 | 39.80 / 0.920 | 9.8 | match |
| `wcount` run 2 | 0.25 | 11.80 | 1.478 | 10.37 / 1.860 | 40.59 / 0.938 | 6.6 | match |
| `wcount` run 3 | 0.25 | 11.79 | 1.483 | 8.86 / 1.802 | 40.34 / 0.932 | 7.8 | match |

Means: `sortint` pick is 8.1% faster and 14.7% cheaper than Lambda-only; `wcount` pick is 20.3% slower and 18.0% cheaper. Calibration costs $0.0006 (`sortint`) and $0.0004 (`wcount`) per run; with it included the pick costs 2.1% and 3.0% more than Lambda-only on a single job. In `wcount` run 3 the pick took 1.33 times the Lambda-only time, outside ε = 0.25 against measured Lambda-only; the Lambda probe measured 0.99, 1.18 and 1.24 s for the same 300 items across the three runs, which moved the pick from 0.20 to 0.25.
The serial reduce step of `wcount` took 1.5 to 1.7 s of a 9.6 to 11.8 s run.
Source: `results/fn_new/fn_auto_sortint_wcount_runs.csv`.

## 6. Worked example (`sortint`, run 1)

Job: 1,000 items. Controller: t3.large, 2 vCPUs, $0.0832 per hour. Lambda: 1769 MB, 8 slices. ε = 0.25.

1. **Calibrate.** Run 10% of the job (100 items) on EC2 only: 10.129 s. Probe Lambda on the same 100 items with 8 slices: 1.783 s.
2. **Scale to the full job.** Subtract the 0.3 s start-up, scale by 1000 / 100, add the start-up back. For an EC2 share `s`, the EC2 part is 0.3 + (10.129 - 0.3) x (s x 1000 / 100) and the Lambda part is 0.3 + (1.783 - 0.3) x ((1 - s) x 1000 / 100).
3. **Predict the wall time** for each share: the larger of the two parts, plus 0.3 s overhead when both are used.

| EC2 share | EC2 part, s | Lambda part, s | Predicted wall, s | Predicted cost, $ x1000 | Within 17.4 s? |
|---|---|---|---|---|---|
| 0.00 | 0.0 | 15.13 | 15.13 | 3.487 | yes |
| 0.05 | 5.21 | 14.39 | 14.69 | 3.655 | yes |
| 0.10 | 10.13 | 13.65 | 13.95 | 3.467 | yes |
| 0.15 | 15.04 | 12.91 | 15.34 | 3.329 | yes |
| 0.20 | 19.96 | 12.16 | 20.26 | 3.272 | no |
| 0.30 | 29.79 | 10.68 | 30.09 | 3.157 | no |
| 0.50 | 49.44 | 7.71 | 49.74 | 2.928 | no |
| 1.00 | 98.59 | 0.0 | 98.59 | 2.279 | no |

4. **Apply the rule.** The best predicted time is 13.95 s (share 0.10). With ε = 0.25 the bound is 13.95 x 1.25 = 17.4 s. The cheapest share inside it is 0.15 (3.329). With ε = 0 the pick would be 0.10.
5. **Check the balance point.** s* = T_lam / (T_ec2 + T_lam) = 1.783 / (10.129 + 1.783) = 0.15, the same as the pick.
6. **Run it.** Measured 15.36 s at $0.003056 against a prediction of 15.34 s: error 0.1%. The hash matched the serial reference. Lambda-only took 16.46 s and EC2-only 99.42 s.

The predicted-cost column is the analysis cost model, which slightly overstates cost (see section 4); the measured cost of the pick was $0.003056.
Source: `results/fn_new/fn_auto_sortint_wcount_runs.csv` and the live-tool log of run 1.

## 7. Objectives to evidence

See `docs/rq_map.md` (four research questions, each with scripts, output files and status).
