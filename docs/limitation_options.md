# Limitations 2, 3, 7, 11, 17 and 24: what they are, why, what could be done, time, decision

Written 22 November 2026. Time and cost figures are my estimates from the steps involved, not measurements. "Decision" is filled in as the project goes.

## 2. Different setup from the paper

**What.** Smartpick (Middleware 2023) ran Spark SQL queries on TPC-DS with a t3.small VM and Lambda 2 GB, and reports up to 50% cost reduction against VM-only and serverless-only. We run function jobs (6 headline functions, 10 EC2 types, Lambda 1769 MB).

**Why we did not use the paper's setup.**
1. The authors would not share their code, so their Spark integration cannot be run.
2. Their queries, scale factor and cluster configuration are not published in enough detail to repeat the numbers.
3. A Spark cluster with TPC-DS plus a hybrid executor layer needs weeks of engineering; the project has until 8 Dec (hard deadline 10 Dec).
4. Diego's feedback (19 Nov): collect only the baseline's metrics and compare. The function benchmark does that on a setup we can fully control and verify (every run is checked against a reference hash).

**What we do instead.** We reproduce the paper's metrics on our own data: accuracy within 10 s, RMSE, time and cost against VM-only and Lambda-only at eps 0, the eps curve, new functions, and retraining. We do not claim the paper's 50% figure and we say the comparison method is Smartpick-style.

**Could it be fixed?** Not in the time left. Partial option: none worth the time.

**Report wording.** "We did not reproduce the paper's Spark/TPC-DS setup. Our functions are independent-item jobs, so absolute numbers are not comparable with the paper's. We compare methods on the same data, not against the paper's reported figures."

**Decision.** Stated limitation.

## 3. Parts of the original system not reproduced

| Part | Why not | Could we do it? | Time | Decision |
|---|---|---|---|---|
| SQL-based similarity checker | It compares Spark SQL queries; we have no queries | A function-level analogue: match a new function to known ones by its probe features. Already done offline (probe 0% error against 28% for matching a similar function) | Writing it up: about 30 minutes | Report the offline test as the analogue |
| GCP | Needs a GCP account and a second set of services (Cloud Run functions, Compute Engine); we have AWS only ($200 credit) | Not in the time left | Days | Stated, future work |
| Redis | Used for shuffle/state in the paper; our jobs have none (S3 only) | Not needed for independent-item jobs | n/a | Stated |
| Spark cluster features | Needs Spark, TPC-DS and the authors' integration | Not in the time left | Weeks | Stated |

The fidelity table in the method section lists each component as followed or departed from.

## 17. The relay is our own implementation; against Lambda-only the result depends on the instance

**What we measured** (`docs/relay_run.md`, t3.large, job x10, 15 runs): Lambda-only 72.7 s; keep 70.7 s (same cost); relay 287.6 s (9.5% cheaper, 4 times slower); vm_cold 519.8 s (26% cheaper, 7 times slower). Boot 18 to 53 s, median 20.6 s.

**Why it cannot win there.** The t3.large (2 vCPU) alone takes 520 s against 73 s for 8 Lambda slices, so it is about 7 times slower. In the paper's relay, the VM takes all remaining chunks at handover and Lambda stops, which moves work to the slower worker.

**Option: real relay run on an 8-vCPU VM.** `src/relay_run.py` takes `--type`. A VM with 4 times the cores should be roughly 4 times faster, so it could get close to Lambda. This could change the conclusion either way, and either result can be reported.
- Time (estimate): about 1 hour, including setup and 15 runs (5 modes x 3 rounds; vm_cold would take roughly 130 s instead of 520 s if it scales).
- Cost (estimate): under $1.
- Check first: the account's vCPU quota for standard instances (the controller uses 2, the new VM would use 8). Check Service Quotas before starting.
- Risk: the result may still show relay losing; that is still a valid finding.

**Decision.** Done on 23 Nov 2026 (`docs/relay_run.md`): relay runs on a t3.2xlarge and an m6i.2xlarge. On the m6i.2xlarge the relay was 23.6% faster and 41.8% cheaper than Lambda-only; on the t3.2xlarge, with surplus CPU credits counted, it was 3.3% slower and 9.2% cheaper. So the relay does beat Lambda-only on a VM with 8 vCPUs and no credit system, and the result depends on how the VM is billed.

