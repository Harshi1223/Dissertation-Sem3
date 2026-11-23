# Report figures (batch 1, from existing results)

Drawn with matplotlib from the CSVs under `results/`. Offline results are marked; none of these use the 22 Nov overnight queue. The drawing scripts are not part of the repository.

| File | Shows | Evidence type | RQ |
|---|---|---|---|
| fig_v_curve.png | Wall time against EC2 share s for gzip and matmul_l: formula T(s) against measured medians (t3.large, 8 Lambda slices, Lambda 1769 MB) and s* | Live AWS | RQ1 |
| fig_accuracy.png | Share of predictions within 10 s / 10% / 15% of actual, Ours against Smartpick-style, with RMSE (840 predictions) | Offline, leave-one-family-out | RQ2 |
| fig_inbound_eps.png | Cases inside the (1+ε) bound against ε, four methods, 95% CIs at ε 0.2/0.3/0.5/1.0 | Offline, 60 cases | RQ3 |
| fig_eps0_time_cost.png | Mean wall time and cost at ε=0 for best-in-grid, Ours, Smartpick-style, Lambda-only, fixed 50/50, EC2-only | Offline | RQ3 |
| fig_calibration.png | Time prediction error and calibration cost against calibration run size, scaled against start-up-corrected | Offline | RQ2 |
| fig_cost_bias.png | Cost-model overstatement per function (mean ± std) | Offline | Limitation 26 |
| fig_unseen_function.png | Unseen function: Lambda-time error and in-bound rate for probe, nearest function, average (80 cases) | Offline | RQ2 |

Caveats to state with the figures: the V-curve formula uses T_ec2 from the all-EC2 run and T_lam from the all-Lambda run of the same grid, with 0.3 s overhead, so it shows the shape, not an independent prediction. Cocoa equals Lambda-only in this setup, so it is not drawn separately in fig_inbound_eps.png.

## Batch 2 (22-23 Nov overnight queue, t3.large)

| File | Shows | Evidence type | RQ |
|---|---|---|---|
| fig_architecture.png | Workflow of the live tool, steps 1-8; the offline variant differs only at step 3 (forest model instead of Lambda probe) | Design | RQ1 |
| fig_slices.png | Wall time against EC2 share for 4, 8 and 16 Lambda slices (gzip, matmul_l). Mean of 2 repeats per point; at share 0.4 all three lines meet because the EC2 part dominates | Live AWS, 2 repeats | RQ1 |
| fig_drift.png | Lambda-only time over 12 probes, 10 min apart (gzip 700 items); 15.6-20.7 s | Live AWS | Limitation 16 |
| fig_job_size.png | Lambda-only, best split and EC2-only for 700/1400/2100 items; best share and balance share s* | Live AWS | Limitation 22 |

## Batch 3 (23 Nov)

| File | Shows | Evidence type | RQ |
|---|---|---|---|
| fig_eps_dip.png | Cases inside the (1+ε) bound and mean true time of the pick over best true time, against ε, Ours against Smartpick-style | Offline, 60 cases | RQ3 |
| fig_relay.png | Wall time against cost per job for five modes (lambda, vm_cold, static, relay, keep), gzip on m6i.2xlarge (3 repeats) and t3.2xlarge (2 repeats, surplus credits added); bars are min to max | Live AWS | RQ4 |

Caveats for the relay figure: the t3.2xlarge panel has only two repeats per mode and a different static split from the m6i panel; compare the panels by direction, not exact percentages. See `docs/relay_run.md`.
