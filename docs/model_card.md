# Model card: EC2/Lambda split predictor

Format follows "Model Cards for Model Reporting" (Mitchell et al.). Numbers in [square brackets] are filled from the rerun on the new-account grids and must not be quoted before then.

## Model details
- **Purpose:** choose how to split a batch text job between EC2 and AWS Lambda so cost is minimised within a time bound.
- **Components:**
  1. a formula model: EC2 time = EC2 share x a calibrated all-EC2 time; the Lambda part is learned from other instance families;
  2. Random Forests (time of the whole job, EC2 part, Lambda part), with config-only, hardware, and calibration-run feature sets;
  3. a selection rule: cheapest configuration within (1 + epsilon) of the fastest predicted time.
- **Comparison selector ("Smartpick-style"):** Random Forest (1000 trees, MAE criterion), Gaussian-process search with probability-of-improvement acquisition, and the epsilon rule of Smartpick's Eq. 4, re-implemented from the paper and the authors' reply. It is a re-implementation, not Smartpick's own code.
- **Version / date:** [commit hash and date at freeze, 15 Nov 2026].

## Intended use
- Configuration advice for a single-node EC2 plus Lambda fan-out running the skill-extraction workload. A human launches each large sweep; EC2-only is the safe default when predictions are uncertain.
- **Out of scope:** decisions about people, other workloads, other instance sizes, other regions, or production use without re-measurement.

## Factors and features
- Configuration: EC2 share, number of Lambda slices, Lambda memory (512, 1024, 1769, 3008 MB).
- Hardware: memory (GiB), CPU release year, AMD or Intel, burstable or not, hourly price.
- Calibration: measured all-EC2 time (and one hybrid time) on the target instance.

## Training and evaluation data
- Measured grid: [number] instance types x 49 configurations x 2 repeats, skills workload; four types for the held-out "tokens" workload. Cost = EC2 hourly price x EC2 time + Lambda GB-seconds x price + request charge. Prices are dated in `docs/prices.md`.
- Evaluation holds out whole instance types and whole families, and a second workload. Intervals come from bootstrapping across instance families.

## Metrics
- Time prediction on held-out instance families (leave one family out, 840 predictions over 60 cases): calibrated predictor 99.8% within 10 s, 87.9% within 10%, RMSE 1.8 s; Smartpick-style 91.7%, 69.8%, 7.5 s. Unseen function, Lambda time error: 28.2% (nearest known function), 37.4% (average), 51.9% (metadata).
- In-bound share and cost regret against the cheapest configuration that meets the bound, at epsilon 0.25 / 0.5 / 1.0: in bound 93.3 / 91.7 / 98.3%, regret 2.2 / 2.9 / 7.5% (60 cases).
- Comparison, in bound at epsilon 0.25 / 0.5 / 1.0: Smartpick-style given the same measurement 63.3 / 60.0 / 75.0%; Cocoa published rule (picks Lambda-only) 23.3 / 75.0 / 96.7%; Cocoa warm variant 71.7 / 91.7 / 100%; fixed 50/50 10.0 / 18.3 / 35.0%. SplitServe is not part of the comparison. Shared-VM test: with four concurrent jobs on a t3.large the hybrid batch took 93.8 s against 23.4 s for one job.

## Ethical considerations and limitations
- The model predicts compute behaviour, not anything about people. The inputs are job-posting text with incidental personal data; the text is not stored in logs.
- Valid only for the measured domain: one 10,000-posting English sample, large (2 vCPU) instances, us-east-1. Lambda speed drifted by about +/-6% between sessions in earlier measurements, so paired, interleaved repeats are used for the final comparison.
- Modelled, not measured: relay instances (boot time measured separately), and energy (an estimate from published coefficients).
- Mispredictions can overspend credit or miss a deadline, bounded by the budget alert and by launching sweeps manually.

## Caveats and recommendations
- Re-measure and re-calibrate before using on a new workload or instance family.