## 24. The live tool refuses functions it does not know

**What.** `fn_auto.py` exits with "unknown function" for a name not in the catalogue (forkjob, gzip, matmul_l, matmul_s, nodejson, pyaes, s3xfer, thumb). Reason: the function's code must exist on the controller and in the Lambda package, and an expected hash is needed to check results.

**What we have.** An offline test of unseen functions: a probe (a small calibration run of the new function) had 0% error, against 28% for matching it to a similar known function (`src/fn_unknown.py`).

**Option: a live unseen function.** Add one new function (a ninth workload the models have never seen) to `fn_bench.py` and the Lambda handler, deploy it under a separate Lambda function name, then run `fn_auto.py` on it live with `--compare`.
- Time (estimate): 1.5 to 2 hours (write the function about 30 minutes, build and deploy Lambda, make the reference, run and check).
- Cost: under $0.50.
- Risk: touching the Lambda package. Use a new function name so the existing versions used in all results are not changed.
- Value: replaces "tested offline only" with a live test.

**Decision.** Done on 23 Nov 2026: a ninth function, `sortint`, was added and run live on a t3.large (3 runs, prediction error 0.1 to 3.7%) and on a c7i.2xlarge (3 runs, 7.7 to 8.8%); all hashes matched (`docs/report_tables.md` sections 5 and 5b).

## 7. Jobs are independent items only (no shuffle or final stage)

**What.** Every function in the main grid processes independent items and the results are simply merged, so the split between EC2 and Lambda changes nothing but time and cost. Many data jobs have a shuffle and a final stage.

**What we did (partial fix).** One two-stage function, `wcount` (word count as map-reduce), added on 23 Nov 2026 (`src/fn_bench.py`). Map tasks on EC2 and Lambda each count words in a range of items and write one partial result to S3; a serial reduce on the orchestrating EC2 reads all partials, merges them and hashes the 20 most frequent words. The live tool measures the reduce time per partial during calibration and adds it to the prediction (`red_pp` in `src/fn_auto.py`). The merged result matches a serial reference hash.

**Result** (`docs/report_tables.md` sections 5 and 5b):
- t3.large (2 vCPUs), 3 runs: the pick (EC2 share 0.20, 0.25, 0.25) was on average 20.3% slower and 18.0% cheaper than Lambda-only; in run 3 it was 33% slower than Lambda-only, outside the 25% bound, because the Lambda probe read 1.24 s for the same 300 items that took 0.99 s in run 1. Prediction error 6.6 to 9.8%.
- c7i.2xlarge (8 vCPUs), 3 runs: the tool picked EC2 only (share 1.0) every time; 39.7% faster and 77.2% cheaper than Lambda-only; prediction error 2.7 to 4.2%.
- The serial reduce took 0.56 to 0.62 s of a 5.9 s run on the c7i.2xlarge (9.5 to 10.4%) and about the same whatever the split, so it is time that more Lambda slices cannot remove.
- On the c7i.2xlarge the calibration ($0.00052) cost almost as much as the job itself ($0.00058).

**What is still not covered.** One shuffle stage with small partials; one function; the reduce is serial on one machine; no multi-stage jobs, stateful jobs or Spark-style analytics; short jobs (6 to 12 s). No run where the reduce dominates the job. Stated as a limitation, with this as a partial answer.

**Decision.** Done as stated above (23 Nov 2026).

## 11. Live tool tested on few instance types

**What.** The live tool runs on the machine it calibrates. Before 23 Nov it was run on a t3.large and an m6i.xlarge.

**What we did.** Added a third, larger type: c7i.2xlarge (8 vCPUs, compute-optimised), by resizing the controller for the session. Four functions, three runs each (`docs/report_tables.md` section 5b). Prediction error 2.7 to 10.6%, no recalibration needed, all hashes matched. The picks moved to a higher EC2 share on the larger machine (for example `sortint` 0.15 to 0.70).

**Still not covered.** Single VM only (no multi-VM fleets); still no check of the pick against the full grid on this type; three types out of the ten measured in the offline grid.

**Decision.** Done as stated above (23 Nov 2026); multi-VM stays a stated limitation.
