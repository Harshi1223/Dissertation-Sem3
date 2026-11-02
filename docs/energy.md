# Modelled energy (ESTIMATE)

Energy in this project is **estimated**, not measured. Script: `src/energy_model.py`. Outputs: `results/energy_model.csv`
(energy per configuration) and `results/energy_tradeoff.csv` (cheapest versus greenest in-budget configuration).

## Source
Cloud Carbon Footprint (CCF) methodology, `Methodology.md`:
https://github.com/cloud-carbon-footprint/cloud-carbon-footprint/blob/e48c659f6dafc8b783e570053024f28b88aafc79/microsite/docs/Methodology.md
(checked 2 Nov 2026). The CCF page is the source of every coefficient below; re-check it before final submission.

## Coefficients (as listed by CCF for AWS)
| Item | Value |
|---|---|
| Min watts per vCPU | 0.71 W |
| Max watts per vCPU | 3.46 W |
| Utilisation assumed | 50% (CCF default when real utilisation is unknown) |
| Average watts per vCPU | 0.71 + 0.5 x (3.46 - 0.71) = 2.085 W |
| Memory | 0.392 W per GB (CCF memory coefficient) |
| PUE (AWS) | 1.135 |
| Lambda vCPUs | memory MB / 1792 |

## Formula
- EC2 energy (Wh) = (workers x 2.085 W + instance memory GiB x 0.392 W) x EC2 part seconds / 3600
- Lambda energy (Wh) = slices x (memory MB / 1792) x 2.085 W x Lambda part seconds / 3600 (no separate memory term, as in CCF)
- Total = (EC2 + Lambda) x 1.135

EC2 is counted for the EC2 part of the run and each Lambda slice for the Lambda part, the same accounting as the cost model.
Here "workers" = 2 (the grid uses 2 EC2 workers, equal to the vCPUs of every instance type in the set).

## Limits (state these in the write-up)
- Fixed 50% utilisation: energy is roughly proportional to time x vCPUs. A busy CPU draws more than an idle one; this model cannot see that.
- Network, storage, EC2 boot time and Lambda cold start are ignored.
- Burstable (t3) instances are not treated differently from fixed-performance ones.
- Use it to **rank** configurations, not to quote absolute Wh.
- Label every energy number "estimated".

## Findings so far (skills grid, 10 types; tokens grid, 4 types)
- Cost and energy disagree on skills (correlation -0.34): the greenest in-budget configuration saves 11% to 24% energy for 6% to 23% more cost.
- On tokens they are positively correlated (0.53); at epsilon 1.0 the greenest choice saves 29% for 39% more cost.
- Lambda-only is the lowest-energy choice on skills but the most expensive.
Numbers: `results/energy_tradeoff.csv`, report section 4.

## Reproduce
```
python src\energy_model.py
```